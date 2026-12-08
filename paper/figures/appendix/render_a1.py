"""Render Figure A1 from the manuscript equations."""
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
    boxes = ((.011, .264, "Trunk geometry", r"$𝐓(𝑑)$"),
             (.347, .305, "Density-scaled operators", r"$𝐁=𝑛𝐓(𝑑)$"),
             (.723, .265, "Linear backscatter", r"$𝐹(𝐁)$"))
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
    parts = ((.015, "(a)  First derivative", "#245c7a", r"$𝐹_{𝑑}=D𝐹(𝐁)[𝑛𝐓^{\prime}(𝑑)]$"),
             (.408, "(b)  Mixed derivative", "#9c562d",
              r"$𝐹_{𝑑𝑛}=D^{2}𝐹(𝐁)[𝑛𝐓^{\prime}(𝑑),𝐓(𝑑)]+D𝐹(𝐁)[𝐓^{\prime}(𝑑)]$"))
    for x, label, col, formula in parts:
        ax.text(x, .399, label, color=col, va="center", fontsize=10.7, fontweight="bold")
        ax.text(x, .178, formula, color=ink, va="center", fontsize=11.8)
    export(fig, "Figure_A1")


if __name__ == '__main__':
    setup_fonts()
    diagram()
