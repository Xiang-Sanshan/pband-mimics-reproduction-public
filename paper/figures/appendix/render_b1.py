"""Render manuscript Appendix A1 and B1 from the published equations and frozen E07 tables."""
import csv
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

import argparse,os
from dataclasses import replace
from matplotlib.ft2font import FT2Font
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',required=True,type=Path)
HERE=parser.parse_args().out
HERE.mkdir(parents=True,exist_ok=True)
PAPER = Path(__file__).resolve().parents[2]
TABLES = Path(__file__).resolve().parent
WIDTH = 6.2
POLS = ("HH", "HV", "VV")
COLOURS = ("#000000", "#D55E00", "#0072B2", "#009E73")
DPI = 600


def setup_fonts():
    math_face = os.environ.get('CAMBRIA_MATH_FONT') or font_manager.findfont('Cambria Math',fallback_to_default=False)
    if FT2Font(math_face).family_name != 'Cambria Math': raise ValueError('Expected licensed Cambria Math face')
    font_manager.fontManager.addfont(str(math_face))
    if font_manager.fontManager.ttflist[-1].name != 'Cambria Math':
        font_manager.fontManager.ttflist[-1]=replace(font_manager.fontManager.ttflist[-1],name='Cambria Math')
        font_manager.fontManager._findfont_cached.cache_clear()
    font_manager.findfont('Times New Roman',fallback_to_default=False)
    plt.rcParams.update({
        "font.family": "Times New Roman", "font.size": 9,
        "svg.fonttype": "none", "pdf.fonttype": 42, "svg.hashsalt": "E07-A1-B1-20261123",
        "font.sans-serif": ["Times New Roman"], "axes.spines.top": False,
        "axes.spines.right": False, "axes.linewidth": .65,
        "mathtext.fontset": "custom", "mathtext.rm": "Cambria Math",
        "mathtext.it": "Cambria Math", "mathtext.bf": "Cambria Math",
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    })


def export(fig, name):
    for ext in ("png", "svg", "pdf"):
        fig.savefig(HERE / f"{name}.{ext}", dpi=DPI, facecolor="white")
    plt.close(fig)


def diagram():
    fig = plt.figure(figsize=(WIDTH, 1.45))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    ink = "#1c2830"
    boxes = ((.011, .264, "Trunk geometry", r"$𝑇(𝑑)$"),
             (.347, .305, "Density-scaled operators", r"$𝐵=𝑛𝑇(𝑑)$"),
             (.723, .265, "Linear backscatter", r"$𝐹(𝐵)$"))
    for x, width, label, formula in boxes:
        ax.add_patch(FancyBboxPatch((x, .57), width, .372,
                     boxstyle="round,pad=0.005,rounding_size=0.016",
                     facecolor="#f2f6f7", edgecolor="#75909c", linewidth=.85))
        ax.text(x+width/2, .839, label, ha="center", va="center",
                color=ink, fontweight="bold", fontsize=10.4)
        ax.text(x+width/2, .657, formula, ha="center", va="center", color=ink, fontsize=13)
    for x0, x1 in ((.283, .341), (.659, .716)):
        ax.annotate("", xy=(x1, .752), xytext=(x0, .752),
                    arrowprops=dict(arrowstyle="-|>", color=ink, lw=1.25,
                                    shrinkA=0, shrinkB=0, mutation_scale=11))
    ax.plot([.385, .385], [.072, .45], lw=.8, color="#c2c9cc")
    parts = ((.015, "(a)  First derivative", "#245c7a", r"$𝐹_{𝑑}=D𝐹(𝐵)[𝑛𝑇^{\prime}(𝑑)]$"),
             (.408, "(b)  Mixed derivative", "#9c562d",
              r"$𝐹_{𝑑𝑛}=D^{2}𝐹(𝐵)[𝑛𝑇^{\prime}(𝑑),𝑇(𝑑)]+D𝐹(𝐵)[𝑇^{\prime}(𝑑)]$"))
    for x, label, col, formula in parts:
        ax.text(x, .399, label, color=col, va="center", fontsize=10.7, fontweight="bold")
        ax.text(x, .178, formula, color=ink, va="center", fontsize=11.8)
    export(fig, "Figure_A1")


def frozen(name, digest):
    path = TABLES / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def removal():
    curves = frozen("E07_fitted_curves.csv", "2adeeac43119134093a575277035aee01e2e1c499ba0e2e52099edb27ce94463")
    summaries = frozen("E07_summary.csv", "83140193add0a22a862bc505a02a6d15f0db4f04d0c5f29d5ffd855106dc992d")
    rows = {(r["arm"], r["polarization"]): r for r in summaries}
    fig = plt.figure(figsize=(WIDTH, 3.48))
    arms = ("full", "without_branches", "without_leaves", "without_needles")
    labels = ("Full canopy", "Without branches", "Without leaves", "Without needles")
    axes_top = fig.subplots(1, 3, gridspec_kw={"left": .098, "right": .984,
                            "wspace": .40, "top": .833, "bottom": .478})
    for i, (ax, pol) in enumerate(zip(axes_top, POLS)):
        for arm, label, colour, ls in zip(arms, labels, COLOURS, ("-", "--", "-.", ":")):
            series = [r for r in curves if r["arm"] == arm and r["polarization"] == pol]
            assert len(series) == 500
            ax.plot([float(r["reference_AGB_Mg_ha"]) for r in series],
                    [float(r["DC_linear_fitted"]) for r in series],
                    label=label, color=colour, ls=ls, lw=1.18)
        ax.set(yscale="log", xlim=(55,465), xticks=[100,200,300,400])
        ax.set_title(f"({chr(97+i)})  {pol}", loc="left", fontweight="bold", fontsize=9.7, pad=3)
        ax.grid(axis="y", color=".90", lw=.46)
        ax.set_axisbelow(True)
        ax.tick_params(pad=1.8, length=2.4)
    axes_top[0].set_ylabel(r"Direct-crown $\sigma^{0}$", labelpad=1.6, fontsize=9.6)
    fig.text(.544, .384, r"Intact-stand AGB ($\mathrm{Mg}\,\mathrm{ha}^{-1}$)",
             ha="center", va="center", fontsize=9.5)
    fig.legend(*axes_top[0].get_legend_handles_labels(), loc="upper center", ncol=4,
               frameon=False, bbox_to_anchor=(.525,.997), columnspacing=1.10,
               handlelength=2.2, handletextpad=.45, borderaxespad=.1, fontsize=8.7)
    panels = (("(d)  Branches removed", "without_branches", "#a84708",
               (-100.22,-97.5), [-100,-99,-98]),
              ("(e)  Broadleaves removed", "without_leaves", "#00699a",
               (0,15), [0,5,10,15]),
              ("(f)  Needles removed", "without_needles", "#00765e",
               (0,.8), [0,.2,.4,.6,.8]))
    axes_bottom = fig.subplots(1, 3, gridspec_kw={"left":.065, "right":.98,
                               "wspace":.42, "top":.273, "bottom":.109})
    for ax,(title,arm,col,limits,ticks) in zip(axes_bottom, panels):
        for y,pol in zip([2,1,0], POLS):
            row = rows[arm,pol]
            assert int(row["n"]) == 500
            # Frozen effect = 1 - removed/intact, so negate and swap the endpoints.
            mid = -100 * float(row["median_net_removal_effect"])
            lo = -100 * float(row["effect_q975"])
            hi = -100 * float(row["effect_q025"])
            ax.plot([lo,hi], [y,y], color=col, lw=1.15)
            ax.vlines([lo,hi], y-.115, y+.115, color=col, lw=.85)
            ax.plot(mid, y, "o", mec="white", mew=.45, ms=4.7, color=col)
        ax.set(xlim=limits, xticks=ticks, ylim=(-.45,2.45), yticks=[2,1,0], yticklabels=POLS)
        ax.set_title(title, loc="left", fontsize=9.3, fontweight="bold", pad=3)
        ax.grid(axis="x", lw=.4, color="#c4ccd0")
        ax.set_axisbelow(True)
        ax.tick_params(length=2.3, pad=1.8)
    fig.text(.523,.022, "Change in direct-crown backscatter relative to intact canopy (%)",
             ha="center", va="center", fontsize=9.5)
    export(fig, "Figure_B1")


if __name__ == "__main__":
    setup_fonts()
    removal()
