"""Original Fig5 LOWESS / paired stratified bootstrap, separated from archived verification."""
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import warnings
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
POLS=('HH','HV','VV')
FACTORS=('soil','trunk','branch')
STANDS=tuple(f'stand_{i:03}' for i in range(1,501))
STRATA=('agb_055_100','agb_100_160','agb_160_230','agb_230_320','agb_320_470')
UPPER='strict_joint3_lowess_bootstrap_95.csv'
MIDDLE='elasticity_lowess_95.csv'
FIELDS=('robust_lowess','lower95','upper95','valid_bootstrap_replicates')


def require(value,message):
    if not value:raise ValueError(message)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def keyed(data,fields,expected):
    result={tuple(r[k] for k in fields):r for r in data}
    require(len(result)==len(data) and set(result)==set(expected),
            'Incomplete, unexpected or duplicate Fig5 input keys: '+str(fields))
    return result


def contract(root=ROOT):
    c=json.loads((root/'contracts/fig05_refit.json').read_text(encoding='utf-8'))
    require(c['schema']=='fig05-refit-v1' and c['acceptance']['upper_absolute_tolerance']==0.
            and c['acceptance']['middle_absolute_tolerance']==1e-12
            and c['acceptance']['relative_tolerance']==0.,'Fig5 declared acceptance contract changed')
    return c


def load_inputs(root=ROOT):
    """Only per-stand observations, elasticities and historical design membership are opened."""
    c=contract(root)
    for name,digest in c['generation_inputs'].items():
        require(sha(root/name)==digest,'Fig5 generation input hash mismatch: '+name)
    pairs=keyed(rows(root/'paper/figures/fig05/paired_endpoints.csv'),('stand','polarization'),
                itertools.product(STANDS,POLS))
    membership=keyed(rows(root/'data/stands500/design_coordinates.csv'),('stand_sample_id',),
                     itertools.product(STANDS))
    data=keyed(rows(root/'data/analysis/fig05_total_elasticities.csv.gz'),('stand','polarization','factor'),
               itertools.product(STANDS,POLS,FACTORS))
    ids=sorted(STANDS,key=lambda k:(float(pairs[k,'HH']['dry_AGB_Mg_ha']),k))
    x=np.array([float(pairs[k,'HH']['dry_AGB_Mg_ha']) for k in ids])
    require(np.isfinite(x).all() and (np.diff(x)>0).all(),'Fig5 AGB must be distinct, finite and increasing')
    s=np.array([membership[k,]['stand.agb_stratum'] for k in ids])
    require(set(s)==set(STRATA) and all(np.sum(s==label)==100 for label in STRATA),
            'Fig5 requires the original five historical strata, 100 stands each')
    for k in ids:
        for p in POLS:
            r=pairs[k,p];lo,hi=map(float,(r['P_dry_linear'],r['P_wet_linear']))
            require(lo>0 and hi>0 and np.isfinite([lo,hi]).all() and hi-lo==float(r['wet_minus_dry_linear']),
                    'Fig5 paired endpoint identity changed')
            require(float(r['dry_AGB_Mg_ha'])==float(pairs[k,'HH']['dry_AGB_Mg_ha']),'Fig5 AGB pairing changed')
            nominal=set()
            for f in FACTORS:
                e=data[k,p,f];q=.20 if f=='soil' else .551
                total=float(e['nominal_total_linear']);derivative=float(e['raw_total_d_sigma_dq'])
                require(total>0 and float(e['nominal_q'])==q and float(e['dry_agb'])==float(r['dry_AGB_Mg_ha']),
                        'Fig5 nominal state/unit or AGB mismatch')
                require(float(e['elasticity'])==q*derivative/total,'Fig5 elasticity formula mismatch')
                nominal.add(total)
            require(len(nominal)==1,'Fig5 controls do not share the same nominal total')
    joint=np.array([[float(pairs[k,p]['wet_minus_dry_linear']) for p in POLS] for k in ids])
    elasticity=np.array([[float(data[k,p,f]['elasticity']) for p in POLS for f in FACTORS] for k in ids])
    y=np.column_stack((joint,elasticity))
    require(np.isfinite(y).all(),'Nonfinite Fig5 per-stand response')
    grid=np.unique(np.r_[np.linspace(x[0],x[-1],c['settings']['grid_points']),x[0],x[-1]])
    return c,ids,x,s,y,grid


def lowess_trends(x,y,grid):
    # Original v2 function: separate curves, no interpolation across >20 Mg/ha gaps.
    from statsmodels.nonparametric.smoothers_lowess import lowess
    out=np.full((len(grid),y.shape[1]),np.nan)
    blocks=np.split(np.arange(len(x)),np.flatnonzero(np.diff(x)>20)+1)
    for ix in blocks:
        if len(ix)<10:continue
        good=(grid>=x[ix[0]])&(grid<=x[ix[-1]])
        if not good.any():continue
        for k in range(y.shape[1]):
            out[good,k]=lowess(y[ix,k],x[ix],xvals=grid[good],frac=.30,it=3,is_sorted=True)
    return out


def draw_indices(strata):
    rng=np.random.default_rng(26021121)
    groups=[np.flatnonzero(strata==s) for s in sorted(set(strata))]
    return np.sort(np.concatenate([g[rng.integers(0,len(g),(1000,len(g)))] for g in groups],axis=1),axis=1)


def bootstrap_batch(job):
    x,y,grid,draws=job
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter('always',RuntimeWarning)
        values=np.stack([lowess_trends(x[d],y[d],grid) for d in draws])
    return values,sum(issubclass(w.category,RuntimeWarning) for w in observed)


def generate(c,x,strata,y,grid,workers=2,progress=None):
    """Never opens a curve, interval, reference NPZ, model or solver asset."""
    from concurrent.futures import ProcessPoolExecutor
    settings=c['settings']
    require(settings==dict(seed=26021121,bootstrap_replicates=1000,lowess_frac=.30,robust_iterations=3,
                          support_threshold=950,grid_points=182,max_gap_Mg_ha=20,min_block_stands=10),
            'Fig5 original algorithm settings changed')
    require(1<=workers<=4,'Use one to four statistical workers')
    fit=lowess_trends(x,y,grid);draws=draw_indices(strata)
    digest=hashlib.sha256(np.ascontiguousarray(draws,dtype='<i8').tobytes()).hexdigest()
    require(digest==c['expected_draws_sha256_i64le'],'Fig5 random sequence or historical grouping changed')
    jobs=[(x,y,grid,b) for b in np.array_split(draws,20)];parts=[];warning_count=0
    def collect(iterator):
        nonlocal warning_count
        for i,(part,count) in enumerate(iterator,1):
            parts.append(part);warning_count+=count
            if progress:progress(i*50)
    if workers==1:collect(map(bootstrap_batch,jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:collect(pool.map(bootstrap_batch,jobs))
    samples=np.concatenate(parts,axis=0);support=np.isfinite(samples).sum(axis=0)
    lower=np.full(support.shape,np.nan);upper=lower.copy()
    for i,k in zip(*np.where(support>=950)):
        value=samples[:,i,k];value=value[np.isfinite(value)]
        lower[i,k],upper[i,k]=np.quantile(value,[.025,.975])
    # Original separate upper-three / middle-nine calls reset the same seed.
    # Joining their columns changes neither draws nor per-curve fitting.
    for block in (slice(0,3),slice(3,12)):
        good=np.min(support[:,block],axis=1)>=950
        lower[:,block][~good,:]=np.nan;upper[:,block][~good,:]=np.nan
    return dict(robust_lowess=fit,lower95=lower,upper95=upper,valid_bootstrap_replicates=support),dict(
        draws_sha256_i64le=digest,bootstrap_replicates=1000,workers=workers,runtime_warning_count=warning_count,
        joint_supported_grid_points=[int(np.sum(np.min(support[:,b],axis=1)>=950)) for b in (slice(0,3),slice(3,12))])


def compare_group(actual,reference,tolerance,name):
    report={}
    for field in FIELDS:
        a,b=actual[field],reference[field]
        require(a.shape==b.shape,name+': shape differs')
        require(not np.isinf(a).any() and not np.isinf(b).any(),name+': infinite value')
        require(np.array_equal(np.isfinite(a),np.isfinite(b)),name+': Finite mask differs for '+field)
        if field=='valid_bootstrap_replicates':
            require(np.array_equal(a,b),name+': Support counts differ')
            require(np.all((a>=0)&(a<=1000)&(a==np.floor(a))),name+': invalid support count')
        finite=np.isfinite(b);error=float(np.max(np.abs(a[finite]-b[finite]),initial=0.))
        require(error<=(0. if field=='valid_bootstrap_replicates' else tolerance),
                name+': tolerance exceeded for '+field)
        report[field]=dict(max_abs_error=error,float_values_equal=bool(np.array_equal(a,b,equal_nan=True)),
                           finite_masks_equal=True)
    return report


def table_arrays(path,grid,keys):
    fields=('polarization',) if len(keys[0])==1 else ('polarization','factor')
    data=keyed(rows(path),(*fields,'agb_grid'),((*(k),str(float(z))) for k in keys for z in grid))
    return {f:np.array([[float(data[(*k,str(float(z)))][f] or 'nan') for k in keys] for z in grid]) for f in FIELDS}


def write_tables(folder,arrays,grid):
    for name,block,keys in [(UPPER,slice(0,3),[(p,) for p in POLS]),
                            (MIDDLE,slice(3,12),list(itertools.product(POLS,FACTORS)))]:
        labels=['polarization'] if len(keys[0])==1 else ['polarization','factor']
        with (folder/name).open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=[*labels,'agb_grid',*FIELDS],lineterminator='\n');writer.writeheader()
            for k,key in enumerate(keys):
                for i,z in enumerate(grid):
                    row=dict(zip(labels,key));row['agb_grid']=float(z)
                    for field in FIELDS:
                        value=arrays[field][:,block][i,k]
                        row[field]=(int(value) if field=='valid_bootstrap_replicates' else float(value)) if np.isfinite(value) else ''
                    writer.writerow(row)


def verify_tables(folder,c,grid,root=ROOT):
    results={}
    for name,keys,tol in [(UPPER,[(p,) for p in POLS],c['acceptance']['upper_absolute_tolerance']),
                          (MIDDLE,list(itertools.product(POLS,FACTORS)),c['acceptance']['middle_absolute_tolerance'])]:
        path=root/'paper/figures/fig05'/name
        require(sha(path)==c['verification_references'][name],'Frozen verification reference hash mismatch: '+name)
        results[name]=compare_group(table_arrays(folder/name,grid,keys),table_arrays(path,grid,keys),tol,name)
    return results
