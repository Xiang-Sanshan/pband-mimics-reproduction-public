"""Offline RSE 3.2 reviewer entry point. See README.md."""
import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'analysis')]
from receipt_plot import receipt_outputs
from release_contract import load_contract, paths
from reproduce import guard, output
from submission_fig6 import check_submission_fit
from submission_tables import check_appendix_table, table_files
from revision_v323 import reproduce as reproduce_revision
from supplement import analyze
from verify_fig06_receipt import verify as verify_receipt

RECEIPT = ROOT / 'docs/validation/fig06_final32.json'
BASE = 'outputs/reviewer'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def check_files():
    manifest = json.loads((ROOT / 'REVIEW_MANIFEST.json').read_text(encoding='utf-8'))
    seen = set()
    for entry in manifest['files']:
        name = entry['path']
        path = ROOT / name
        if name in seen or '\\' in name or PurePosixPath(name).is_absolute() or not path.resolve().is_relative_to(ROOT) or '..' in PurePosixPath(name).parts:
            raise ValueError(f'Invalid inventory path: {name}')
        if not path.is_file() or path.stat().st_size != entry['bytes'] or digest(path) != entry['sha256']:
            raise ValueError(f'Packaged file is missing or differs: {name}. Use a fresh copy of the release.')
        seen.add(name)
    print(f'Checked {len(seen)} inventoried files.')
    return len(seen)

def save(folder, name, data):
    dest = folder / name
    guard(dest.parent)
    guard(dest, file=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

def check_matched_stands():
    folder = ROOT / 'paper/figures/fig04'
    with (folder / 'matched_agb_100_inputs.csv').open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    stands = {r['stand_id']: r for r in rows}
    if len(rows) != 100 or len(stands) != 100:
        raise ValueError('Fig. 4 must have 100 unique matched stands')
    if Counter(float(r['target_agb_Mg_ha']) for r in rows) != {100:25, 200:25, 300:25, 400:25}:
        raise ValueError('Fig. 4 must have 25 stands at each target AGB')
    polarizations = defaultdict(Counter)
    with (folder / 'elasticities.csv').open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            stand = stands[row['stand_id']]
            polarizations[row['stand_id']][row['polarization']] += 1
            if (float(stand['target_agb_Mg_ha']) != float(row['target_agb']) or
                abs(float(stand['trunk_diameter_cm']) - float(row['ad_base_diameter_cm'])) > 1e-5 or
                abs(float(stand['stem_density_m2']) - float(row['ad_base_density_trees_per_m2'])) > 1e-6):
                raise ValueError(f"Fig. 4 stand inputs do not match the derivatives for {row['stand_id']}")
    if stands.keys() != polarizations.keys() or any(
        counts != {'HH':1, 'HV':1, 'VV':1} for counts in polarizations.values()
    ):
        raise ValueError('Fig. 4 must have one derivative record per stand and polarization')
    print('Matched all 100 Fig. 4 stands to their 300 derivative records.')


def first_command():
    check_files()
    check_matched_stands()
    contract = load_contract()
    verify_receipt(RECEIPT)
    receipt = json.loads(RECEIPT.read_text(encoding='utf-8'))
    check_submission_fit(receipt, contract['fig6_submission_values'])
    files = receipt_outputs(receipt)
    if files['Fig6_receipt_summary.svg'] != (ROOT / 'archive/Fig6_receipt_summary.svg').read_bytes():
        raise ValueError('Redrawn summary differs from its archived copy')
    folder = output(BASE)
    for relative, data in table_files().items():
        save(folder, relative, data)
    appendix = analyze()['tableB1']
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(appendix[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(appendix)
    save(folder, 'tables/Table_B1.csv', stream.getvalue().encode('utf-8'))
    check_appendix_table(folder / 'tables/Table_B1.csv', contract['tables']['TableB1']['display_by_arm'])
    for name, data in files.items():
        save(folder, f'fig6/{name}', data)
    replay_revision(str(Path(BASE) / 'revision'))
    drawing = folder / 'fig1'
    guard(drawing)
    for name in ('Figure_1.svg','ray_geometry_verification.json'):
        guard(drawing / name, file=True)
    meta = json.loads(paths()[2].read_text(encoding='utf-8'))['figure1']
    args = sys.argv[:]
    try:
        sys.argv = [meta['renderer'], '--out', str(drawing)]
        runpy.run_path(str(ROOT / meta['renderer']), run_name='__main__')
    finally:
        sys.argv = args
    if digest(drawing/'Figure_1.svg') != meta['reference_svg_sha256'] or digest(drawing/'ray_geometry_verification.json') != meta['ray_geometry_sha256']:
        raise ValueError('Figure 1 vector drawing or seven-path geometry differs')
    links = [
        ('fig1/Figure_1.svg', 'Figure 1 — author schematic'),
        ('tables/Table_1.csv', 'Table 1 — stand design'),
        ('tables/Table_2.csv', 'Table 2 — reference controls'),
        ('tables/Table_B1.csv', 'Table B1 — nine signed median changes'),
        ('fig6/Fig6_receipt_summary.svg', 'Figure 6 — redrawn receipt summary'),
        ('fig6/Fig6_endpoints.csv', 'Figure 6 — nine changes with within-model percentile intervals'),
        ('fig6/Fig6_rmse.csv', 'Figure 6 — six relative-curve RMSEs')]
    links.extend([
        ('revision/revision_summary.json', 'Revised structural analyses: verification summary'),
        ('revision/directional_counts.csv', 'Directional elasticity counts'),
        ('revision/fixed_agb_elasticities.csv', 'Figure C1: fixed-AGB elasticities'),
        ('revision/fixed_agb_native_fd.csv', 'Fixed-AGB native finite-difference replay'),
        ('revision/screen_path_contrasts.csv', 'Height–diameter screen: pathway contrasts')])
    html = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>P-band backscatter reproduction</title>',
            '<h1>P-band backscatter reproduction</h1><ul>']
    html.extend(f'<li><a href="{url}">{label}</a></li>' for url, label in links)
    html.extend(['</ul><p>The six-panel Fig. 6 is in section 3.5 of the submitted article. ',
                 'The release includes the archived numerical summary. See FIGURE6.md to refit from the included CSVs.</p></html>'])
    save(folder, 'index.html', '\n'.join(html).encode('utf-8'))
    print('Created Fig. 1, Tables 1, 2 and B1, and the Fig. 6 receipt summary. Open outputs/reviewer/index.html.')

def replay_revision(relative, draw=False, portable_fonts=False):
    folder = output(relative)
    names = ['directional_elasticities.csv', 'directional_counts.csv', 'fixed_agb_elasticities.csv',
             'fixed_agb_counts.csv', 'fixed_agb_native_fd.csv', 'screen_membership.csv',
             'screen_path_contrasts.csv', 'screen_endpoint_support.csv', 'screen_matched_ranges.csv',
             'revision_summary.json']
    if draw:
        names.extend(f'Figure_C1.{ext}' for ext in ('png', 'pdf', 'svg'))
    for name in names:
        guard(folder / name, file=True)
    return reproduce_revision(folder, draw, portable_fonts)


def ordinary_figures(portable_fonts=False):
    check_files()
    env = os.environ.copy()
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    env.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
    out = 'outputs/figures_portable' if portable_fonts else 'outputs/figures'
    targets = ['figure1', 'figure2', 'figure3', 'figure4', 'figure5']
    if portable_fonts:
        targets.append('figure6')
    targets.extend(('figure7', 'appendix'))
    for target in targets:
        print(f'Rendering {target}', flush=True)
        command = [sys.executable, '-B', 'tools/reproduce.py', target, '--out', out]
        if portable_fonts and target not in ('figure1', 'figure6'):
            command.append('--portable-fonts')
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    subprocess.run([sys.executable, '-B', 'tools/verify_figures.py', '--out', f'{out}/figures'],
                   cwd=ROOT, env=env, check=True)
    replay_revision(f'{out}/figures', draw=True, portable_fonts=portable_fonts)
    if portable_fonts:
        print(f'Open {out} for Figures 1–7, A1, B1 and C1. Figure 6 uses the archived fits.')
    else:
        print(f'Open {out} for Figures 1–5, 7, A1, B1 and C1. See FIGURE6.md for the cross-model comparison.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('quick','check','figures','revision'), nargs='?', default='quick')
    parser.add_argument('--portable-fonts', action='store_true', help='Draw all figures with Matplotlib fonts')
    args = parser.parse_args()
    if args.portable_fonts and args.action != 'figures':
        parser.error('--portable-fonts belongs to the figures command')
    try:
        if args.action == 'quick':
            first_command()
        elif args.action == 'check':
            check_files()
        elif args.action == 'revision':
            check_files()
            replay_revision('outputs/revision')
        else:
            ordinary_figures(args.portable_fonts)
    except (ImportError, KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f'Reproduction command: {error}\n')

if __name__ == '__main__':
    main()
