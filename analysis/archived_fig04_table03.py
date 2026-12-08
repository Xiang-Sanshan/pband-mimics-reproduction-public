"""Recalculate author statistics from pinned archived responses, without a solver."""
import csv
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP, localcontext
import hashlib
import json
import math
from pathlib import Path
import random
import statistics as st

ROOT = Path(__file__).resolve().parents[1]
POLS = ('HH', 'HV', 'VV')
FIG4 = ROOT / 'paper/figures/fig04'
TABLE3 = ROOT / 'paper/tables/table03'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def close(actual, expected, where):
    require(math.isfinite(actual) and math.isclose(actual, expected, rel_tol=1e-13, abs_tol=2e-15),
            f'Numeric reference mismatch: {where}')


def figure4(path=None):
    path = Path(path) if path else FIG4 / 'elasticities.csv'
    rows = read(path)
    pairs = Counter((r['stand_id'], r['polarization']) for r in rows)
    ids = {r['stand_id'] for r in rows}
    require(len(rows) == len(pairs) == 300 and len(ids) == 100 and
            set(pairs) == {(s, p) for s in ids for p in POLS}, 'Expected 100 stands x HH/HV/VV exactly once')
    require(Counter((int(float(r['target_agb'])), r['polarization']) for r in rows) ==
            Counter({(a, p): 25 for a in (100, 200, 300, 400) for p in POLS}),
            'Expected 25 stands per target AGB and polarization')
    meta = json.loads((FIG4 / 'provenance.json').read_text(encoding='utf-8'))
    require(sha(path) == meta['files']['elasticities.csv'], 'Figure 4 frozen checksum mismatch')
    error = 0.0
    base = ('ad_base_diameter_cm', 'ad_base_density_trees_per_m2', 'ad_primal_linear',
            'd_sigma_dD', 'd_sigma_dN', 'd2_sigma_dDdN')
    for r in rows:
        d, n, f, fd, fn, fdn = (float(r[k]) for k in base)
        require(all(math.isfinite(v) for v in (d, n, f, fd, fn, fdn, float(r['native_total_db']),
                                              float(r['diameter_plot_cm']))) and min(d, n, f) > 0,
                'Invalid finite/positive AD operating point')
        values = (d*fd/f, n*fn/f, d*n*fdn/f - (d*fd/f)*(n*fn/f))
        with localcontext() as ctx:
            ctx.prec = 55
            D, N, F, Fd, Fn, Fdn = (Decimal(r[k]) for k in base)
            exact = (D*Fd/F, N*Fn/F, D*N*(F*Fdn-Fd*Fn)/(F*F))
        for name, value, decimal_value in zip(('E_D', 'E_N', 'M_DN'), values, exact):
            close(value, float(r[name]), name)
            close(value, float(decimal_value), name + ' Decimal')
            error = max(error, abs(value-float(decimal_value)))
            r[name] = value
    stats = []
    for a in ('ALL', 100, 200, 300, 400):
        for pol in POLS:
            group = [r for r in rows if r['polarization'] == pol and
                     (a == 'ALL' or int(float(r['target_agb'])) == a)]
            for k in ('E_D', 'E_N', 'M_DN'):
                lo, hi = min(group, key=lambda r: r[k]), max(group, key=lambda r: r[k])
                x = [r[k] for r in group]
                stats.append(dict(target_agb=a, polarization=pol, metric=k, n=len(x),
                                  negative=sum(v < 0 for v in x), zero=sum(v == 0 for v in x),
                                  positive=sum(v > 0 for v in x), min=lo[k], min_stand_id=lo['stand_id'],
                                  median=st.median(x), median_abs=st.median(map(abs, x)),
                                  max=hi[k], max_stand_id=hi['stand_id']))
    reference = FIG4 / 'reference_summary.csv'
    require(sha(reference) == meta['files']['reference_summary.csv'], 'Figure 4 reference checksum mismatch')
    for actual, expected in zip(stats, read(reference), strict=True):
        for k, v in actual.items():
            if isinstance(v, float): close(v, float(expected[k]), k)
            else: require(str(v) == expected[k], 'Figure 4 summary key/count mismatch')
    summary = dict(rows=300, stands=100, panels=12, polarizations=list(POLS),
                   hv_negative_density=sum(r['polarization'] == 'HV' and r['E_N'] < 0 for r in rows),
                   hv_negative_mixed_log=sum(r['polarization'] == 'HV' and r['M_DN'] < 0 for r in rows),
                   maximum_formula_error=error, solver_execution='NOT_RUN', statistics=stats)
    return rows, summary


def quantile(values, q):
    values = sorted(values)
    t = (len(values)-1)*q
    i, j = math.floor(t), math.ceil(t)
    return values[i] + (values[j]-values[i])*(t-i)


def display(values):
    v = [Decimal(str(round(x, 12))).quantize(Decimal('.01'), rounding=ROUND_HALF_UP) for x in values]
    return f'{v[0]:+.2f} [{v[1]:.2f}, {v[2]:.2f}]'


def table3(path=None):
    meta = json.loads((TABLE3 / 'provenance.json').read_text(encoding='utf-8'))
    path = Path(path) if path else ROOT / meta['input']
    rows = read(path)
    pairs = Counter((r['stand'], r['polarization']) for r in rows)
    ids = {r['stand'] for r in rows}
    require(len(rows) == len(pairs) == 1500 and len(ids) == 500 and
            set(pairs) == {(s, p) for s in ids for p in POLS}, 'Expected 500 stands x HH/HV/VV exactly once')
    require(sha(path) == meta['input_sha256'], 'Table 3 paired input checksum mismatch')
    for r in rows:
        d, w = float(r['P_dry_linear']), float(r['P_wet_linear'])
        require(min(d, w) > 0 and all(map(math.isfinite, (d, w))), 'Nonpositive wet/dry linear power')
        close(w-d, float(r['wet_minus_dry_linear']), 'paired endpoint difference')
        r.update(agb=float(r['dry_AGB_Mg_ha']), drydb=10*math.log10(d),
                 wetdb=10*math.log10(w), ddb=10*math.log10(w/d))
    rng = random.Random(meta['seed'])
    def boot(u, v=None):
        def med(x): return st.median(rng.choices(x, k=len(x)))
        draws = [med(u)-(med(v) if v is not None else 0) for _ in range(meta['bootstrap_draws'])]
        return [quantile(draws, q) for q in (.025, .975)]
    windows = tuple(map(tuple, meta['windows']))
    water, cells = {}, []
    for pol in POLS:
        u = [r for r in rows if r['polarization'] == pol]
        groups = [[r for r in u if lo <= r['agb'] <= hi] for lo, hi in windows]
        require(all(len(g) > 5 for g in groups), 'Insufficient stands in an inclusive AGB window')
        def vals(g, k): return [r[k] for r in g]
        ws = {str(s): dict(n=len(g), agb_median=st.median(vals(g, 'agb')),
                          ddb_median=st.median(vals(g, 'ddb')), ddb_ci=boot(vals(g, 'ddb')),
                          ddb_iqr=[quantile(vals(g, 'ddb'), q) for q in (.25, .75)],
                          drydb_median=st.median(vals(g, 'drydb')), wetdb_median=st.median(vals(g, 'wetdb')))
              for s, g in zip(windows, groups)}
        bg = {}
        for i, j in ((0, 1), (2, 3)):
            d0, d1 = vals(groups[i], 'drydb'), vals(groups[j], 'drydb')
            w0, w1 = vals(groups[i], 'wetdb'), vals(groups[j], 'wetdb')
            item = dict(drydb_median_difference=st.median(d1)-st.median(d0), drydb_diff_ci=boot(d1, d0),
                        wetdb_median_difference=st.median(w1)-st.median(w0), wetdb_diff_ci=boot(w1, w0))
            bg[str((windows[i], windows[j]))] = item
            moist = [ws[str(windows[i])]['ddb_median'], *ws[str(windows[i])]['ddb_ci']]
            dry = [item['drydb_median_difference'], *item['drydb_diff_ci']]
            cells.append(dict(window_index=i, polarization=pol, low_window=list(windows[i]),
                              high_window=list(windows[j]), counts=[len(groups[i]), len(groups[j])],
                              moisture_db=moist, dry_db=dry, moisture_display=display(moist), dry_display=display(dry)))
        water[pol] = dict(windows=ws, between_windows=bg, all_n=len(u),
                          all_ddb_median=st.median(vals(u, 'ddb')), all_ddb_range=[min(vals(u, 'ddb')), max(vals(u, 'ddb'))])
    reference = TABLE3 / 'reference_water.json'
    require(sha(reference) == meta['reference_sha256'], 'Table 3 reference checksum mismatch')
    expected = json.loads(reference.read_text(encoding='utf-8'))
    def compare(a, b, label='water'):
        if isinstance(a, dict):
            require(a.keys() == b.keys(), 'Reference keys differ: '+label)
            for k in a: compare(a[k], b[k], label+'/'+k)
        elif isinstance(a, list):
            require(len(a) == len(b), 'Reference lengths differ: '+label)
            for x, y in zip(a, b): compare(x, y, label)
        else: close(a, b, label)
    compare(water, expected)
    cells.sort(key=lambda r: (r['window_index'], r['polarization']))
    return dict(records=1500, seed=meta['seed'], bootstrap_draws=meta['bootstrap_draws'],
                cells=cells, water=water, solver_execution='NOT_RUN')
