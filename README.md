# P-band forest backscatter: MIMICS-I reproduction

This repository contains the input parameters for 500 simulated stands, selected simulation outputs, and the scripts for the P-band backscatter analyses. Run this command from the folder containing `review.py` (Python 3.12 or later).

```sh
python -I -S -B review.py
```

Open `outputs/reviewer/index.html`. The tables are in `outputs/reviewer/tables/`. The command builds Fig. 1 and Tables 1, 2 and B1. It also draws the Fig. 6 endpoint estimates and reports the curve RMSEs. It runs offline with the Python standard library.

The full six-panel comparison is Fig. 6 of the manuscript. The six study-generated CSVs are included. See [Figure 6](FIGURE6.md) to refit the curves. Open the [archived endpoint plot](archive/Fig6_receipt_summary.svg) or see the [Figure 6 notes](FIGURE6.md). The complete six-panel figure is in the manuscript.

## Draw the other figures

In a Python 3.13 environment with Times New Roman and Cambria Math installed, run

```sh
python -m pip install -r environment/render.lock
python -I -B review.py figures
```

The figures are saved in `outputs/figures/`.

| Figure | Source |
|---|---|
| 1, A1 | Author schematics. Fig. 1 is exported as SVG. |
| 2 | Archived backscatter trends and binned pathway contributions |
| 3 | Binned stand elasticities |
| 4 | Sensitivities recalculated from 300 archived derivative records |
| 5 | Paired wet and dry simulations and archived bootstrap bands |
| 7 | Archived derivative and finite-difference comparisons |
| B1 | Paired ablation responses and archived curves for 500 stands |

Figs. 2–5, 7, A1 and B1 are exported as PNG, PDF and SVG. The quick check needs no fonts. Some figure renderers require an existing, separately licensed Cambria Math font file; if you have one, point `CAMBRIA_MATH_FONT` to it. The release does not provide fonts or convert font files during the quick check.

## Stand inputs and optional fits

```sh
python -B tools/reproduce.py stands --out outputs/design
python -B tools/reproduce.py forward-inputs --stand stand_025 --out outputs/example
```

These commands rebuild the sampled design and write the mapped parameters for one stand. To refit Fig. 5, install `environment/fig06.lock` in the same way as the render dependencies, then run `python -B tools/reproduce.py figure5-refit --out outputs/fit5`. Physical simulations require the study builds and input decks. [Model versions and package contents](SCOPE.md)

## Repository layout

`analysis/` holds the calculations, `tools/` the command-line tools, and `data/` the archived analysis inputs. Generated files go under `outputs/`. Run `python -B tools/reproduce.py --help` to list the individual commands.

## License

See [LICENSE](LICENSE) for the original code. That license does not apply to data, archived simulation outputs, third-party software or fonts.
