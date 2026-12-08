"""Recreate the historical constrained LHS, without any solver, template or third-party package."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'analysis'))
from stand_sampling.sampler import build_temperate_stand_samples,AGB_STRATIFIED_500_SAMPLING
from stand_sampling.mass import compute_agb_components
from stand_sampling.quantization import CONFIG


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def require(value,message):
    if not value:raise ValueError(message)


def compare(rows,reference,label):
    require(len(rows)==len(reference)==500,'Exact design replay mismatch: row count '+label)
    for i,(r,w) in enumerate(zip(rows,reference,strict=True),1):
        for field,text in w.items():
            require(field in r and str(r[field])==text,
                    f'Exact design replay mismatch: {label} row {i} field {field}')
    return len(reference)*len(reference[0])


def verify(rows,historical=None):
    data=ROOT/'data/stands500';cells=0
    provenance=json.loads((data/'sampler_provenance.json').read_text(encoding='utf-8'))
    pin=provenance['screening_agb_projection']
    require(hashlib.sha256((data/pin['file']).read_bytes()).hexdigest()==pin['sha256'],
            'Original screening AGB reference hash mismatch')
    for name in ('stand_inputs.csv','design_coordinates.csv'):
        cells+=compare(rows,read(data/name),name)
    cells+=compare(rows,read(data/'sampling_agb_reference.csv'),'original screening AGB')
    primary=read(data/'derived_agb.csv');max_final_error=0.;max_legacy_error=0.;changed=0
    needles={r['field']:float(r['value']) for r in read(data/'fixed_controls.csv') if r['field'].startswith('needle.')}
    for r,p in zip(rows,primary,strict=True):
        legacy_error=abs(float(r['agb.total_Mg_ha'])-float(p['agb.old_no_needle_Mg_ha']))
        max_legacy_error=max(max_legacy_error,legacy_error)
        require(math.isclose(float(r['agb.total_Mg_ha']),float(p['agb.old_no_needle_Mg_ha']),rel_tol=3e-14,abs_tol=1e-14),
                'Later no-needle AGB annotation differs: '+r['stand_sample_id'])
        values={k.removeprefix('param.'):float(v) for k,v in r.items() if k.startswith('param.')}
        values.update(needles);final=compute_agb_components(values,include_needle=True).total_agb_Mg_ha
        error=abs(final-float(p['agb.total_Mg_ha']));max_final_error=max(max_final_error,error)
        require(math.isclose(final,float(p['agb.total_Mg_ha']),rel_tol=3e-14,abs_tol=1e-14),
                'Needle-inclusive AGB closure differs: '+r['stand_sample_id'])
        changed+=r['stand.agb_stratum']!=p['agb.corrected_interval']
    original_cells=None
    if historical:
        require(hashlib.sha256(historical.read_bytes()).hexdigest()==pin['source_sha256'],
                'Original design source hash mismatch')
        source=read(historical)
        require(source and len(source[0])==len(rows[0])==70 and set(source[0])==set(rows[0]),
                'Original design comparison requires exactly the original 70 fields')
        original_cells=compare(rows,source,'original 70-column design')
    return dict(rows=500,model_parameter_columns=29,exact_projected_cells=cells,exact_text_mismatches=0,
                original_design_cells=original_cells,historical_agb_used_for_sampling=True,
                needle_agb_used_for_sampling=False,max_final_needle_agb_abs_error=max_final_error,
                max_later_no_needle_annotation_abs_error=max_legacy_error,
                stands_changing_final_agb_interval=changed,
                quota_counts=dict(sorted(Counter(str(r['stand.agb_stratum'])+'/'+str(r['stand.diameter_class']) for r in rows).items())),
                lhs_batch_counts=dict(sorted(Counter(str(r['stand.lhs_batch']) for r in rows).items())))


def destination(folder):
    require(not folder.is_absolute(),'Output must be relative to this checkout')
    target=ROOT/folder;boundary=ROOT/'outputs'
    require(target.resolve().is_relative_to(boundary),'Output must stay under outputs/')
    for parent in (target,*target.parents):
        if parent==ROOT:break
        require(not parent.is_symlink() and not parent.is_junction(),'Linked output directory rejected')
    for name in ('sampled_design.csv','sampling_run.json','verification.json'):
        p=target/name
        require(not p.is_symlink() and not p.is_junction(),'Linked output file rejected')
        if p.exists():require(p.is_file() and p.stat().st_nlink==1,'Output is not a regular unlinked file')
    return target


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=CONFIG['seed'])
    p.add_argument('--out',type=Path,default=Path('outputs/sampling'))
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--check-only',action='store_true',help='Regenerate and compare in memory; no writes')
    mode.add_argument('--generate-only',action='store_true',help='Generate using code/config only, without opening archived result tables')
    mode.add_argument('--verify-only',action='store_true',help='Compare a previously generated sampled_design.csv')
    p.add_argument('--source-design',type=Path,help='Optional read-only original 70-column CSV comparison; never a generation input')
    a=p.parse_args()
    try:
        require(not (a.generate_only and a.source_design),'Original results cannot be a generation input')
        target=destination(a.out)
        rows=read(target/'sampled_design.csv') if a.verify_only else build_temperate_stand_samples(
            CONFIG['sample_count'],a.seed,sampling_strategy=CONFIG['sampling_strategy'])
        report=dict(seed=a.seed,python=platform.python_version(),platform=platform.system(),
                    generated=not a.verify_only,generation_uses_archived_design=False,
                    dependency_scope='CPython standard library only',physical_solver_calls=0,
                    verification_status='NOT_REQUESTED_GENERATION_ONLY' if a.generate_only else 'PASS_EXACT_DESIGN')
        if not a.generate_only:report.update(verify(rows,a.source_design))
        if not a.check_only:
            target.mkdir(parents=True,exist_ok=True)
            if not a.verify_only:
                with (target/'sampled_design.csv').open('w',encoding='utf-8',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
            report['sampled_csv_sha256']=hashlib.sha256((target/'sampled_design.csv').read_bytes()).hexdigest()
            if not a.verify_only:
                (target/'sampling_run.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
            # A fresh unverified generation must not leave a stale positive receipt.
            (target/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,indent=2))
    except (OSError,ValueError,KeyError,RuntimeError) as exc:p.exit(1,f'Stand resampling failed: {exc}\n')


if __name__=='__main__':main()
