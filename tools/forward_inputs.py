"""Resolve a reader-owned stand description from the released author parameter tables."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source_rows(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def describe_stand(stand_id):
    template = json.loads((ROOT / "forward/reference_stand.template.json").read_text(encoding="utf-8"))
    stands = source_rows(template["stand_table"])
    bindings = source_rows(template["case_binding"])
    matching = [row for row in stands if row["stand_sample_id"] == stand_id]
    paired = [row for row in bindings if row["stand_id"] == stand_id]
    if len(matching) != 1 or len(paired) != 1:
        raise ValueError(f"Expected one archived design and one case binding for {stand_id}")
    values = dict(matching[0])
    del values["stand_sample_id"]
    mapping = source_rows(template["parameter_map"])
    names = [row["stand_column"] for row in mapping]
    if len(names) != 29 or len(set(names)) != 29 or set(names) != set(values):
        raise ValueError("The card mapping must cover each of the 29 released columns once")
    controls = source_rows(template["fixed_controls"])
    return {
        "stand_id": stand_id,
        "scope": template["scope"],
        "design_values": values,
        "fixed_controls": {row["field"]: {"value": row["value"], "unit": row["unit"]} for row in controls},
        "reference_modes": template["reference_modes"],
        "parameter_map": template["parameter_map"],
        "cross_model_configuration": template["cross_model_configuration"],
        "archived_case": paired[0],
    }


def runner_case(stand_id):
    """Resolve paths in the original author runner schema without touching any cards."""
    src = ROOT / "forward/mimics1_case.template.json"
    case = json.loads(src.read_text(encoding="utf-8"))
    for section, key in (("run", "name"), ("run", "output_dir"), ("fortran", "input_overrides_dir")):
        case[section][key] = case[section][key].format(stand_id=stand_id)
    return case
