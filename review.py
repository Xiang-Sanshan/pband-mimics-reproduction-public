"""Offline RSE 3.2 reviewer entry point. See README.md."""
import argparse
import csv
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

def first_command():
    check_files()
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
    html = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>P-band backscatter reproduction</title>',
            '<h1>P-band backscatter reproduction</h1><ul>']
    html.extend(f'<li><a href="{url}">{label}</a></li>' for url, label in links)
    html.extend(['</ul><p>The six-panel Fig. 6 is in section 3.5 of the submitted article. ',
                 'The release includes the archived numerical summary. See FIGURE6.md to refit from the included CSVs.</p></html>'])
    save(folder, 'index.html', '\n'.join(html).encode('utf-8'))
    print('Created Fig. 1, Tables 1, 2 and B1, and the Fig. 6 receipt summary. Open outputs/reviewer/index.html.')

def ordinary_figures():
    check_files()
    env = os.environ.copy()
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    env['MPLCONFIGDIR'] = str(ROOT / '.cache/matplotlib')
    for target in ('figure1','figure2','figure3','figure4','figure5','figure7','appendix'):
        print(f'Rendering {target}', flush=True)
        subprocess.run([sys.executable, '-B', 'tools/reproduce.py', target, '--out', 'outputs/figures'], cwd=ROOT, env=env, check=True)
    subprocess.run([sys.executable, '-B', 'tools/verify_figures.py', '--out', 'outputs/figures/figures'], cwd=ROOT, env=env, check=True)
    print('Open outputs/figures for Figures 1–5, 7, A1 and B1. See FIGURE6.md for the cross-model comparison.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('quick','check','figures'), nargs='?', default='quick')
    args = parser.parse_args()
    try:
        if args.action == 'quick':
            first_command()
        elif args.action == 'check':
            check_files()
        else:
            ordinary_figures()
    except (ImportError, KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f'Reproduction command: {error}\n')

if __name__ == '__main__':
    main()
