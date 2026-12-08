"""Compare a fresh Figure 6 fit with the numerical statements in RSE section 3.5."""
from decimal import Decimal


def check_submission_fit(report, claims):
    if report["mode"] != "refit" or not report["bootstrap_refit_run"] or report["physical_solver_run"]:
        raise ValueError("Figure 6 requires a statistical refit receipt")

    def printed(actual, expected):
        unit = Decimal(1).scaleb(Decimal(expected).as_tuple().exponent)
        if Decimal(str(actual)).quantize(unit) != Decimal(expected):
            raise ValueError(f"Figure 6 fit {actual} differs from submission value {expected}")

    for pol, pair in claims["rmse_db"].items():
        for actual, expected in zip(report["render"]["rmse_db"][pol], pair, strict=True):
            printed(actual, expected)
    for config, groups in claims["contrasts_db"].items():
        for group, statistics in groups.items():
            values = report["contrasts_430_minus300_db"][config][group]
            for field, expected in statistics.items():
                printed(values[field], expected)
    for config, groups in report["contrasts_430_minus300_db"].items():
        for model in ("MIMICS-I", "PolSARproSim+"):
            if groups[f"{model} HV"]["ci025_db"] <= 0:
                raise ValueError("Figure 6 HV interval must be above zero")
        vv = groups["PolSARproSim+ VV"]
        if config == "partial" and not vv["ci025_db"] < 0 < vv["ci975_db"]:
            raise ValueError("The partial-match VV interval must include zero")
        if config == "structure_mass" and vv["ci025_db"] <= 0:
            raise ValueError("The structure- and mass-matched VV interval must be above zero")
    partial = report["identity"]["partial"]["actual_over_reference"]
    matched = report["identity"]["structure_mass"]["actual_over_reference"]
    printed(partial["median"] * 100, claims["partial_median_agb_percent"])
    max_relative_error = max(abs(matched[k] - 1) for k in ("minimum", "maximum"))
    printed(max_relative_error * 100, claims["matched_max_agb_error_percent"])
