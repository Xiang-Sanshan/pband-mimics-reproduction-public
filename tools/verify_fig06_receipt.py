"""Check a compact Figure6 execution receipt without external tables or numerical libraries."""
import argparse,json,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONFIGS=('partial','structure_mass');GROUPS={m+' '+p for m in ('MIMICS-I','PolSARproSim+') for p in ('HH','HV','VV')}
REFERENCE=ROOT/'docs/validation/fig06_recheck.json'
def require(ok,message):
    if not ok:raise ValueError(message)
def number(v):
    require(isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v),'Nonfinite/non-numeric receipt value')
    return v
def verify(path,reference=REFERENCE):
    r=json.loads(Path(path).read_text(encoding='utf-8'));expected=json.loads(Path(reference).read_text(encoding='utf-8'))
    pins=json.loads((ROOT/'paper/figures/fig06/external_config.example.json').read_text(encoding='utf-8'))
    require(r['schema']=='fig06-validation-v1' and r['mode']=='refit','Requires actual statistical refit receipt')
    require(r['physical_solver_run'] is False and r['bootstrap_refit_run'] is True,'Wrong execution layer')
    require(r['source_inputs_unchanged_after_run'] is True and r['exact_support_and_finite_masks'] is True,'Missing exact source/support evidence')
    require(r['bootstrap_replicates_per_group']==300 and r['minimum_supported_replicates']==285 and r['tolerance_db']==1e-7,'Changed protocol')
    require(r['bootstrap_seed']=='20260930 + 10*model_index + polarization_index','Changed bootstrap seed')
    require(r['model_order']==['MIMICS-I','PolSARproSim+'] and r['polarization_order']==['HH','HV','VV'],'Changed sequence')
    maxcurve=maxci=maxsummary=0.
    for c in CONFIGS:
        require(r['external_input_sha256'][c]=={k:v['sha256'] for k,v in pins['configurations'][c].items()},'Source role/hash mismatch')
        a=r['identity'][c];e=expected['identity'][c]
        require(a['stand_count']==500 and a['rows']==3000 and a['reference_AGB_300_430_count']==112 and a['reference_AGB_gt430_count']==9,'Cohort/contrast population changed')
        require(a['identity_sha256']==e['identity_sha256'],'Paired ID/AGB identity differs')
        require(a['packaged_agb_atol_Mg_ha']==1e-10 and number(a['packaged_agb_max_abs_Mg_ha'])<=1e-10 and number(a['packaged_mimics_power_max_abs'])<=1e-12,'Packaged reference differs')
        require(set(r['refit_errors'][c])==set(r['bootstrap_support'][c])==set(r['contrasts_430_minus300_db'][c])==GROUPS,'Missing/duplicate refit group')
        for group in GROUPS:
            errors=r['refit_errors'][c][group]
            require(set(errors)=={'curve_max_abs_db','summary_max_abs_db','pointwise_ci_max_abs_db'},'Missing error metric')
            require(all(0<=number(v)<=1e-7 for v in errors.values()),'Refit outside declared tolerance')
            maxcurve=max(maxcurve,errors['curve_max_abs_db']);maxci=max(maxci,errors['pointwise_ci_max_abs_db']);maxsummary=max(maxsummary,errors['summary_max_abs_db'])
            s=r['bootstrap_support'][c][group]
            require(285<=s['contrast_valid_replicates']<=300,'Insufficient contrast support')
            require(s==expected['bootstrap_support'][c][group],'Bootstrap counts or finite mask differs')
            require(0<=s['minimum']<=s['maximum']<=300 and all(re.fullmatch('[0-9a-f]{64}',s[k]) for k in ('counts_sha256','finite_mask_sha256')),'Invalid support fingerprint')
            q=r['contrasts_430_minus300_db'][c][group];eq=expected['contrasts_430_minus300_db'][c][group]
            require(set(q)==set(eq) and all(abs(number(q[k])-number(eq[k]))<=1e-7 for k in eq),'Contrast or original interval differs')
            require(q['ci025_db']<=q['delta_430_minus300_db']<=q['ci975_db'],'Invalid interval')
    render=r['render'];require((render['panel_count'],render['curve_count'],render['grid_count'])==(6,9,405),'Changed panel/grid contract')
    require(set(render['rmse_db'])=={'HH','HV','VV'},'Missing polarization RMSE')
    for p in ('HH','HV','VV'):
        require(len(render['rmse_db'][p])==2 and all(abs(number(a)-number(b))<=1e-7 for a,b in zip(render['rmse_db'][p],expected['render']['rmse_db'][p])),'Relative curve RMSE differs')
    return dict(passed=True,groups=12,paired_stands=500,grid=405,curve_max_abs_db=maxcurve,pointwise_ci_max_abs_db=maxci,summary_max_abs_db=maxsummary,physical_solver_calls=0,scope='Recorded external-table statistical refit, not physical regeneration')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--receipt',type=Path,default=ROOT/'docs/validation/fig06_final32.json');a=p.parse_args()
    try:print(json.dumps(verify(a.receipt),indent=2))
    except (ValueError,KeyError,OSError,TypeError) as ex:p.exit(2,'Fig6 receipt: '+str(ex)+'\n')
if __name__=='__main__':main()
