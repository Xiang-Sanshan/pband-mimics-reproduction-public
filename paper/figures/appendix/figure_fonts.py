"""Typeface and layout settings shared by appendix figures A1 and B1."""
from dataclasses import replace
import os
from matplotlib import font_manager, rcParams
from matplotlib.ft2font import FT2Font


def setup_fonts(portable_fonts):
    if portable_fonts:
        fonts = {"font.family": "STIXGeneral", "mathtext.fontset": "stix"}
    else:
        math_face = os.environ.get("CAMBRIA_MATH_FONT") or font_manager.findfont("Cambria Math", fallback_to_default=False)
        if FT2Font(math_face).family_name != "Cambria Math":
            raise ValueError("Expected a licensed standalone Cambria Math face")
        manager = font_manager.fontManager
        manager.addfont(str(math_face))
        if manager.ttflist[-1].name != "Cambria Math":
            manager.ttflist[-1] = replace(manager.ttflist[-1], name="Cambria Math")
            manager._findfont_cached.cache_clear()
        font_manager.findfont("Times New Roman", fallback_to_default=False)
        fonts = {"font.family": "Times New Roman", "font.sans-serif": ["Times New Roman"],
                 "mathtext.fontset": "custom", "mathtext.rm": "Cambria Math",
                 "mathtext.it": "Cambria Math", "mathtext.bf": "Cambria Math"}
    rcParams.update({
        **fonts, "font.size": 9, "svg.fonttype": "none", "pdf.fonttype": 42,
        "svg.hashsalt": "E07-A1-B1-20261123", "axes.spines.top": False,
        "axes.spines.right": False, "axes.linewidth": .65,
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    })
