"""Render the manuscript 3-by-4 layout from the frozen stand-bin elasticities."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.text import Text
import numpy as np
from PIL import Image


PATHS = ("DC", "GT", "TG", "TOTAL")
POLS = ("HH", "HV", "VV")
PARAMETERS = {
    "Dtrunk": "Trunk diameter", "Nstem": "Stem density", "Htrunk": "Trunk height",
    "Hcrown": "Crown thickness", "LAI": "Leaf area index", "dleaf": "Leaf diameter",
    "tleaf": "Leaf thickness", "branch_diameter_group": "Branch diameters",
    "branch_length_group": "Branch lengths",
}
LIMIT = 2.8330511705975123
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_data(directory):
    path = directory / "AD_bin_plot_data.csv"
    expected = json.loads((directory / "table_hashes.json").read_text(encoding="utf-8"))
    if sha(path) != expected[path.name]:
        raise ValueError("Frozen plotting table hash mismatch")
    groups = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["usable_stands"] != "5":
                raise ValueError("Incomplete AGB-bin support")
            groups[row["path"],row["polarization"],row["parameter"]].append(row)
    if set(groups) != set(product(PATHS, POLS, PARAMETERS)):
        raise ValueError("Incorrect panel or parameter coverage")
    edges = None
    panels = {}
    for pathway, pol in product(PATHS,POLS):
        all_values = []
        for param in PARAMETERS:
            rows = sorted(groups[pathway,pol,param], key=lambda row:int(row["bin_id"]))
            if [int(r["bin_id"]) for r in rows] != list(range(1,101)):
                raise ValueError("Incorrect AGB bin order")
            left, right = (np.asarray([float(r[key]) for r in rows])
                           for key in ("plot_left_AGB", "plot_right_AGB"))
            current = np.r_[left, right[-1]]
            if not np.array_equal(left[1:], right[:-1]) or not np.all(np.diff(current) > 0):
                raise ValueError("Invalid AGB bin edges")
            if edges is None:
                edges = current
            if not np.array_equal(edges,current):
                raise ValueError("Panels must share the source AGB edges")
            all_values.append([float(r["mean_elasticity"]) for r in rows])
        panels[pathway,pol] = np.asarray(all_values)
        if not np.isfinite(panels[pathway,pol]).all():
            raise ValueError("Nonfinite AD elasticity")
    return path, edges, panels


def verify_text(fig):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    canvas = fig.bbox
    for label in fig.findobj(Text):
        if not label.get_visible() or not label.get_text():
            continue
        bounds = label.get_window_extent(renderer)
        if not (bounds.x0 >= 0 and bounds.y0 >= 0 and bounds.x1 <= canvas.width and bounds.y1 <= canvas.height):
            raise ValueError(f"Label outside the page: {label.get_text()!r}")


def render(path, edges, panels, out):
    mms, shape = (180, 126), (3, 4)
    fig, axes = plt.subplots(*shape, figsize=tuple(v/25.4 for v in mms))
    fig.subplots_adjust(left=.082, right=.900, bottom=.215, top=.905, wspace=.10, hspace=.25)
    bar_pos = [.926,.23,.014,.56]
    identities = ((p,q) for q,p in product(POLS, PATHS))
    checks = []
    for index, (ax, (pathway, pol)) in enumerate(zip(axes.flat, identities, strict=True)):
        matrix = panels[pathway,pol]
        plot = ax.pcolormesh(edges, np.arange(10), matrix, cmap="RdBu_r", norm=Normalize(-LIMIT,LIMIT),
                             shading="flat", antialiased=False)
        if not np.array_equal(np.asarray(plot.get_array()).reshape(9,100), matrix):
            raise ValueError("Rendered values differ from the frozen table")
        ax.set_ylim(9,0)
        ax.set_xlim(edges[0],edges[-1])
        ax.set_xticks([100,200,300,400])
        ax.set_yticks(np.arange(9)+.5, [str(row) for row in range(1, len(PARAMETERS)+1)] if index%shape[1]==0 else [""]*9)
        ax.tick_params(axis="x", bottom=index >= 8, labelbottom=index >= 8, length=2, pad=2)
        ax.tick_params(axis="y", length=0, pad=3.5)
        title = "Total" if pathway == "TOTAL" else pathway
        ax.set_title(f"({chr(97+index)})", loc="left", pad=2, fontsize=10)
        if index < 4:
            ax.text(.5, 1.22, title, transform=ax.transAxes, ha="center", fontsize=11.5, fontweight="bold")
        if index % 4 == 0:
            fig.text(.007, (ax.get_position().y0+ax.get_position().y1)/2, pol,
                     va="center", ha="left", fontsize=10.5, fontweight="bold")
        for spine in ax.spines.values():
            spine.set_visible(False)
        checks.append(dict(path=pathway, polarization=pol, cells=matrix.size, array_match=True))
    for ax in axes[:, 0]:
        assert [t.get_text() for t in ax.get_yticklabels()] == [str(i) for i in range(1, 10)]
        assert np.array_equal(ax.get_yticks(), np.arange(9) + .5)
    color_ax = fig.add_axes(bar_pos)
    colorbar = fig.colorbar(plot, cax=color_ax, ticks=[-LIMIT,-LIMIT/2,0,LIMIT/2,LIMIT])
    colorbar.ax.set_yticklabels(["−2.833","−1.417","0","1.417","2.833"])
    colorbar.ax.tick_params(length=2, pad=2, labelsize=8.7)
    fig.text(.945,.84,"Mean AD\nelasticity", ha="center", va="bottom", fontsize=9.3)
    fig.text(.491,.135,r"AGB (Mg ha$^{-1}$)",ha="center",fontsize=11.2)

    # Centre each row of the shared key using the actual rendered text widths.
    legend_size = 10.0
    gap_pt = 13.0
    labels = [f"({i}) {name.lower()}" for i, name in enumerate(PARAMETERS.values(), 1)]
    legend_rows = []
    for items, y in ((labels[:5], .081), (labels[5:], .034)):
        row = [fig.text(0, y, label, ha="left", va="center", fontsize=legend_size)
               for label in items]
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        widths = [t.get_window_extent(renderer).width / fig.bbox.width for t in row]
        gap = gap_pt / (72 * fig.get_figwidth())
        total = sum(widths) + gap * (len(items) - 1)
        if total > .96:
            raise ValueError("The parameter key is wider than the figure")
        x = (1 - total) / 2
        for item, width in zip(row, widths):
            item.set_x(x)
            x += width + gap
        legend_rows.append(row)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for row in legend_rows:
        boxes = [t.get_window_extent(renderer) for t in row]
        assert all(a.x1 < b.x0 for a, b in zip(boxes, boxes[1:]))
    assert legend_rows[1][0].get_window_extent(renderer).y1 < legend_rows[0][0].get_window_extent(renderer).y0
    verify_text(fig)
    stem = "Figure_3_parameter_key"
    png = out / f"{stem}.png"
    fig.savefig(png,dpi=600,facecolor="white")
    for extension in ("pdf","svg"):
        fig.savefig(out/f"{stem}.{extension}",facecolor="white")
    plt.close(fig)
    with Image.open(png) as graphic:
        if any(abs(v-600) > .1 for v in graphic.info["dpi"]):
            raise ValueError("Exported PNG DPI differs from 600")
        pixels = list(graphic.size)
    if plt.rcParams["font.family"][0] not in (out/f"{stem}.svg").read_text(encoding="utf-8"):
        raise ValueError("SVG lacks the specified text font")
    return dict(legend_rows=[labels[:5], labels[5:]], legend_pt=legend_size, xtick_pt=plt.rcParams["xtick.labelsize"], shape=shape, size_mm=mms, pixels=pixels, dpi=600, panels=checks, source=str(path),
                source_sha256=sha(path), color_limits=[-LIMIT,LIMIT], all_text_inside_page=True,
                exports={file.name:sha(file) for file in out.glob(stem+"*")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--portable-fonts", action="store_true")
    args = parser.parse_args()
    path, edges, panels = load_data(args.source)
    family = "STIXGeneral" if args.portable_fonts else "Times New Roman"
    plt.rcParams.update({"font.family":family,"font.size":9,"axes.titlesize":10,
                         "xtick.labelsize":9.5,"ytick.labelsize":10.0,"svg.fonttype":"none",
                         "pdf.fonttype":42,"axes.linewidth":.5})
    args.out.mkdir(parents=True,exist_ok=True)
    results = render(path,edges,panels,args.out)
    with (args.out/"layout_verification.json").open("w",encoding="utf-8") as stream:
        json.dump(results,stream,indent=2)
    print("All 10,800 displayed cells match the frozen plotting table")


if __name__ == "__main__":
    main()
