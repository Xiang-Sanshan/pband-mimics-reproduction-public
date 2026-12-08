"""Regenerate Fig5 statistics from packaged stand data; frozen curves are verification only."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'analysis'))
from fig05_refit import load_inputs,generate,write_tables,verify_tables,sha,require,UPPER,MIDDLE

EXPORTS=(UPPER,MIDDLE,'run.json','validation.json')


def destination(path):
    require(not path.is_absolute(),'Output must be relative to the checkout')
    target=ROOT/path;boundary=ROOT/'outputs'
    require(target.resolve()!=boundary and target.resolve().is_relative_to(boundary),'Output must stay below outputs/')
    for p in (target,*target.parents):
        if p==ROOT:break
        require(not p.is_symlink() and not p.is_junction(),'Linked output directory rejected')
    for name in EXPORTS:
        p=target/name
        require(not p.is_symlink() and not p.is_junction(),'Linked output file rejected')
        if p.exists():require(p.is_file() and p.stat().st_nlink==1,'Output file is not a regular unlinked file')
    return target


def write_json(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=Path('outputs/fig05_refit'))
    p.add_argument('--workers',type=int,choices=range(1,5),default=2)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--check-inputs',action='store_true')
    modes.add_argument('--generate-only',action='store_true',help='Never open frozen fitted curves/intervals')
    modes.add_argument('--verify-only',action='store_true',help='Check existing output; no new fits/bootstrap')
    a=p.parse_args()
    try:
        target=destination(a.out);c,ids,x,strata,y,grid=load_inputs()
        version_file = ROOT / 'VERSION'
        paper_version = version_file.read_text(encoding='utf-8').strip() if version_file.is_file() else c['paper_version']
        report=dict(schema=c['schema'],paper_version=paper_version,
                    scientific_contract_version=c['paper_version'],settings=c['settings'],
                    declared_acceptance=c['acceptance'],generation_inputs=c['generation_inputs'],
                    stands=len(ids),curves=12,grid_points=len(grid),physical_solver_calls=0,fresh_ad_calls=0)
        if a.check_inputs:
            report.update(status='PASS_INPUT_CONTRACT',bootstrap_refit_run=False)
            print(json.dumps(report,indent=2));return
        if a.verify_only:
            report.update(status='PASS_RECOMPUTED_TABLE_COMPARISON',bootstrap_refit_run=False,
                          verification=verify_tables(target,c,grid),output_csv_sha256={n:sha(target/n) for n in (UPPER,MIDDLE)})
            write_json(target/'validation.json',report)
        else:
            target.mkdir(parents=True,exist_ok=True);start=time.perf_counter()
            arrays,run=generate(c,x,strata,y,grid,a.workers,
                                lambda n:print(f'Fig5 bootstrap {n}/1000',file=sys.stderr,flush=True))
            report.update(bootstrap_refit_run=True,run=run,
                          software={name:importlib.metadata.version(name) for name in ('numpy','scipy','statsmodels')},
                          elapsed_seconds=time.perf_counter()-start)
            with tempfile.TemporaryDirectory(dir=target,prefix='.fig05-refit-') as tmp:
                stage=Path(tmp);write_tables(stage,arrays,grid)
                report['output_csv_sha256']={n:sha(stage/n) for n in (UPPER,MIDDLE)}
                report['status']='GENERATED_NOT_ARCHIVE_VERIFIED'
                write_json(stage/'run.json',report)
                if not a.generate_only:
                    report.update(status='PASS_STATISTICAL_REFIT',verification=verify_tables(stage,c,grid))
                write_json(stage/'validation.json',report)
                destination(a.out)
                for name in EXPORTS:(stage/name).replace(target/name)
        print(json.dumps(report,indent=2))
    except (OSError,ValueError,KeyError,ImportError,RuntimeError) as exc:p.exit(1,f'Fig5 refit failed: {exc}\n')


if __name__=='__main__':main()
