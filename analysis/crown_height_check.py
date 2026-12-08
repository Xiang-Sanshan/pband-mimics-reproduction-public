"""Compare the crown solver with released Fig. 7 records and off-baseline forward differences."""
import csv
from pathlib import Path

import numpy as np

from .crown_height import PATHS, POLS, STANDS, forward, forward_jvp, load_case

FIG7 = Path(__file__).resolve().parents[1] / "paper/figures/fig07/crown_pathway_pairs_36.csv"


def validate():
    with FIG7.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = [(r["stand"], r["pathway"], r["pol"]) for r in rows]
    expected = {(s, p, pol) for s in STANDS for p in ("DC", "TG", "GT") for pol in ("HH", "HV", "VV")}
    if set(keys) != expected or len(keys) != len(expected):
        raise ValueError("Missing or duplicate Fig. 7 crown records")

    peak = dict(sigma0=0., archived_ad_eta=0., mp140_eta=0., native_fd_eta=0.,
                native_fd_over_path_scale=0., off_baseline_fd_per_m=0., order16_vs32_sigma0=0.)
    for sid in STANDS:
        case = load_case(sid)
        h0 = case.reference_height_m
        power, _, tangent = forward_jvp(case)
        for r in (row for row in rows if row["stand"] == sid):
            i, j = PATHS.index(r["pathway"]), POLS.index(r["pol"])
            height = float(r["crown_m"])
            if height != h0 or r["parameter"] != "Hcrown":
                raise ValueError(f"Unexpected control or reference height for {sid}")
            numeric_fields = ("baseline","prod_AD_eta","mp140_eta","jvp_limit","per_path_scale",
                              "native_FD_eta","native_x_plus_m","native_x_minus_m","native_realized_relative_span")
            n = {k:float(r[k]) for k in numeric_fields}
            if not np.all(np.isfinite(list(n.values()))) or min(n["jvp_limit"], n["per_path_scale"]) <= 0:
                raise ValueError(f"Incomplete numeric reference for {sid}")
            if not np.isclose((n["native_x_plus_m"]-n["native_x_minus_m"])/h0,
                              n["native_realized_relative_span"], rtol=1e-10, atol=1e-15):
                raise ValueError("Native FD endpoints and recorded relative span disagree")
            err_power = abs(power[i,j]-n["baseline"])
            err_ad = abs(tangent[i,j]-n["prod_AD_eta"])
            err_mp = abs(tangent[i,j]-n["mp140_eta"])
            if err_power > 32 * np.finfo(float).eps * max(abs(n["baseline"]), n["per_path_scale"]):
                raise ValueError(f"Baseline power differs for {sid}/{r['pathway']}/{r['pol']}")
            if max(err_ad, err_mp) > n["jvp_limit"]:
                raise ValueError(f"Crown-height JVP outside archived tolerance for {sid}/{r['pathway']}/{r['pol']}")
            err_native = abs(tangent[i,j]-n["native_FD_eta"])
            for key, value in (("sigma0",err_power),("archived_ad_eta",err_ad),("mp140_eta",err_mp),
                               ("native_fd_eta",err_native),("native_fd_over_path_scale",err_native/n["per_path_scale"])):
                peak[key] = max(peak[key],float(value))

        for factor in (.8, 1.2):
            height = factor * h0
            value, per_m, per_eta = forward_jvp(case, height)
            delta = h0 * 1e-4
            centered = (forward(case,height+delta)-forward(case,height-delta))/(2*delta)
            error = np.abs(centered-per_m)
            if np.any(error > 1e-12 + 1e-7*np.maximum(np.abs(centered),np.abs(per_m))):
                raise ValueError(f"Off-baseline centered difference failed for {sid} at {height:g} m")
            high_value, high_slope, _ = forward_jvp(case, height, order=32)
            np.testing.assert_allclose(value,high_value,rtol=2e-12,atol=2e-15)
            np.testing.assert_allclose(per_m,high_slope,rtol=2e-12,atol=2e-15)
            np.testing.assert_allclose(per_eta,h0*per_m,rtol=2e-15,atol=0.)
            for array in (value,per_m):
                np.testing.assert_allclose(array[-1],array[:-1].sum(axis=0),rtol=2e-13,atol=1e-16)
            peak["off_baseline_fd_per_m"] = max(peak["off_baseline_fd_per_m"],float(error.max()))
            peak["order16_vs32_sigma0"] = max(peak["order16_vs32_sigma0"],float(np.abs(value-high_value).max()))
    return dict(baseline_rows=len(rows), stands=list(STANDS), baseline_reference="Fig. 7 panel e, DC/TG/GT, HH/HV/VV",
                off_baseline_heights_over_reference=[.8,1.2], off_baseline_outputs=2*len(STANDS)*len(PATHS)*len(POLS),
                finite_difference="Centered forward powers at H +/- 1e-4 H0; tolerance 1e-12 + 1e-7 max(abs(FD),abs(AD)) per metre.",
                native_comparison="Archived realized finite-step differences; diagnostic comparison only.",
                maximum_absolute_differences=peak)
