"""Verify final 2.1 Figure 7 output geometry, panel content and attribution."""
import argparse
import hashlib
import json
import platform
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'paper' / 'figures' / 'fig07'))
from contract import DEFAULT_INPUT, OUTPUT_NAMES, SPECS, evidence_path, load_tables, output_path, sha256

SVG_NS = '{http://www.w3.org/2000/svg}'
RASTER_SIZE = (7500, 7710)
PNG_END = b'\0\0\0\0IEND\xaeB`\x82'


def fingerprint(nodes):
    packed = json.dumps(nodes, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(packed).hexdigest()


def svg_summary(path):
    """Read SVG coordinates while ignoring transient IDs and document metadata."""
    root = ET.parse(path).getroot()
    panels = {}
    for axis in root.iter(SVG_NS + 'g'):
        if not axis.get('id', '').startswith('axes_'):
            continue
        patches = [node for node in axis if node.get('id', '').startswith('patch_')]
        frame = patches[0].find(SVG_NS + 'path').get('d')
        collection = [node for node in axis if node.get('id', '').startswith('PathCollection_')]
        markers = [(node.get('x'), node.get('y'), node.get('style'))
                   for group in collection for node in group.iter(SVG_NS + 'use')]
        lines = [node for node in axis if node.get('id', '').startswith('line2d_')]
        strokes = [node.get('d') for line in lines for node in line.iter(SVG_NS + 'path')]
        labels = [''.join(''.join(text.itertext()).split())
                  for text in axis.iter(SVG_NS + 'text')]
        panels[axis.get('id')] = dict(
            frame=frame, markers=len(markers), marker_sha256=fingerprint(markers),
            line_paths=len(strokes), line_sha256=fingerprint(strokes),
            labels_sha256=fingerprint(labels),
        )
    return dict(viewbox=root.get('viewBox'), panels=panels)


def verify_portable_panels(actual, expected, *, fixed_axes=True):
    """Layout may reflow, but the exported panel set and plotted series must agree."""
    if actual["viewbox"] != expected["viewbox"] or actual["panels"].keys() != expected["panels"].keys():
        raise ValueError("Portable SVG page or panel set differs")
    fields = ("markers", "line_paths")
    if fixed_axes:
        fields += ("frame", "marker_sha256", "line_sha256")
    for name, panel in actual["panels"].items():
        for key in fields:
            if panel[key] != expected["panels"][name][key]:
                raise ValueError(f"Portable SVG differs in {name}: {key}")


def verify_png(path):
    from PIL import Image

    try:
        with Image.open(path) as image:
            if image.format != 'PNG' or image.size != RASTER_SIZE:
                raise ValueError(f"expected a {RASTER_SIZE} PNG, found {image.format} {image.size}")
            size = image.size
            image.verify()
        with Image.open(path) as image:
            image.load()
        with path.open('rb') as stream:
            stream.seek(-len(PNG_END), 2)
            if stream.read() != PNG_END:
                raise ValueError('missing complete IEND chunk')
    except (OSError, SyntaxError, ValueError, struct.error, Image.DecompressionBombError) as exc:
        raise ValueError(f"invalid Figure 7 PNG: {exc}") from exc
    return size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', '--out', type=Path, default=ROOT / 'outputs' / 'phase2' / 'fig07')
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--portable-fonts', action='store_true', help='Check panel and series counts in a portable replot')
    args = parser.parse_args()
    try:
        output = output_path(args.output_dir)
        destination = evidence_path(args.evidence) if args.evidence else None
        tables = load_tables()
        meta = json.loads((DEFAULT_INPUT / 'provenance.json').read_text(encoding='utf-8'))
        hashes = {name: sha256(output / name) for name in OUTPUT_NAMES}
        size = verify_png(output / OUTPUT_NAMES[0])
        with (output / OUTPUT_NAMES[1]).open('rb') as pdf:
            if not pdf.read(8).startswith(b'%PDF-'):
                raise ValueError('invalid Figure 7 PDF signature')
            pdf.seek(-16, 2)
            if not pdf.read().strip().endswith(b'%%EOF'):
                raise ValueError('Figure 7 PDF is incomplete')
        geometry = svg_summary(output / OUTPUT_NAMES[2])
        expected = meta['reference_svg_summary']
        if args.portable_fonts:
            verify_portable_panels(geometry, expected)
        elif geometry != expected:
            fields = [f"{axis}.{field}" for axis, info in expected['panels'].items()
                      for field, value in info.items()
                      if geometry['panels'].get(axis, {}).get(field) != value]
            if geometry['panels'].keys() != expected['panels'].keys():
                fields.append('panel identities')
            if geometry['viewbox'] != expected['viewbox']:
                fields.append('viewBox')
            raise ValueError(f"SVG differs from final 2.1 panel/geometry baseline: {', '.join(fields)}")
    except (OSError, ValueError, ET.ParseError, ImportError) as exc:
        parser.exit(1, f"Figure 7: {exc}\n")
    evidence = {
        'result': 'PASS_FROZEN_REPLOT', 'python': platform.python_version(),
        'output_sha256': hashes, 'png_dimensions_px': size,
        'reference_png_sha256': meta['reference_png_sha256'],
        'png_byte_identical': hashes[OUTPUT_NAMES[0]] == meta['reference_png_sha256'],
        'reference_svg_sha256': meta['reference_svg_sha256'],
        'render_mode': 'portable_fonts' if args.portable_fonts else 'strict_layout',
        'svg_geometry_matches_reference': geometry == expected, 'svg_summary': geometry,
        'panels': [
            dict(panel=chr(97 + index), file=spec[0], tier=spec[1], rows=len(rows),
                 value_column=spec[-1], value_min=min(float(row[spec[-1]]) for row in rows),
                 value_max=max(float(row[spec[-1]]) for row in rows))
            for index, (spec, rows) in enumerate(zip(SPECS, tables, strict=True))
        ],
        'exact_soil_dc_zeros': sum(row['zero_dependency'] for row in tables[-1]),
        'native_solver_execution': 'NOT_RUN',
    }
    if destination:
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=destination.parent,
                                    prefix='.fig07-', delete_on_close=False) as stream:
                stream.write(json.dumps(evidence, indent=2) + '\n')
                stream.close()
                Path(stream.name).replace(destination)
        except OSError as exc:
            parser.exit(1, f"Figure 7: {exc}\n")
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()

