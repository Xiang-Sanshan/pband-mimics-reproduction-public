"""Author E07 paired-response analysis, no simulator execution."""
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics as st

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / 'paper/figures/appendix'
POLS = ('HH', 'HV', 'VV')
ARMS = ('full', 'without_branches', 'without_leaves', 'without_needles')


def require(value, message):
    if not value: raise ValueError(message)


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))


def quantile(values, q):
    x=sorted(values); t=(len(x)-1)*q; i,j=math.floor(t),math.ceil(t)
    return x[i]+(x[j]-x[i])*(t-i)


def analyze(path=None, refit=False):
    path=Path(path) if path else AREA/'E07_paired_points.csv'
    rows=read(path); ids={r['stand_id'] for r in rows}
    keyed={(r['stand_id'],r['arm'],r['polarization']):r for r in rows}
    require(len(rows)==len(keyed)==6000 and len(ids)==500 and set(keyed)==
            {(s,a,p) for s in ids for a in ARMS for p in POLS},
            'Expected 500 stands x 4 arms x HH/HV/VV exactly once')
    meta=json.loads((AREA.parent/'supplement_provenance.json').read_text(encoding='utf-8'))['appendix']
    require(sha(path)==meta['tables']['E07_paired_points.csv'],'E07 paired source checksum mismatch')
    def close(x,y): require(math.isfinite(x) and math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-14),'E07 statistic/reference mismatch')
    for r in rows:
        base=keyed[r['stand_id'],'full',r['polarization']]
        full,power=float(base['DC_linear']),float(r['DC_linear'])
        require(min(full,power)>0 and all(map(math.isfinite,(full,power))),'Nonpositive or nonfinite DC response')
        require(r['reference_AGB_Mg_ha']==base['reference_AGB_Mg_ha'],'Intact reference AGB mismatch')
        close(power/full,float(r['ratio_to_full']))
        close((full-power)/full,float(r['net_removal_effect']))
        close(10*math.log10(power),float(r['DC_dB']))
    reference=read(AREA/'E07_summary.csv')
    require(sha(AREA/'E07_summary.csv')==meta['tables']['E07_summary.csv'],'E07 summary checksum mismatch')
    require({(r['arm'],r['polarization']) for r in reference}=={(a,p) for a in ARMS for p in POLS} and len(reference)==12,
            'E07 summary key grid mismatch')
    summaries=[]
    for a in ARMS:
        for pol in POLS:
            g=[r for r in rows if r['arm']==a and r['polarization']==pol]
            effects=[(float(keyed[r['stand_id'],'full',pol]['DC_linear'])-float(r['DC_linear']))/
                     float(keyed[r['stand_id'],'full',pol]['DC_linear']) for r in g]
            s=dict(arm=a,polarization=pol,n=500,median_DC_linear=st.median(float(r['DC_linear']) for r in g),
                   median_paired_ratio=st.median(float(r['DC_linear'])/float(keyed[r['stand_id'],'full',pol]['DC_linear']) for r in g),
                   median_net_removal_effect=st.median(effects),
                   **{name:quantile(effects,q) for name,q in [('effect_q025',.025),('effect_q25',.25),('effect_q75',.75),('effect_q975',.975)]},
                   reduced_count=sum(v>0 for v in effects),increased_count=sum(v<0 for v in effects),rounded_zero_count=sum(v==0 for v in effects))
            ref=next(r for r in reference if (r['arm'],r['polarization'])==(a,pol))
            for k,v in s.items():
                if isinstance(v,str): require(v==ref[k],'E07 summary label mismatch')
                else: close(v,float(ref[k]))
            summaries.append(s)
    curves=read(AREA/'E07_fitted_curves.csv')
    require(sha(AREA/'E07_fitted_curves.csv')==meta['tables']['E07_fitted_curves.csv'],'E07 fitted source checksum mismatch')
    curvekeys={(r['arm'],r['polarization'],r['reference_AGB_Mg_ha']) for r in curves}
    grid={r['reference_AGB_Mg_ha'] for r in rows if r['arm']=='full' and r['polarization']=='HH'}
    require(len(curves)==len(curvekeys)==6000 and len(grid)==500 and curvekeys=={(a,p,x) for a in ARMS for p in POLS for x in grid},
            'E07 curve grid incomplete or duplicated')
    result=dict(paired_records=6000,stands=500,summaries=summaries,tableB1=[
        dict(arm=s['arm'],polarization=s['polarization'],change_percent=-100*s['median_net_removal_effect'],
             display_percent=f"{-100*s['median_net_removal_effect']:+.2f}") for s in summaries if s['arm']!='full'],
        fit_execution='FROZEN_CURVES_ONLY',solver_execution='NOT_RUN',whiskers='stand percentiles, not bootstrap CIs')
    if refit:
        import numpy as np
        from statsmodels.nonparametric.smoothers_lowess import lowess
        errors=[]
        for a in ARMS:
            for pol in POLS:
                g=[r for r in rows if r['arm']==a and r['polarization']==pol]
                fitted=lowess(np.array([float(r['DC_linear']) for r in g]),np.array([float(r['reference_AGB_Mg_ha']) for r in g]),frac=.25,it=2,return_sorted=True)
                ref=[r for r in curves if r['arm']==a and r['polarization']==pol]
                for (x,y),r in zip(fitted,ref,strict=True):
                    close(float(x),float(r['reference_AGB_Mg_ha']));close(float(y),float(r['DC_linear_fitted']))
                    errors.append(abs(float(y)-float(r['DC_linear_fitted'])))
        result.update(fit_execution='LOWESS_REFIT',maximum_fit_error=max(errors))
    return result
