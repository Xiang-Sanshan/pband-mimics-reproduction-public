"""Keys and provenance contract for the six final 2.1 Figure 7 snapshots."""
import csv
import hashlib
import json
import math
from collections import Counter
from itertools import product
from pathlib import Path

DEFAULT_INPUT = Path(__file__).resolve().parent
ROOT = DEFAULT_INPUT.parents[2]
OUTPUT_ROOT = ROOT / 'outputs'
EVIDENCE_PATH = ROOT / 'docs' / 'phase2' / 'fig07_verification.json'
OUTPUT_NAMES = ('Figure_7.png', 'Figure_7.pdf', 'Figure_7.svg')
STANDS = ('stand_025', 'stand_147', 'stand_251', 'stand_464')
POLS = ('HH', 'HV', 'VV')
STRUCT = {
    'TRUNK_DIAM': 'Trunk\ndiam.', 'TRUNK_DENSITY': 'Stem\ndensity',
    'TRUNK_HGHT': 'Trunk\nheight', 'CROWN_HGHT': 'Crown\nthick.',
    'LAI': 'LAI', 'LEAF_DIAM': 'Leaf\ndiam.', 'LEAF_TAU': 'Leaf\nthick.',
}
AGBS = (100, 200, 300, 400)
STEPS = (7.8125e-5, 1.5625e-4, 3.125e-4, 6.25e-4)
SLOTS = {'DC': '4', 'TG': '5', 'GT': '6'}
MOISTURE_UNITS = {'soil': 'm3/m3', 'branch': 'kg/kg wet basis'}
NATIVE = 'native_archived_fd'
SHARED_MP = 'shared_local_operator_mp'
JAX_GRID = 'saved_full_nonlinear_jax_step_grid'

# The labels are pinned separately from the input folder so a substituted
# sidecar cannot silently redefine the evidence tier or accepted source labels.
SPECS = (
    ('structure_pairs_84.csv', NATIVE, ('stand', 'parameter', 'pol'),
     (STANDS, STRUCT, POLS), 'normalized_abs_error'),
    ('water_pairs_36.csv', SHARED_MP, ('stand', 'parameter', 'pol'),
     (STANDS, ('soil', 'trunk', 'branch'), POLS), 'normalized_abs_error'),
    ('mixed_pairs_12.csv', SHARED_MP, ('target_agb', 'pol'),
     (AGBS, POLS), 'normalized_abs_error'),
    ('mixed_step_grid_48.csv', JAX_GRID, ('target_agb', 'pol', 'eta_step'),
     (AGBS, POLS, STEPS), 'abs_error'),
    ('crown_pathway_pairs_36.csv', NATIVE, ('stand', 'parameter', 'pathway', 'pol'),
     (STANDS, ('Hcrown',), SLOTS, POLS), 'normalized_abs_err_native'),
    ('moisture_pathway_pairs_72.csv', SHARED_MP, ('stand', 'parameter', 'pathway', 'pol'),
     (STANDS, MOISTURE_UNITS, SLOTS, POLS), 'error_over_tolerance'),
)


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def output_path(path):
    target = path.resolve()
    if not target.is_relative_to(OUTPUT_ROOT):
        raise ValueError(f"Output path must stay within the reproduction worktree's outputs/ directory: {path}")
    return target


def evidence_path(path):
    target = path.resolve()
    requested = path.absolute()
    document = requested == EVIDENCE_PATH and target == EVIDENCE_PATH
    if not document and (target.suffix.lower() != '.json'
                         or not requested.is_relative_to(OUTPUT_ROOT)
                         or not target.is_relative_to(OUTPUT_ROOT)):
        raise ValueError('Evidence path must be a JSON file under outputs/ or docs/phase2/fig07_verification.json')
    return target


def load_tables(folder=DEFAULT_INPUT):
    pinned = json.loads((DEFAULT_INPUT / 'provenance.json').read_text(encoding='utf-8'))
    meta = json.loads((folder / 'provenance.json').read_text(encoding='utf-8'))
    if set(meta.get('tables', {})) != {spec[0] for spec in SPECS}:
        raise ValueError('provenance.json must describe exactly the six Figure 7 tables')
    tables = []
    for index, (name, tier, key, domain, metric) in enumerate(SPECS):
        area = f"panel {chr(97 + index)} ({name})"
        expected = pinned['tables'][name]
        entry = meta['tables'][name]
        if entry.get('tier') != tier:
            raise ValueError(f"{area}: expected evidence tier {tier}, got {entry.get('tier')!r}")
        if entry != expected:
            raise ValueError(f"{area}: provenance differs from the pinned source")
        path = folder / name
        if not path.is_file():
            raise ValueError(f"{area}: missing frozen table")
        with path.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != expected['columns']:
                raise ValueError(f"{area}: columns differ from frozen schema")
            rows = list(reader)
        for number, row in enumerate(rows, start=2):
            where = f"{area}, CSV row {number}"
            if None in row or any(value is None or (value == '' and field != 'source_row')
                                  for field, value in row.items()):
                raise ValueError(f"{where}: incomplete row")
            for label, allowed in expected['source_labels'].items():
                if row[label] not in allowed:
                    raise ValueError(f"{where}: invalid evidence source label {label}={row[label]!r}")
            try:
                for field, convert in (('target_agb', int), ('eta_step', float)):
                    if field in row:
                        row[field] = convert(row[field])
                value = float(row[metric])
            except ValueError as exc:
                raise ValueError(f"{where}: invalid numeric field: {exc}") from exc
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{where}: {metric} must be finite and nonnegative")
            if 'target_agb' in row and row['state'] != f"G0_L0_A{row['target_agb']}_10":
                raise ValueError(f"{where}: inconsistent midpoint state and target AGB")
            if 'pathway' in row and SLOTS.get(row['pathway']) != row['original_path_idx']:
                raise ValueError(f"{where}: invalid original pathway slot")
            if index == 5:
                zero = row['parameter'] == 'soil' and row['pathway'] == 'DC'
                if MOISTURE_UNITS.get(row['parameter']) != row['unit']:
                    raise ValueError(f"{where}: inconsistent moisture unit")
                if (row['zero_dependency'] != str(zero) or zero != (value == 0)
                        or (zero and any(float(row[k]) != 0 for k in ('prod_AD_q', 'mp140_q', 'abs_error')))):
                    raise ValueError(f"{where}: inconsistent exact soil-to-DC zero")
                row['zero_dependency'] = zero
        totals = Counter(tuple(row[field] for field in key) for row in rows)
        required = set(product(*domain))
        missing = required - totals.keys()
        unexpected = totals.keys() - required
        duplicates = {item for item, count in totals.items() if count != 1}
        if missing or unexpected or duplicates:
            raise ValueError(f"{area}: incomplete key set. Missing: {sorted(missing)!r}; "
                             f"unexpected: {sorted(unexpected)!r}; duplicate: {sorted(duplicates)!r}")
        if sha256(path) != expected['sha256']:
            raise ValueError(f"{area}: frozen table SHA-256 mismatch")
        tables.append(rows)
    return tables

