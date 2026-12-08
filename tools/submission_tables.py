"""Build the two numbered main-text tables from the released design and controls."""
import csv
import hashlib
import io
import json
from pathlib import Path

from release_contract import load_contract

DATA = Path(__file__).resolve().parents[1] / "data" / "stands500"


def design_table():
    design = json.loads((DATA / "design_constraints.json").read_text(encoding="utf-8"))
    settings = design["stand_sampling_config"]
    classes = settings["diameter_classes"]
    rows = [["Variable", "Small diameter", "Medium diameter", "Large diameter", "Status"]]

    def bounds(pair, digits):
        return "–".join(f"{v:.{digits}f}" for v in pair)

    for label, key, digits in [
        ("Trunk diameter (cm)", "diameter_cm_range", 0),
        ("Stem density (stems⋅ha-1)", "trees_per_ha_range", 0),
        ("Trunk height (m)", "clear_bole_height_m_range", 0),
        ("Live crown ratio", "live_crown_ratio_range", 2),
        ("LAI", "lai_range", 1),
        ("Leaf diameter (cm)", "leaf_diameter_cm_range", 0),
        ("Leaf thickness (cm)", "leaf_thickness_cm_range", 3),
        ("LMA (kg⋅m-2)", "leaf_lma_kg_m2_range", 3),
        ("Trunk dry density (g⋅cm-3)", "trunk_dry_density_g_cm3_range", 2),
        ("Target woody-branch mass fraction", "branch_woody_fraction_range", 2),
    ]:
        values = [bounds(c[key] if key in c else settings[key], digits) for c in classes]
        rows.append([label, *values, "sampled"])
    for label in ("Crown thickness (m)", "Leaf number density (m-3)", "Branch number density (m-3)"):
        rows.append([label, "derived", "derived", "derived", "derived"])
    for label, key, digits, status in [
        ("Basal area (m2⋅ha-1)", "basal_area_m2_ha_bounds", 0, "acceptance constraint"),
        ("Total height (m)", "total_height_m_bounds", 0, "derived constraint"),
        ("Leaf dry density (g⋅cm-3)", "leaf_dry_density_g_cm3_bounds", 2, "derived constraint"),
        ("Screening biomass (Mg⋅ha-1)", "agb_total_Mg_ha_bounds", 0, "acceptance constraint"),
    ]:
        if key in settings:
            values = [bounds(settings[key], digits) + " (all classes)", "", ""]
        else:
            values = [bounds(c[key], digits) for c in classes]
        rows.append([label, *values, status])
    return rows


def reference_table():
    with (DATA / "fixed_controls.csv").open(encoding="utf-8", newline="") as stream:
        values = {row["field"]: float(row["value"]) for row in csv.DictReader(stream)}
    wood = values["param.trunk.moisture"]
    if any(values[f"param.branch{i}.moisture"] != wood for i in range(1, 5)):
        raise ValueError("Reference wood moisture differs among trunks and branch orders")
    texture = ", ".join(f"{values['ground.' + part + '_mass_fraction']:.2f}" for part in ("sand", "silt", "clay"))
    return [
        ["Parameter", "Reference value"],
        ["Temperature used to calculate vegetation permittivity (°C)", f"{values['env.veg_temp_c']:g}"],
        ["Wood water mass fraction (trunks and branches)", f"{wood:.3f}"],
        ["Leaf water mass fraction", f"{values['param.leaf.moisture']:.4f}"],
        ["Needle water mass fraction", f"{values['needle_moisture']:.4f}"],
        ["Volumetric soil moisture (m3·m-3)", f"{values['param.ground.soil_moisture']:.2f}"],
        ["Soil sand, silt, and clay fractions", texture],
        ["Surface RMS height (cm)", f"{values['param.ground.rms_height_cm']:g}"],
        ["Surface correlation length (cm)", f"{values['surface_correlation_length']:g}"],
    ]


def table_files():
    tables = load_contract()["tables"]
    result = {}
    for name, rows in (("Table1", design_table()), ("Table2", reference_table())):
        stream = io.StringIO(newline="")
        csv.writer(stream, lineterminator="\n").writerows(rows)
        data = stream.getvalue().encode("utf-8")
        if hashlib.sha256(data).hexdigest() != tables[name]["csv_sha256"]:
            raise ValueError(f"{name} differs from the checked submission cells")
        result[tables[name]["path"]] = data
    return result


def check_appendix_table(path, expected):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    values = {(r["arm"], r["polarization"]): r["display_percent"] for r in rows}
    reference = {(arm, pol): value for arm, cells in expected.items() for pol, value in cells.items()}
    if len(rows) != len(reference) or values != reference:
        raise ValueError("Table B1 differs from the nine signed submission values")
