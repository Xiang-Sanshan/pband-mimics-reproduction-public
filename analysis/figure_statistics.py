"""Recalculate statistics from archived numeric observations. No physical model imports."""
import argparse
import csv
import hashlib
import gzip
import itertools
import json
import math
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "paper" / "figures"
POLS = ("HH", "HV", "VV")
STANDS = tuple(f"stand_{i:03}" for i in range(1, 501))
PATHS = ("DC", "DG", "CG", "GC", "GCG", "TG", "GT")
FIELDS = ("direct_crown", "direct_ground", "ground_crown", "crown_ground",
          "ground_crown_ground", "trunk_ground", "ground_trunk")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def packaged(name):
    directory = ROOT / 'data/analysis'
    meta = json.loads((directory/'provenance.json').read_text(encoding='utf-8'))
    path = directory/name
    pin(path, meta['files'][name]['sha256'])
    return path


def pin(path, digest):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
            f"Unexpected source digest for {path.name}")


def index(rows, fields, expected):
    by_key = {tuple(row[k] for k in fields): row for row in rows}
    require(len(by_key) == len(rows) and set(by_key) == set(expected),
            f"Incomplete, unexpected or duplicate keys for {fields}")
    return by_key


def close(value, reference, tol):
    require(math.isfinite(value) and abs(value - float(reference)) <= tol,
            f"Value {value} differs from {reference} (absolute tolerance {tol})")


def tricube(x, target, fraction):
    distance = np.abs(x - target)
    rank = int(fraction * len(x)) - 1
    bandwidth = np.partition(distance, rank)[rank]
    return np.maximum(0, 1 - (distance / bandwidth) ** 3) ** 3


def lowess(x, y):
    weights = np.array([tricube(x, target, 0.25) for target in x])
    robust = np.ones(len(x))
    for iteration in range(3):
        w = weights * robust
        w /= w.sum(axis=1)[:, None]
        xbar, ybar = w @ x, w @ y
        dx = x[None, :] - xbar[:, None]
        fit = ybar + ((w * dx) @ y) * (x - xbar) / np.sum(w * dx**2, axis=1)
        if iteration < 2:
            residual = np.abs(y - fit)
            mad = np.median(residual)
            require(mad > 0, "Degenerate LOWESS residuals")
            robust = (1 - np.minimum(residual / (6 * mad), 1)**2)**2
    return fit


def fig2(directory, responses=None):
    points = read(directory / "figure02_total_native_points_lowess.csv")
    index(points, ("stand_id",), itertools.product(STANDS))
    points.sort(key=lambda r: float(r["AGB_Mg_ha"]))
    x = np.array([float(row["AGB_Mg_ha"]) for row in points])
    require(np.all(np.diff(x) > 0), "Expected distinct increasing AGB")
    errors = {}
    for pol in POLS:
        fit = lowess(x, np.array([float(row[f"{pol}_native_total_db"]) for row in points]))
        saved = np.array([float(row[f"{pol}_lowess_db"]) for row in points])
        errors[pol] = float(np.max(np.abs(fit - saved)))
        close(errors[pol], 0, 1e-9)
    summary = {"lowess_max_abs_db": errors}
    if responses is None:
        responses = packaged('fig02_pband_responses.csv')
    else:
        pin(responses, "ba4c63bba7088567ab6c08af4adc0da764fe23f4e57af925a684825da3f563c8")
    raw = index([r for r in read(responses) if r["band"] == "P"], ("stand_id",), itertools.product(STANDS))
    ordered = [raw[(r["stand_id"],)] for r in points]
    require(all(float(r["theta_deg"]) == 35 and float(r["agb_Mg_ha"]) == agb
                for r, agb in zip(ordered, x)), "P-band angle or AGB mismatch")
    bins = index(read(directory / "data/lhs_15bin_medians.csv"), ("polarization", "pathway", "bin"),
                 itertools.product(POLS, PATHS, map(str, range(15))))
    channels = PATHS + ("Total", "Printed_native_Total_check")
    contrasts = index(read(directory / "fitted_pathway_changes_300_to_430.csv"), ("polarization", "pathway"),
                      itertools.product(POLS, channels))
    group = np.clip(np.searchsorted(np.quantile(x, np.linspace(0, 1, 16)), x, side="left") - 1, 0, 14)
    for pol in POLS:
        prefix = pol.lower()
        db = np.array([float(r[f"{prefix}_total_db"]) for r in ordered])
        require(all(v == float(r[f"{pol}_native_total_db"]) for v, r in zip(db, points)), "Native total mismatch")
        power = 10 ** (np.array([[float(r[f"{prefix}_{f}_db"]) for f in FIELDS] for r in ordered]) / 10)
        total = power.sum(axis=1)
        fractions = 100 * power / total[:, None]
        for j, path in enumerate(PATHS):
            for b in range(15):
                subset = group == b
                row = bins[pol, path, str(b)]
                close(sum(subset), row["n"], 0)
                close(np.median(x[subset]), row["AGB_Mg_ha"], 1e-10)
                close(np.median(fractions[subset, j]), row["fraction_pct"], 1e-10)
        y = np.column_stack((power, total, 10 ** (db/10)))
        for fraction, field in ((0.20, "delta_span_020"), (0.25, "delta_linear"), (0.30, "delta_span_030")):
            fitted = []
            for target in (300., 430.):
                design = np.vstack((np.ones(len(x)), x-target))
                weighted = design * tricube(x, target, fraction)
                weights = np.linalg.solve(weighted @ design.T, [1, 0]) @ weighted
                fitted.append(weights @ y)
            for j, channel in enumerate(channels):
                row = contrasts[pol, channel]
                close(fitted[1][j] - fitted[0][j], row[field], 1e-13)
                if fraction == 0.25:
                    close(fitted[0][j], row["fitted_linear_low"], 1e-13)
                    close(fitted[1][j], row["fitted_linear_high"], 1e-13)
    summary["pathway_analysis"] = {"median_cells": len(bins), "contrasts_at_three_spans": len(contrasts)}
    return summary


def fig3(directory, records):
    if records is None:
        records = packaged('fig03_stand_elasticities.csv.gz')
    else:
        pin(records, "fc1fc880eb898eb97bc10229903201a1233976bd69827bc44d48bb65bd0351a5")
    reference = read(directory / "AD_bin_plot_data.csv")
    params = {r["parameter"] for r in reference}
    require(len(params) == 9, "Expected nine structural controls")
    paths = ("DC", "TG", "GT", "TOTAL")
    by_key = index(read(records), ("stand_id", "parameter", "path", "polarization"),
                   itertools.product(STANDS, params, paths, POLS))
    cells = index(reference, ("parameter", "path", "polarization", "bin_id"),
                  itertools.product(params, paths, POLS, map(str, range(1, 101))))
    membership = {}
    max_error = 0.
    for (parameter, path, pol, bin_id), row in cells.items():
        ids = tuple(row["original_stand_ids"].split(";"))
        require(len(set(ids)) == len(ids) == 5 and membership.setdefault(bin_id, ids) == ids,
                f"Inconsistent membership in bin {bin_id}")
        calc = math.fsum(float(by_key[s, parameter, path, pol]["elasticity"]) for s in ids) / 5
        close(calc, row["mean_elasticity"], 1e-12)
        max_error = max(max_error, abs(calc - float(row["mean_elasticity"])))
    require(sorted(itertools.chain.from_iterable(membership.values())) == list(STANDS), "Stand coverage mismatch")
    return {"stand_elasticities": len(by_key), "five_stand_means": len(cells), "max_abs_error": max_error}


def fig5(directory):
    paired = index(read(directory / "paired_endpoints.csv"), ("stand", "polarization"), itertools.product(STANDS, POLS))
    medians = {}
    for pol in POLS:
        changes = []
        for stand in STANDS:
            row = paired[stand, pol]
            change = float(row["P_wet_linear"]) - float(row["P_dry_linear"])
            close(change, row["wet_minus_dry_linear"], 1e-14)
            changes.append(change)
        medians[pol] = float(np.median(changes))
    factors = {"soil": (0.20, 0.25), "trunk": (0.551, 0.40), "branch": (0.551, 0.40)}
    rows = index(read(directory / "pathway_first_order_percent.csv"), ("stand", "polarization", "factor", "pathway"),
                 itertools.product(STANDS, POLS, factors, ("DC", "TG", "GT")))
    percentages = []
    for (_, _, factor, _), row in rows.items():
        q, span = factors[factor]
        require(float(row["nominal_q"]) == q and float(row["span"]) == span, "Moisture control changed")
        base = float(row["nominal_total_linear"])
        require(base > 0, "Expected positive nominal total")
        percent = 100 * span * float(row["raw_pathway_d_sigma_dq"]) / base
        close(percent, row["first_order_change_percent"], 1e-10)
        percentages.append(percent)
    return {"paired_linear_contrasts": len(paired), "median_linear_contrast": medians,
            "pathway_cells": len(rows), "pathway_percent_range": [min(percentages), max(percentages)]}


def fig7(directory):
    # Preserve each panel's comparison class. Decimal retains the source's saved error ratios.
    specs = [
        ("structure_pairs_84.csv", 84, "normalized_abs_error", "scale"),
        ("water_pairs_36.csv", 36, "normalized_abs_error", "tolerance"),
        ("mixed_pairs_12.csv", 12, "normalized_abs_error", None),
        ("mixed_step_grid_48.csv", 48, "error_over_tolerance", None),
        ("crown_pathway_pairs_36.csv", 36, "normalized_abs_err_native", "per_path_scale"),
        ("moisture_pathway_pairs_72.csv", 72, "error_over_tolerance", "jvp_tolerance"),
    ]
    sys.path.insert(0, str(FIGURES / "fig07"))
    from contract import load_tables
    verified = load_tables(directory)
    summary = {}
    for (filename, count, metric, divisor), rows in zip(specs, verified, strict=True):
        require(len(rows) == count, f"Missing or extra records in {filename}")
        values = []
        for r in rows:
            ratio = Decimal(r[metric])
            require(ratio.is_finite() and ratio >= 0, f"Invalid ratio in {filename}")
            if divisor:
                if divisor == "scale":
                    error = abs(Decimal(r["ad"]) - Decimal(r["native_fd"]))
                else:
                    error = Decimal(r["abs_err_native" if divisor == "per_path_scale" else "abs_error"])
                scale = Decimal(r[divisor])
                require(scale > 0, f"Invalid scale in {filename}")
                close(float(error/scale), ratio, 1e-12)
            values.append(float(ratio))
        summary[filename] = {"records": len(rows), "max_" + metric: max(values)}
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", choices=("2", "3", "5", "7"))
    parser.add_argument("--figures", type=Path, default=FIGURES, help="directory containing fig02/fig03/fig05/fig07")
    parser.add_argument("--responses", type=Path, help="original Fig. 2 full_responses.csv")
    parser.add_argument("--stand-ad", type=Path, help="original Fig. 3 AD_stand_results.csv")
    args = parser.parse_args()
    if args.responses and args.figure != "2" or args.stand_ad and args.figure != "3":
        parser.error("The selected external input belongs to a different figure")
    directory = args.figures / f"fig{int(args.figure):02}"
    try:
        if args.figure == "2":
            result = fig2(directory, args.responses)
        elif args.figure == "3":
            result = fig3(directory, args.stand_ad)
        elif args.figure == "5":
            result = fig5(directory)
        else:
            result = fig7(directory)
    except (ValueError, OSError, KeyError, ArithmeticError) as exc:
        parser.exit(1, f"Analysis failed: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

