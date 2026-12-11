# P-band forest backscatter: MIMICS-I reproduction

Version 3.2.3 adds the revised manuscript’s structural sensitivity analyses to the reproduction package for 500 simulated stands. It also computes P-band backscatter and its crown-thickness derivative for four stands with fixed optical properties. To build the tables and the quick-look figures, run this command from the repository root with Python 3.12 or later.

```sh
python -I -S -B review.py
```

Open `outputs/reviewer/index.html`. The tables are in `outputs/reviewer/tables/`. The command builds Fig. 1 and Tables 1, 2 and B1. It also draws the Fig. 6 endpoint estimates and reports the curve RMSEs. It also recomputes the three revised structural analyses and links their output tables. It runs offline with the Python standard library.

For the cross-model comparison, see the [archived endpoint plot](archive/Fig6_receipt_summary.svg) or [refit and redraw Fig. 6](FIGURE6.md) using the six included CSVs.

## Revised structural analyses

To run just the new calculations, without third-party packages or a solver:

```sh
python -I -S -B review.py revision
```

The results go to **outputs/revision/**. They include directional elasticities for 500 stands, the fixed-AGB diameter elasticities for all 100 matched designs and an archived finite-difference check, and the height–diameter screen with its re-fitted pathway contrasts. [Inputs, equations, expected counts and limits](docs/REVISED_STRUCTURAL_ANALYSES.md).

The package replays the four native finite-difference checks from archived inputs and linear powers; it does not run the native MIMICS-I executable. The [release history](CHANGELOG.md) distinguishes this package from the version associated with the EarthArXiv preprint.

## Change the crown thickness

Install the CPU dependencies and give the crown thickness in metres. The command prints linear σ⁰ and its derivatives for seven scattering paths and their total in HH, HV, VH and VV.

```sh
python -m pip install -r environment/crown-cpu.txt
python -B tools/crown_height.py --stand stand_025 --height-m 12
python -B tools/crown_height.py --check
```

The check uses the published Fig. 7 crown-pathway comparisons and finite differences at two new thicknesses. [Model, input files and Python API](docs/CROWN_HEIGHT.md)

## Draw the figures

For Figures 1–7, A1, B1 and C1, install the plotting packages and use Matplotlib's bundled fonts.

```sh
python -m pip install -r environment/render-supported.txt
python -I -B review.py figures --portable-fonts
```

The figures are saved in `outputs/figures_portable/`. Fig. 1 is an SVG. The other figures are saved as PNG, PDF and SVG. Fig. 6 draws the archived fits here. Its [full refit](FIGURE6.md) recalculates the curves and bootstrap intervals from the six bundled CSVs.

| Figure | Source |
|---|---|
| 1, A1 | Author schematics. Fig. 1 is exported as SVG. |
| 2 | Archived backscatter trends and binned pathway contributions |
| 3 | Binned stand elasticities |
| 4 | [100 matched-AGB stand inputs](paper/figures/fig04/matched_agb_100_inputs.csv) and 300 archived derivative records |
| 5 | Paired wet and dry simulations and archived bootstrap bands |
| 6 | Relative backscatter and bootstrap contrasts for the two matching configurations |
| 7 | Archived comparisons for the six panels. The crown-height command recomputes the DC, TG and GT results in panel e. |
| B1 | Paired ablation responses and archived curves for 500 stands |
| C1 | Fixed-AGB directional diameter elasticities from the archived Fig. 4 inputs and derivatives |

For the original layout in `outputs/figures/`, use the original drawing environment with Times New Roman and a licensed standalone Cambria Math font. Set `CAMBRIA_MATH_FONT` to that font file if Matplotlib cannot find it. The strict command draws Figs. 1–5, 7, A1, B1 and C1.

```sh
python -m pip install -r environment/render.lock
python -I -B review.py figures
```

## Stand inputs and optional fits

```sh
python -B tools/reproduce.py stands --out outputs/design
python -B tools/reproduce.py forward-inputs --stand stand_025 --out outputs/example
```

These commands rebuild the sampled design and write the mapped parameters for one stand. For the Fig. 5 LOWESS curves and their 1,000 stand bootstrap samples, run

```sh
python -m pip install -r environment/fig06-supported.txt
python -B tools/reproduce.py figure5-refit --out outputs/fit5
```

The refitted curves and their comparison with the archive are in `outputs/fit5/fig05_refit/`. Figs. 5 and 6 use the same statistical dependencies. [Model versions and package contents](SCOPE.md)

## Repository layout

`analysis/` holds the calculations, `tools/` the command-line tools, and `data/` the archived analysis inputs. Generated files go under `outputs/`. Run `python -B tools/reproduce.py --help` to list the individual commands.

AI tools assisted with maintenance of this repository, including documentation edits, code changes and reproduction checks.

## License

See [LICENSE](LICENSE) for the original code. That license does not apply to data, archived simulation outputs, third-party software or fonts.
