"""Replay selected manuscript figures using only the frozen local plot tables."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))

import numpy as np


from release_contract import paths


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest():
    return json.loads(paths()[1].read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def checked_artifacts(entry):
    for artifact in [entry["renderer"], *entry["tables"]]:
        path = ROOT / artifact["file"]
        if sha(path) != artifact["sha256"]:
            raise ValueError(f"Frozen artifact hash mismatch: {path}")


def keyed(rows_, fields):
    index = {tuple(row[f] for f in fields): row for row in rows_}
    if len(index) != len(rows_):
        raise ValueError(f"Duplicate keys: {fields}")
    return index


def fit_arrays(data, channels):
    fields = ("robust_lowess", "lower95", "upper95")
    grid_text = sorted({r["agb_grid"] for r in data.values()}, key=float)
    if len(grid_text) != 182 or len(data) != len(grid_text) * len(channels):
        raise ValueError("Unexpected frozen fit coverage")
    grid = np.array(list(map(float, grid_text)))
    arrays = [
        np.array([[float(data[(*key, x)][field] or "nan") for key in channels] for x in grid_text])
        for field in fields
    ]
    fit, lower, upper = arrays
    finite = np.isfinite(lower)
    assert np.isfinite(fit).all() and np.array_equal(finite, np.isfinite(upper))
    assert np.all(lower[finite] <= upper[finite])
    return grid, fit, lower, upper


def load_fig05(directory, module, qa):
    from itertools import product

    pairs = keyed(rows(directory / "paired_endpoints.csv"), ("stand", "polarization"))
    stand_ids = [s for s, p in pairs if p == "HH"]
    pols = module.POLS
    assert len(stand_ids) == 500 and len(pairs) == 1500
    x = np.array([float(pairs[s, "HH"]["dry_AGB_Mg_ha"]) for s in stand_ids])
    assert np.all(np.diff(x) > 0)
    wetting = np.empty((500, 3))
    for i, stand in enumerate(stand_ids):
        for j, pol in enumerate(pols):
            row = pairs[stand, pol]
            dry, wet = (float(row[k]) for k in ("P_dry_linear", "P_wet_linear"))
            value = float(row["wet_minus_dry_linear"])
            assert np.isfinite(dry) and np.isfinite(wet) and min(dry, wet) > 0
            assert x[i] == float(row["dry_AGB_Mg_ha"]) and value == wet - dry
            wetting[i, j] = value

    wet_fits = keyed(rows(directory / "strict_joint3_lowess_bootstrap_95.csv"), ("polarization", "agb_grid"))
    grid, wet_fit, wet_lo, wet_hi = fit_arrays(wet_fits, [(p,) for p in pols])
    for key, a in zip(("points", "grid", "fit", "lo", "hi"), (wetting, grid, wet_fit, wet_lo, wet_hi), strict=True):
        assert hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest() == qa["wetting_array_hashes"][key], key

    elasticity_rows = keyed(rows(directory / "elasticity_lowess_95.csv"), ("polarization", "factor", "agb_grid"))
    egrid, elasticity, lo, hi = fit_arrays(elasticity_rows, list(product(pols, module.FACTORS)))
    np.testing.assert_array_equal(egrid, grid)
    support = np.isfinite(lo)
    valid_rows = sum(support[:, 0])
    assert valid_rows == qa["elasticity_band_grid_points"] and np.all(support == support[:, :1])
    for i, z in enumerate(sorted({k[-1] for k in elasticity_rows}, key=float)):
        draws = [int(elasticity_rows[p, f, z]["valid_bootstrap_replicates"]) for p, f in product(pols, module.FACTORS)]
        assert bool(support[i, 0]) == (min(draws) >= 950)

    selected = keyed(rows(directory / "pathway_first_order_percent.csv"), ("stand", "polarization", "factor", "pathway"))
    assert len(selected) == 13500
    left = np.array([float(selected[s, "HH", "soil", "DC"]["agb_left"]) for s in stand_ids])
    right = np.array([float(selected[s, "HH", "soil", "DC"]["agb_right"]) for s in stand_ids])
    np.testing.assert_array_equal(left[1:], right[:-1])
    assert np.all((left < x) & (x < right))
    edges = np.r_[left, right[-1]]
    np.testing.assert_array_equal(edges, np.r_[x[0] - (x[1] - x[0]) / 2, x[:-1] + np.diff(x) / 2, x[-1] + (x[-1] - x[-2]) / 2])

    heat = np.empty((500, 27))
    for i, stand in enumerate(stand_ids):
        for j, (pol, (factor, path)) in enumerate(product(pols, module.ROWS)):
            row = selected[stand, pol, factor, path]
            assert row["plotted"] == "True"
            assert tuple(float(row[k]) for k in ("dry_agb", "agb_left", "agb_right")) == (x[i], left[i], right[i])
            denominator = float(row["nominal_total_linear"])
            assert denominator > 0 and denominator == float(selected[stand, pol, "soil", "DC"]["nominal_total_linear"])
            expected_span = .25 if factor == "soil" else .40
            assert float(row["span"]) == expected_span
            value = float(row["first_order_change_percent"])
            assert np.isfinite(value) and value == 100 * expected_span * float(row["raw_pathway_d_sigma_dq"]) / denominator
            heat[i, j] = value
    amax = float(np.max(np.abs(heat)))
    assert [-amax, amax] == qa["color_limits_percent"]
    return x, edges, grid, elasticity, lo, hi, heat, wetting, wet_fit, wet_lo, wet_hi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", choices=("2", "3", "5", "all"))
    parser.add_argument("--out", type=Path, default=Path("paper/rendered"))
    parser.add_argument("--portable-fonts", action="store_true")
    args = parser.parse_args()
    if args.out.is_absolute() or not args.out.resolve().is_relative_to(ROOT):
        parser.error("--out must be a relative path inside the reproduction directory")
    manifest = read_manifest()
    names = tuple(manifest["figures"]) if args.figure == "all" else (f"fig0{args.figure}",)
    from matplotlib import font_manager, rc_context

    if not args.portable_fonts:
        font_manager.findfont("Times New Roman", fallback_to_default=False)
    for name in names:
        entry = manifest["figures"][name]
        checked_artifacts(entry)
        module_path = ROOT / entry["renderer"]["file"]
        spec = importlib.util.spec_from_file_location(name, module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        output = args.out / name
        output.mkdir(parents=True, exist_ok=True)
        with rc_context():
            if name == "fig02":
                module.main(output, portable_fonts=args.portable_fonts)
            elif name == "fig03":
                import sys
                sys.argv = [str(module_path), "--source", str(module_path.parent.relative_to(ROOT)), "--out", str(output)]
                if args.portable_fonts:
                    sys.argv.append("--portable-fonts")
                module.main()
            else:
                arrays = load_fig05(module_path.parent, module, entry["qa_source"])
                evidence = module.render(output, *arrays, portable_fonts=args.portable_fonts)
                (output / "layout_verification.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"{name}: {output}")


if __name__ == "__main__":
    main()
