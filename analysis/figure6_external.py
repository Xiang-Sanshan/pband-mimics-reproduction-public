"""Author-written external-table Figure 6 validation, refitting and replay.

No simulator or simulator-derived input is distributed with this module.
"""
import csv
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLS = ('HH', 'HV', 'VV')
MODELS = ('MIMICS-I', 'PolSARproSim+')
CONFIGS = ('partial', 'structure_mass')
COORD = 'reference_agb_Mg_ha'
GRID = tuple(range(60, 465))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def optional_number(value):
    """CSV writers encode unsupported percentile cells as empty strings."""
    return float('nan') if value in ('',None) else float(value)

def read_artifact(record, base):
    path = Path(record['path'])
    if not path.is_absolute(): path = base / path
    if not path.is_file(): raise ValueError('missing external input: ' + path.name)
    if sha(path) != record['sha256']: raise ValueError('external input SHA-256 mismatch: ' + path.name)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))

def validate_points(rows, expected_n=500):
    required = {'model', 'stand_id', 'polarization', COORD, 'actual_agb_Mg_ha', 'power'}
    seen = {}; agb = {}; actual = {}; ids = set()
    for row in rows:
        if not required.issubset(row): raise ValueError('missing required point fields')
        if row['model'] not in MODELS or row['polarization'] not in POLS:
            raise ValueError('unknown model/polarization label')
        sid = row['stand_id']
        if not sid or sid.strip() != sid: raise ValueError('invalid stand ID')
        key = (row['model'], sid, row['polarization'])
        if key in seen: raise ValueError('duplicate model/stand/polarization')
        seen[key] = row; ids.add(sid)
        vals = [float(row[k]) for k in (COORD, 'actual_agb_Mg_ha', 'power')]
        if not all(math.isfinite(v) and v > 0 for v in vals):
            raise ValueError('AGB and power must be finite positive numbers')
        if sid in agb and abs(agb[sid] - vals[0]) > 1e-8:
            raise ValueError('mispaired reference AGB across model/polarization')
        agb[sid] = vals[0]
        mass_key=(row['model'],sid)
        if mass_key in actual and abs(actual[mass_key]-vals[1])>1e-8:
            raise ValueError('actual AGB differs across polarizations')
        actual[mass_key]=vals[1]
        if row['model'] == MODELS[0] and abs(vals[1]-vals[0]) > 1e-8:
            raise ValueError('MIMICS actual/reference AGB mismatch')
    expected = {(m, sid, p) for m in MODELS for sid in ids for p in POLS}
    if len(ids) != expected_n or set(seen) != expected:
        raise ValueError('incomplete paired stand/polarization coverage')
    return dict(stand_count=len(ids), rows=len(rows), ids=sorted(ids), reference_agb=agb)

def validate_cross_configuration(points):
    audits = {c: validate_points(points[c]) for c in CONFIGS}
    if audits['partial']['ids'] != audits['structure_mass']['ids']:
        raise ValueError('configuration stand ID sets differ')
    left = {(r['stand_id'], r['polarization']): r for r in points['partial'] if r['model']==MODELS[0]}
    right = {(r['stand_id'], r['polarization']): r for r in points['structure_mass'] if r['model']==MODELS[0]}
    for key in left:
        for field in (COORD, 'power'):
            if not math.isclose(float(left[key][field]), float(right[key][field]), rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError('common MIMICS source differs across configurations')
    return {c: dict(stand_count=a['stand_count'], rows=a['rows']) for c,a in audits.items()}


def compact_pairing(points):
    """Bind analysis identity to packaged design/AGB and forward responses, not geometry equivalence."""
    with (ROOT/'data/stands500/derived_agb.csv').open(encoding='utf-8-sig',newline='') as f:
        agb={r['stand_sample_id']:float(r['agb.total_Mg_ha']) for r in csv.DictReader(f)}
    with (ROOT/'data/analysis/fig02_pband_responses.csv').open(encoding='utf-8-sig',newline='') as f:
        forward={r['stand_id']:r for r in csv.DictReader(f)}
    if len(agb)!=500 or set(agb)!=set(forward):raise ValueError('packaged cohort identity differs')
    result={}
    for c in CONFIGS:
        audit=validate_points(points[c]);ids=audit['ids']
        if set(ids)!=set(agb):raise ValueError('external IDs differ from packaged500 cohort')
        agb_error=max(abs(float(r[COORD])-agb[r['stand_id']]) for r in points[c])
        power_error=max(abs(float(r['power'])-10**(float(forward[r['stand_id']][r['polarization'].lower()+'_total_db'])/10)) for r in points[c] if r['model']==MODELS[0])
        if agb_error>1e-10 or power_error>1e-12:raise ValueError('packaged AGB/reference response mismatch')
        sims={r['stand_id']:float(r['actual_agb_Mg_ha'])/float(r[COORD]) for r in points[c] if r['model']==MODELS[1]}
        ratios=sorted(sims.values())
        identity=[[sid,format(audit['reference_agb'][sid],'.17g')] for sid in ids]
        result[c]=dict(stand_count=500,rows=3000,identity_sha256=hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest(),packaged_agb_max_abs_Mg_ha=agb_error,packaged_mimics_power_max_abs=power_error,reference_AGB_300_430_count=sum(300<=agb[s]<=430 for s in ids),reference_AGB_gt430_count=sum(agb[s]>430 for s in ids),packaged_agb_atol_Mg_ha=1e-10,actual_over_reference=dict(minimum=ratios[0],median=(ratios[249]+ratios[250])/2,maximum=ratios[-1]))
    return result

def support_receipt(rows):
    import struct
    counts=[int(r['bootstrap_valid_n']) for r in rows]
    mask=[[math.isfinite(optional_number(r[k])) for k in ('ci025_db','ci975_db')] for r in rows]
    return dict(counts_sha256=hashlib.sha256(struct.pack('<405i',*counts)).hexdigest(),finite_mask_sha256=hashlib.sha256(json.dumps(mask,separators=(',',':')).encode()).hexdigest(),minimum=min(counts),maximum=max(counts))

def frozen_contract(curves, summaries):
    cs={}; ss={}
    expected={(m,p,float(x)) for m in MODELS for p in POLS for x in GRID}
    for config in CONFIGS:
        c=[r for r in curves[config] if r['coordinate']==COORD]
        s=[r for r in summaries[config] if r['coordinate']==COORD]
        cg={(r['model'],r['polarization'],float(r['agb_Mg_ha'])):r for r in c}
        sg={(r['model'],r['polarization']):r for r in s}
        if len(cg)!=len(c) or set(cg)!=expected: raise ValueError('incomplete/duplicate frozen curve panels or grid')
        if len(sg)!=len(s) or set(sg)!={(m,p) for m in MODELS for p in POLS}: raise ValueError('incomplete/duplicate summary panels')
        for (m,p),r in sg.items():
            if int(r['n'])!=500 or not 285<=int(r['valid_replicates'])<=300: raise ValueError('invalid stand/bootstrap count')
            for x in GRID:
                q=cg[m,p,float(x)]
                power=float(q['power'])
                if not math.isfinite(power) or power<=0 or not math.isfinite(float(q['relative_db'])): raise ValueError('invalid frozen power')
                relative=10*math.log10(float(q['power'])/float(cg[m,p,100.]['power']))
                if abs(relative-float(q['relative_db']))>1e-10: raise ValueError('normalization mismatch')
            delta=float(cg[m,p,430.]['relative_db'])-float(cg[m,p,300.]['relative_db'])
            if abs(delta-float(r['delta_430_minus300_db']))>1e-10: raise ValueError('contrast mismatch')
            if not float(r['ci025_db'])<=delta<=float(r['ci975_db']): raise ValueError('invalid contrast interval')
        cs[config]=cg;ss[config]=sg
    for key in cs['partial']:
        if key[0]==MODELS[0]:
            left=cs['partial'][key];right=cs['structure_mass'][key]
            for field in ('power','relative_db','ci025_db','ci975_db','bootstrap_valid_n'):
                a=optional_number(left[field]);b=optional_number(right[field])
                if not ((math.isnan(a) and math.isnan(b)) or math.isclose(a,b,rel_tol=0,abs_tol=1e-12)):
                    raise ValueError('frozen common MIMICS curve differs')
    return cs,ss

def refit_group(rows, model, pol):
    """Original numerical protocol, freshly implemented around external libraries.

    Seeds/row order deliberately reproduce the archived stand-bootstrap protocol.
    These are individual configuration CIs, never CIs on model differences.
    """
    import numpy as np
    from scipy.interpolate import PchipInterpolator
    from statsmodels.nonparametric.smoothers_lowess import lowess
    group=sorted((r for r in rows if r['model']==model and r['polarization']==pol),key=lambda r:r['stand_id'])
    x=np.array([float(r[COORD]) for r in group]); y=np.array([float(r['power']) for r in group])
    if len(group)!=500: raise ValueError('refit requires exactly 500 paired stands')
    def fit(xx,yy):
        q=lowess(yy,xx,frac=.25,it=2,return_sorted=True)
        ux, inv=np.unique(q[:,0],return_inverse=True)
        fitted=PchipInterpolator(ux,np.bincount(inv,weights=q[:,1])/np.bincount(inv),extrapolate=False)(GRID)
        fitted[fitted<=0]=np.nan
        return fitted
    power=fit(x,y);anchor=GRID.index(100)
    if not np.isfinite(power).all(): raise ValueError('point fit lacks 60..464 support')
    seed=20260930+10*MODELS.index(model)+POLS.index(pol)
    picks=np.random.default_rng(seed).integers(0,500,(300,500))
    rep=[];contrasts=[]
    for pick in picks:
        q=fit(x[pick],y[pick]); rep.append(10*np.log10(q/q[anchor]))
        contrasts.append(10*np.log10(q[GRID.index(430)]/q[GRID.index(300)]))
    rep=np.array(rep);valid=np.isfinite(rep).sum(axis=0)
    lo=np.full(len(GRID),np.nan);hi=lo.copy()
    for k in np.where(valid>=285)[0]:lo[k],hi[k]=np.nanquantile(rep[:,k],[.025,.975])
    contrasts=np.array(contrasts);contrasts=contrasts[np.isfinite(contrasts)]
    if len(contrasts)<285: raise ValueError('insufficient supported contrast replicates')
    relative=10*np.log10(power/power[anchor])
    curve=[dict(model=model,polarization=pol,coordinate=COORD,agb_Mg_ha=float(x),power=float(power[k]),relative_db=float(relative[k]),ci025_db=float(lo[k]),ci975_db=float(hi[k]),bootstrap_valid_n=int(valid[k])) for k,x in enumerate(GRID)]
    a,b=np.quantile(contrasts,[.025,.975])
    summary=dict(model=model,polarization=pol,coordinate=COORD,n=500,seed=seed,valid_replicates=len(contrasts),delta_430_minus300_db=float(relative[GRID.index(430)]-relative[GRID.index(300)]),ci025_db=float(a),ci975_db=float(b))
    return curve,summary

def output_directory(value):
    from tools.reproduce import guard, FIG6_EXPORTS
    requested=ROOT/value
    guard(requested)
    out=requested.resolve();allowed=ROOT/'outputs'
    if out==allowed or allowed not in out.parents: raise ValueError('output must be a child of repository outputs/')
    for name in FIG6_EXPORTS:guard(requested/name,file=True)
    return out

def render(curves,summaries,out):
    os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'.cache'/'matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cs,ss=frozen_contract(curves,summaries)
    labels=('MIMICS-I','Partial match','Structure + mass')
    choices=(('partial',MODELS[0]),('partial',MODELS[1]),('structure_mass',MODELS[1]))
    colors=('#0072B2','#D55E00','#007E69')
    fig,axes=plt.subplots(2,3,figsize=(10,5.5),gridspec_kw={'height_ratios':[1.7,1]})
    all_y=[float(cs[c][m,p,float(x)]['relative_db']) for c,m in choices for p in POLS for x in GRID]
    ylim=(math.floor(min(all_y))-.08,math.ceil(max(all_y))+.08)
    rmses={}
    for j,p in enumerate(POLS):
        values=[]
        for i,(config,m) in enumerate(choices):
            y=[float(cs[config][m,p,float(x)]['relative_db']) for x in GRID]; values.append(y)
            axes[0,j].plot(GRID,y,color=colors[i],ls='--' if i==1 else '-',label=labels[i])
            s=ss[config][m,p];v=float(s['delta_430_minus300_db']);lo=float(s['ci025_db']);hi=float(s['ci975_db'])
            axes[1,j].errorbar(v,2-i,xerr=[[v-lo],[hi-v]],fmt=('o','s','D')[i],color=colors[i],capsize=3)
        rmses[p]=[math.sqrt(sum((a-b)**2 for a,b in zip(values[0],values[i]))/405) for i in (1,2)]
        axes[0,j].set(xlabel='Reference AGB (Mg/ha)',xlim=(60,464),ylim=ylim,xticks=(60,150,250,350,450))
        axes[0,j].set_title(f'({chr(97+j)}) {p}',loc='left')
        axes[0,j].set_title(f'RMSE: {rmses[p][0]:.2f} to {rmses[p][1]:.2f} dB',loc='right',fontsize=8)
        axes[1,j].set(title=f'({chr(100+j)}) {p}',yticks=(0,1,2),yticklabels=labels[::-1] if j==0 else ('','',''),xlabel='Fitted contrast 430 - 300 (dB)',xlim=(-1.03,1.53))
        for a in axes[:,j]:a.spines[['top','right']].set_visible(False);a.grid(alpha=.2)
    axes[0,0].set_ylabel('10 log10[F(A)/F(100)] (dB)')
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc='upper center',ncol=3,frameon=False)
    fig.tight_layout(rect=(0,0,1,.92))
    for ext in ('png','svg','pdf'):fig.savefig(out/f'fig06_external.{ext}',dpi=180)
    plt.close(fig)
    return dict(panel_count=6,curve_count=9,grid_count=405,rmse_db=rmses,layout='same six-panel semantics; portable layout, not pixel-identical')

def run(config_path, mode='replay', output='outputs/fig06_external'):
    config_path=Path(config_path).resolve(); config=json.loads(config_path.read_text(encoding='utf-8-sig'))
    if config.get('schema')!='fig06-external-v1':raise ValueError('unknown config schema')
    if set(config['configurations'])!=set(CONFIGS):raise ValueError('exactly partial and structure_mass configurations required')
    pinned=json.loads((ROOT/'paper/figures/fig06/external_config.example.json').read_text(encoding='utf-8'))
    for c in CONFIGS:
        for role in ('points','curves','summaries'):
            if config['configurations'][c][role]['sha256'] != pinned['configurations'][c][role]['sha256']:
                raise ValueError('external source assignment mismatch: '+c+'/'+role)
    points={};curves={};summaries={};hashes={}
    for c in CONFIGS:
        records=config['configurations'][c]
        if set(records)!={'points','curves','summaries'}: raise ValueError('points, curves, summaries records required')
        values={k:read_artifact(v,config_path.parent) for k,v in records.items()}
        points[c]=values['points'];curves[c]=values['curves'];summaries[c]=values['summaries']
        hashes[c]={k:v['sha256'] for k,v in records.items()}
    pairing=validate_cross_configuration(points);frozen_contract(curves,summaries)
    identity=compact_pairing(points)
    report=dict(schema='fig06-validation-v1',mode=mode,paper_version=(ROOT/'VERSION').read_text(encoding='utf-8').strip(),external_input_sha256=hashes,pairing=pairing,physical_solver_run=False,bootstrap_refit_run=False,identity=identity)
    out=output_directory(output);out.mkdir(parents=True,exist_ok=True)
    if mode=='refit':
        errors={};supports={};new_curves={};new_summaries={}
        for c in CONFIGS:
            new_curves[c]=[];new_summaries[c]=[]; errors[c]={};supports[c]={}
            frozen_c,frozen_s=frozen_contract(curves,summaries)
            for m in MODELS:
                for p in POLS:
                    cc,ss=refit_group(points[c],m,p)
                    if ss['valid_replicates']!=int(frozen_s[c][m,p]['valid_replicates']):raise ValueError('contrast bootstrap support differs')
                    supports[c][m+' '+p]=dict(support_receipt(cc),contrast_valid_replicates=ss['valid_replicates'])
                    errors[c][m+' '+p]=dict(curve_max_abs_db=max(abs(r['relative_db']-float(frozen_c[c][m,p,r['agb_Mg_ha']]['relative_db'])) for r in cc),summary_max_abs_db=max(abs(ss[k]-float(frozen_s[c][m,p][k])) for k in ('delta_430_minus300_db','ci025_db','ci975_db')),pointwise_ci_max_abs_db=max(abs(r[field]-optional_number(frozen_c[c][m,p,r['agb_Mg_ha']][field])) for r in cc for field in ('ci025_db','ci975_db') if math.isfinite(r[field])))
                    for r in cc:
                        old=frozen_c[c][m,p,r['agb_Mg_ha']]
                        if r['bootstrap_valid_n']!=int(old['bootstrap_valid_n']):raise ValueError('bootstrap support differs')
                        for field in ('ci025_db','ci975_db'):
                            if math.isfinite(r[field])!=math.isfinite(optional_number(old[field])):raise ValueError('bootstrap CI support differs')
                    if max(errors[c][m+' '+p].values())>1e-7:raise ValueError('refit differs from frozen results beyond 1e-7 dB')
                    new_curves[c].extend(cc);new_summaries[c].append(ss)
        curves=new_curves;summaries=new_summaries;report.update(bootstrap_refit_run=True,refit_errors=errors,bootstrap_support=supports,exact_support_and_finite_masks=True,tolerance_db=1e-7,bootstrap_replicates_per_group=300,minimum_supported_replicates=285,model_order=list(MODELS),polarization_order=list(POLS),bootstrap_seed='20260930 + 10*model_index + polarization_index')
        import importlib.metadata
        report['software']={name:importlib.metadata.version(name) for name in ('numpy','scipy','statsmodels','matplotlib')}
        for c in CONFIGS:
            for name,rows in (('curves',curves[c]),('summaries',summaries[c])):
                with (out/(c+'_'+name+'.csv')).open('w',newline='',encoding='utf-8') as stream:
                    writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    elif mode not in ('replay','validate'):raise ValueError('unknown mode')
    report['contrasts_430_minus300_db']={c:{r['model']+' '+r['polarization']:{k:float(r[k]) for k in ('delta_430_minus300_db','ci025_db','ci975_db')} for r in summaries[c] if r['coordinate']==COORD} for c in CONFIGS}
    if mode!='validate':report['render']=render(curves,summaries,out)
    for c in CONFIGS:
        for role,record in config['configurations'][c].items():
            path=Path(record['path']);path=path if path.is_absolute() else config_path.parent/path
            if sha(path)!=record['sha256']:raise ValueError('external input changed during run')
    report['source_inputs_unchanged_after_run']=True
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report
