"""Verify frozen figure artifacts and panel layouts."""
import argparse
from collections import Counter
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageChops
from render_figures import ROOT, checked_artifacts, read_manifest, rows, sha


def check_source(item,project_root=None):
    source = Path(item["source"])
    if not source.is_absolute():
        if project_root is None:raise ValueError("Project-relative source checks require --project-root")
        root=Path(project_root).resolve();source=(root/source).resolve()
        if not source.is_relative_to(root):raise ValueError("Source path escapes project root")
    assert sha(source) == item["source_sha256"], source
    return source


def measure_png(actual, reference):
    out = {}
    with Image.open(actual) as image:
        out["size_px"] = image.size
        out["dpi"] = image.info["dpi"]
        assert all(abs(v - 600) < .1 for v in out["dpi"])
        if reference is not None:
            with Image.open(reference) as original:
                assert image.size == original.size
                delta = np.asarray(ImageChops.difference(image.convert("RGB"), original.convert("RGB")))
                out["changed_pixels"] = int(np.count_nonzero(np.any(delta > 0, axis=-1)))
                out["pixel_total"] = delta.shape[0] * delta.shape[1]
                out["mean_abs_channel_delta_8bit"] = float(delta.mean())
    return out


def fig02_geometry(rendered, reference):
    """Compare data paths and mark locations while ignoring SVG IDs and font metrics."""
    def marks(svg, tag, attrs):
        return [tuple(el.get(k) for k in attrs) for el in svg.iter() if el.tag.endswith("}" + tag)]

    original = ET.parse(reference).getroot()
    assert rendered.get("viewBox") == original.get("viewBox")
    checks = {}
    for tag, attrs in (("path", ("d", "transform", "style")), ("use", ("x", "y", "style")),
                       ("rect", ("x", "y", "width", "height"))):
        actual = marks(rendered, tag, attrs)
        assert actual == marks(original, tag, attrs), tag
        checks[tag] = len(actual)

    def panels(svg):
        return ["".join(el.itertext()) for el in svg.iter() if el.tag.endswith("}text")
                and "".join(el.itertext()).startswith(tuple(f"({letter})" for letter in "abcdefghi"))]
    assert panels(rendered) == panels(original)
    return checks


def verify_figures(manifest, directory, compare_source,project_root=None):
    evidence = {}
    for name, entry in manifest["figures"].items():
        checked_artifacts(entry)
        if compare_source:
            for artifact in [entry["renderer"], *entry["tables"], *entry["references"].values()]:
                check_source(artifact,project_root)
            if name == "fig05":
                check_source(entry["qa_source"],project_root)
                item = entry["tables"][-1]
                assert rows(ROOT / item["file"]) == [r for r in rows(check_source(item,project_root)) if r["plotted"] == "True"]
        out = directory / name
        result = {}
        for ext in ("png", "svg", "pdf"):
            actual = out / f"{entry['stem']}.{ext}"
            origin = entry["references"][ext]
            observed = sha(actual)
            result[ext] = dict(sha256=observed, reference_sha256=origin["source_sha256"],
                               byte_identical=observed == origin["source_sha256"])
        result["png"].update(measure_png(out / f"{entry['stem']}.png",
                                        check_source(entry["references"]["png"],project_root) if compare_source else None))
        svg = ET.parse(out / f"{entry['stem']}.svg").getroot()
        tags = Counter(child.tag.rsplit("}", 1)[-1] for child in svg.iter())
        texts = ["".join(el.itertext()) for el in svg.iter() if el.tag.endswith("}text")]
        assert tags["path"] and texts
        panel_count = sum(t.startswith(tuple(f"({letter})" for letter in "abcdefghijkl")) for t in texts)
        assert panel_count == (12 if name == "fig03" else 9), (name, panel_count)
        result["svg"].update(panels=panel_count, viewbox=svg.attrib["viewBox"])
        if name == "fig02" and compare_source:
            result["svg"]["identical_geometry_elements"] = fig02_geometry(svg, check_source(entry["references"]["svg"],project_root))
        assert (out / f"{entry['stem']}.pdf").read_bytes().startswith(b"%PDF-")
        if name == "fig03":
            notes = json.loads((out / "layout_verification.json").read_text(encoding="utf-8"))
            assert notes["all_text_inside_page"] and len(notes["panels"]) == 12
            assert sum(p["cells"] for p in notes["panels"] if p["array_match"]) == 10800
            assert all(result[ext]["sha256"] == notes["exports"][f"{entry['stem']}.{ext}"] for ext in result)
        if name == "fig05":
            notes = json.loads((out / "layout_verification.json").read_text(encoding="utf-8"))
            assert notes["color_limits_percent"] == entry["qa_source"]["color_limits_percent"]
            if compare_source:
                original = json.loads(Path(entry["qa_source"]["source"]).read_text(encoding="utf-8"))
                assert notes["middle_shared_limits"] == original["plot"]["middle_shared_limits"]
        evidence[name] = result
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("paper/rendered"), help="existing render directory")
    parser.add_argument("--compare-local-sources", action="store_true", help="also inspect author paths recorded in the manifest, read-only")
    parser.add_argument("--project-root",type=Path,help="Authorized external project root for relative source identities")
    parser.add_argument("--require-retained", action="store_true", help="require all nine exports to match the retained verification baseline")
    args = parser.parse_args()
    spec = read_manifest()
    evidence = verify_figures(spec, args.out, args.compare_local_sources,args.project_root)
    qualification = "diagnostics_only"
    if args.require_retained:
        baseline_path = ROOT / "docs/figures/verification.json"
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))["figures"]
        for name, exports in evidence.items():
            for extension in ("png", "pdf", "svg"):
                if exports[extension]["sha256"] != baseline[name][extension]["sha256"]:
                    parser.exit(1, f"Retained output hash mismatch: {name} {extension}\n")
        qualification = "all_nine_retained_exports_match"
    print(json.dumps(dict(figures=evidence, output_qualification=qualification,
                          compared_local_sources=args.compare_local_sources), indent=2))


if __name__ == "__main__":
    main()



