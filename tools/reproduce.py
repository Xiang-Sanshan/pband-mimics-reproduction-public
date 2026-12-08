"""Archived-data reproduction for the RSE 3.2 reviewer edition."""
import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
from release_contract import load_contract, paths
from fig6_access import check_config
from forward_inputs import describe_stand, runner_case
from submission_tables import table_files
from submission_fig6 import check_submission_fit
sys.path.insert(0, str(ROOT / 'analysis'))
from archived_fig04_table03 import FIG4, figure4, require, sha, table3
BUNDLED_FIG6_CONFIG = ROOT / 'paper/figures/fig06/refit_config.json'
FIG6_EXPORTS = ('validation.json','fig06_external.png','fig06_external.pdf','fig06_external.svg',
                'partial_curves.csv','partial_summaries.csv','structure_mass_curves.csv','structure_mass_summaries.csv')
FIG5_REFIT_EXPORTS=('strict_joint3_lowess_bootstrap_95.csv','elasticity_lowess_95.csv','run.json','validation.json')


def supplement_receipt(target,refit=False,raster=False):
    return f"verification_{target}_{'refit' if refit else 'frozen'}_{'raster' if raster else 'svg'}.json"


def supplement_paths(target,base,refit=False,raster=False):
    paths=[base/supplement_receipt(target,refit,raster)]
    if target in ('figure1','all'):
        paths.extend(base/'fig01'/name for name in ('Figure_1.svg','Figure_1.png','Figure_1.pdf','ray_geometry_verification.json'))
    if target in ('appendix','all'):
        paths.extend(base/'appendix'/f'Figure_{n}.{e}' for n in ('A1','B1') for e in ('png','pdf','svg'))
        paths.append(base/'appendix/Table_B1.csv')
    return paths


def output(path):
    requested = Path(path)
    target = ROOT / requested
    require(not requested.is_absolute() and target.resolve().is_relative_to(ROOT / 'outputs'),
            '--out must be a relative path confined to outputs/')
    guard(target)
    target.mkdir(parents=True, exist_ok=True)
    return target


def guard(path, file=False):
    """Reject linked ancestors/final files before any export is written."""
    boundary = ROOT / 'outputs'
    require(path.is_relative_to(boundary) and path.resolve().is_relative_to(boundary),
            'Export destination escapes outputs/')
    for part in (path, *path.parents):
        if part == ROOT: break
        require(not part.is_symlink() and not part.is_junction(), 'Linked export destination rejected')
    if path.exists():
        if file:
            require(path.is_file() and path.stat().st_nlink == 1, 'Export file is a directory or linked file')
        else:
            require(path.is_dir(), 'Export directory is not a directory')


def preflight(args, base):
    """Check every selected nested destination, including existing legacy exports."""
    if args.target=='all':guard(base/'analysis_summary.json',file=True)
    jobs = []
    if args.target=='figure5-refit':jobs.append((base/'fig05_refit',FIG5_REFIT_EXPORTS))
    if args.target in ('stands','all'):
        jobs.append((base/'stands',('sampled_design.csv','sampling_run.json','verification.json')))
    if args.target in ('figure1','appendix','all'):
        supplement=base/'supplement';guard(supplement)
        for path in supplement_paths(args.target,supplement,args.refit_appendix,args.raster_figure1):
            guard(path.parent);guard(path,file=True)
    if args.target=='figure6' or args.target=='all' and args.fig6_config:
        jobs.append((base/'fig06',FIG6_EXPORTS))
    if args.target in ('figure4', 'all'):
        names = ['analysis.json'] if args.no_render else [
            'verification.json', 'Figure_4.png', 'Figure_4.pdf', 'Figure_4.svg', 'preview.png']
        jobs.append((base / ('fig04_portable' if args.portable_fonts else 'fig04'), names))
    if args.target in ('tables', 'all'):
        jobs.append((base / 'tables', ['Table_1.csv', 'Table_2.csv']))
    if args.target == 'forward-inputs':
        jobs.append((base / 'forward', ['stand_parameters.json', 'mimics1_case.json']))
    if args.target == 'table3':
        jobs.append((base / 'table03', ['statistics.json', 'Table_3.csv']))
    if args.target in ('figure2', 'figure3', 'figure5', 'all'):
        meta = json.loads(paths()[1].read_text(encoding='utf-8'))
        for name, entry in meta['figures'].items():
            if args.target == 'all' or name[-1] == args.target[-1]:
                jobs.append((base / 'figures' / name,
                             [entry['stem']+'.'+ext for ext in ('png', 'pdf', 'svg')]+['layout_verification.json']))
    if args.target in ('figure7', 'all'):
        jobs.append((base / 'fig07', ['Figure_7.'+ext for ext in ('png', 'pdf', 'svg')]))
    for folder, names in jobs:
        guard(folder)
        for name in names: guard(folder / name, file=True)


def run(script, *args):
    subprocess.run([sys.executable, '-B', str(ROOT / script), *map(str, args)], cwd=ROOT, check=True)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def do_figure4(args):
    rows, result = figure4(args.input)
    folder = output(args.out) / ('fig04_portable' if args.portable_fonts else 'fig04')
    folder.mkdir(exist_ok=True)
    if not args.no_render:
        os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
        renderer = load_module('archived_fig04_render', FIG4 / 'render.py')
        renderer.render(rows, folder, portable_fonts=args.portable_fonts)
        verifier = load_module('archived_svg_verifier', ROOT / 'tools/verify_fig07.py')
        meta = json.loads((FIG4 / 'provenance.json').read_text(encoding='utf-8'))
        actual = verifier.svg_summary(folder / 'Figure_4.svg')
        reference = meta['reference_svg_summary']
        geometry_matches = actual == reference
        if args.portable_fonts:
            require(actual['viewbox'] == reference['viewbox'] and actual['panels'].keys() == reference['panels'].keys(),
                    'Portable Figure 4 panel coverage differs')
            for panel, info in actual['panels'].items():
                require(info['markers'] == reference['panels'][panel]['markers'] and
                        info['line_paths'] == reference['panels'][panel]['line_paths'],
                        f'Portable Figure 4 plotted series differ in {panel}')
        else:
            require(geometry_matches, 'Figure 4 SVG geometry/data/labels differ from pinned source')
        from PIL import Image
        with Image.open(folder / 'Figure_4.png') as image:
            require(image.size == (6300, 7200), 'Figure 4 PNG dimensions differ')
            image.verify()
        require((folder / 'Figure_4.pdf').read_bytes().startswith(b'%PDF-'), 'Invalid Figure 4 PDF')
        result['render'] = dict(mode='portable_fonts' if args.portable_fonts else 'strict_layout',
                              svg_geometry_matches=geometry_matches, png_dimensions=[6300, 7200],
                              output_sha256={e: sha(folder / f'Figure_4.{e}') for e in ('png', 'pdf', 'svg')},
                              png_byte_identical=sha(folder / 'Figure_4.png') == meta['references']['png'])
    receipt = 'analysis.json' if args.no_render else 'verification.json'
    (folder / receipt).write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


def do_table3(args):
    result = table3(args.input)
    folder = output(args.out) / 'table03'
    folder.mkdir(exist_ok=True)
    (folder / 'statistics.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    fields = ['low_window_Mg_ha', 'high_window_Mg_ha', 'n_low', 'n_high', 'polarization',
              'moisture_median_db', 'moisture_ci_low_db', 'moisture_ci_high_db',
              'dry_median_difference_db', 'dry_ci_low_db', 'dry_ci_high_db', 'moisture_display', 'dry_display']
    with (folder / 'Table_3.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for r in result['cells']:
            values = [str(r['low_window']), str(r['high_window']), *r['counts'], r['polarization'],
                      *r['moisture_db'], *r['dry_db'], r['moisture_display'], r['dry_display']]
            writer.writerow(dict(zip(fields, values, strict=True)))
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('stands','figure1', 'figure2', 'figure3', 'figure4', 'figure5', 'figure5-refit', 'figure6', 'figure7', 'appendix', 'tables', 'forward-inputs', 'table3', 'all'))
    parser.add_argument('--stand', help='Archived stand ID for forward-inputs (e.g. stand_025)')
    parser.add_argument('--out', default='outputs/rse32', help='relative directory under outputs/')
    parser.add_argument('--no-render', action='store_true', help='Figure 4: check numeric analysis without fonts')
    parser.add_argument('--portable-fonts', action='store_true', help='Figure 4: use Matplotlib fonts and save under fig04_portable/')
    parser.add_argument('--input', type=Path, help='Figure 4/Table 3: alternative file, checked against pinned contract')
    parser.add_argument('--raster-figure1', action='store_true', help='Use optional original Chromium/PDFium pixel-composition export')
    parser.add_argument('--refit-appendix', action='store_true', help='Recompute B1 LOWESS using optional Figure6 analysis dependencies')
    parser.add_argument('--fig6-config', type=Path, help='Override the bundled Fig. 6 CSV configuration; with all, include Fig. 6')
    parser.add_argument('--fig6-mode', choices=('validate','replay','refit'), help='Fig. 6 mode (default: replay); refit recomputes curves and bootstrap intervals')
    parser.epilog = 'The table3 target is a historical 3.0 archive, not a table in manuscript 3.2.'
    args = parser.parse_args()
    try:
        require(not args.input or args.target in ('figure4', 'table3'), '--input belongs to figure4/table3')
        require(not args.no_render or args.target == 'figure4', '--no-render belongs to figure4')
        require(not args.portable_fonts or (args.target == 'figure4' and not args.no_render),
                '--portable-fonts requires figure4 with rendering enabled')
        if args.target == 'figure6' and args.fig6_config is None:
            args.fig6_config = BUNDLED_FIG6_CONFIG
        require(not args.fig6_config or args.target in ('figure6','all'), '--fig6-config belongs to figure6/all')
        require(not args.raster_figure1 or args.target in ('figure1','all'), '--raster-figure1 belongs to figure1/all')
        require(not args.refit_appendix or args.target in ('appendix','all'), '--refit-appendix belongs to appendix/all')
        require(args.fig6_mode is None or args.fig6_config, '--fig6-mode requires --fig6-config')
        args.fig6_mode = args.fig6_mode or 'replay'
        require((args.target == 'forward-inputs') == bool(args.stand), 'forward-inputs requires --stand; this flag belongs to forward-inputs')
        if args.fig6_config:
            check_config(args.fig6_config)
        directory = output(args.out)
        if args.target == 'all' and (directory / 'table03').exists():
            raise ValueError('This output already contains historical Table 3. Select a fresh --out for RSE 3.2.')
        preflight(args, directory)
        base = directory.relative_to(ROOT)
        if args.target in ('tables', 'all'):
            for relative, contents in table_files().items():
                path = directory / relative
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(contents)
        if args.target == 'forward-inputs':
            description = describe_stand(args.stand)
            folder = directory / 'forward'
            folder.mkdir(exist_ok=True)
            (folder / 'stand_parameters.json').write_text(json.dumps(description, indent=2)+'\n', encoding='utf-8')
            case = runner_case(description['stand_id'])
            (folder / 'mimics1_case.json').write_text(json.dumps(case, indent=2)+'\n', encoding='utf-8')
        if args.target=='figure5-refit':run('tools/refit_fig05.py','--out',base/'fig05_refit')
        if args.target in ('stands','all'):
            run('tools/resample_stands500.py','--out',base/'stands')
        if args.target=='all':
            result=subprocess.run([sys.executable,'-B',str(ROOT/'tools/check_analysis.py')],
                                  cwd=ROOT,check=True,capture_output=True,text=True)
            (directory/'analysis_summary.json').write_text(result.stdout,encoding='utf-8')
        if args.target in ('figure1','appendix','all'):
            extra=[]
            if args.raster_figure1:extra.append('--raster-figure1')
            if args.refit_appendix:extra.append('--refit')
            run('tools/reproduce_supplement.py', args.target, '--out', base/'supplement', *extra)
        if args.target == 'figure6' or args.target == 'all' and args.fig6_config:
            run('tools/figure6_external.py','--config',args.fig6_config.resolve(),'--mode',args.fig6_mode,'--output',base/'fig06')
            if args.fig6_mode == 'refit':
                receipt = directory / 'fig06/validation.json'
                run('tools/verify_fig06_receipt.py', '--receipt', receipt)
                check_submission_fit(json.loads(receipt.read_text(encoding='utf-8')), load_contract()['fig6_submission_values'])
                print('PASS Fig. 6 submission RMSE, endpoint, interval and AGB comparisons')
        if args.target in ('figure4', 'all'): do_figure4(args)
        if args.target == 'table3':
            print('Historical final_3.0 repository Table 3.', file=sys.stderr)
            do_table3(args)
        if args.target in ('figure2', 'figure3', 'figure5', 'all'):
            selection = 'all' if args.target == 'all' else args.target[-1]
            run('tools/render_figures.py', selection, '--out', base / 'figures')
            if selection == 'all': run('tools/verify_figures.py', '--out', base / 'figures')
        if args.target in ('figure7', 'all'):
            run('tools/render_fig07.py', '--out', base / 'fig07')
            run('tools/verify_fig07.py', '--out', base / 'fig07')
    except (ValueError, OSError, KeyError, TypeError, ImportError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Reproduction failed: {exc}\n')


if __name__ == '__main__':
    main()
