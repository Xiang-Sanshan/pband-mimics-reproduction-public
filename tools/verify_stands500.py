"""Validate the released synthetic stand panel and optionally audit local primary sources."""
import argparse
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from material_controls import verify_packaged, audit_sources

DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data" / "stands500"
KEY = "stand_sample_id"
EXPECTED_IDS = [f"stand_{i:03}" for i in range(1, 501)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        require(len(fields) == len(set(fields)), f"{path.name}: duplicate header")
        rows = list(reader)
        require(all(None not in row and None not in row.values() for row in rows),
                f"{path.name}: malformed row")
        return rows


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=3e-14, abs_tol=1e-14)


def verify(data, project):
    manifest = json.loads((data / "provenance.json").read_bytes())
    names = ("stand_inputs.csv", "design_coordinates.csv", "derived_agb.csv")
    tables = {name: read_rows(data / name) for name in names}
    mapping = read_rows(data / "case_mapping.csv")
    dictionary = read_rows(data / "fields.csv")
    controls = read_rows(data / "fixed_controls.csv")
    material_meta = verify_packaged(data,controls)
    for name, rows in tables.items():
        require([r[KEY] for r in rows] == EXPECTED_IDS, f"{name}: missing, duplicate or reordered IDs")
        expected = [r["field"] for r in dictionary if r["table"] == name]
        require(list(rows[0]) == expected, f"{name}: unexpected or missing fields")
    require([r["stand_id"] for r in mapping] == EXPECTED_IDS, "case_mapping: unexpected IDs")
    for i, (entry, design, mass) in enumerate(zip(mapping, tables[names[1]], tables[names[2]]), 1):
        require(entry["design_sample_index"] == entry["primary_data_row"] == design["sample_index"] == str(i),
                f"case_mapping: wrong row for {entry['stand_id']}")
        require(close(float(mass["agb.old_no_needle_Mg_ha"]) + float(mass["agb.needle_Mg_ha"]),
                      mass["agb.total_Mg_ha"]), f"dry mass closure failed for {entry['stand_id']}")
        require(all(re.fullmatch(r"[0-9a-f]{64}", entry[k]) for k in ("input_resolved_sha256", "output_sha256")),
                f"case_mapping: invalid hash for {entry['stand_id']}")
    for name, digest in manifest["release_csv_sha256_lf"].items():
        content = (data / name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(content).hexdigest() == digest, f"{name}: release fingerprint mismatch")
    if project is None:
        return
    audit_sources(data,project,material_meta)
    sources = {k: project / s["path"] for k, s in manifest["sources"].items()}
    for k, path in sources.items():
        require(hashlib.sha256(path.read_bytes()).hexdigest() == manifest["sources"][k]["sha256"],
                f"source fingerprint mismatch: {k}")
    design = read_rows(sources["design"])
    primary = read_rows(sources["primary"])
    historic = json.loads(sources["manifest"].read_bytes())
    require(historic["source_metadata_sha256"] == manifest["sources"]["old"]["sha256"]
            and historic["response_sha256"] == manifest["sources"]["primary"]["sha256"],
            "primary provenance chain mismatch")
    for key, rows in (("design", design), ("primary", primary)):
        require([r[KEY] for r in rows] == EXPECTED_IDS, f"original {key}: wrong IDs or order")
    qc = {r["stand_id"]: r for r in read_rows(sources["qc"]) if r["level"] == "nominal"}
    require(len(historic["source_cases"]) == 500 and set(qc) == set(EXPECTED_IDS), "incomplete case ledger")
    require(list(tables[names[0]][0]) == [KEY] + [k for k in design[0] if k.startswith("param.")],
            "incomplete original parameter projection")
    for i, (d, p, c) in enumerate(zip(design, primary, historic["source_cases"])):
        stand = d[KEY]
        require((p["band"], p["interference_state"], p["status"], p["material_reference"]) ==
                ("P", "nominal", "success", "complete_moisture_supplied_density"), f"{stand}: wrong source state")
        for name, src in zip(names, (d, d, p)):
            row = tables[name][i]
            require(all(k in src and src[k] == v for k, v in row.items()), f"{name}: {stand} source mismatch")
        require(all(close(d[k], p[k]) for k in tables[names[0]][i] if k != KEY),
                f"{stand}: primary parameters differ from design")
        for fixed in controls:
            if fixed["source"] in ("design", "primary"):
                source = d if fixed["source"] == "design" else p
                require(source[fixed["field"]] == fixed["value"], f"{stand}: fixed control mismatch")
        q = qc[stand]
        require(all(mapping[i][k] == v for k, v in c.items())
                and q["output_csv_sha256"] == c["output_sha256"]
                and q["input_resolved_sha256"] == c["input_resolved_sha256"]
                and q["input_check"] == q["run_check"] == "PASS", f"{stand}: nominal case provenance mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--project-root", type=Path, help="optional local root of the original study")
    args = parser.parse_args()
    try:
        verify(args.data_dir, args.project_root)
    except (ValueError, OSError, KeyError, csv.Error) as exc:
        sys.exit(f"FAIL: {exc}")
    print("PASS: 500 unique stand IDs, 29 design model parameters, 500 final-primary mappings, dry AGB closure and CSV fingerprints")
    print("PASS: fixed material temperatures, by-weight soil texture and separate moisture bases")
    if args.project_root:
        print("PASS: original source hashes, all projected values, fixed tabular controls and all 500 nominal QC mappings")
