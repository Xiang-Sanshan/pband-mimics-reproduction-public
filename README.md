# P-band forest backscatter: MIMICS-I reproduction

Version 3.2.1 reproduces the manuscript figures and tables from 500 simulated stands. It also computes P-band backscatter and its crown-thickness derivative for four stands with fixed optical properties. To build the tables and the quick-look figures, run this command from the repository root with Python 3.12 or later.

```sh
python -I -S -B review.py
```

Open `outputs/reviewer/index.html`. The tables are in `outputs/reviewer/tables/`. The command builds Fig. 1 and Tables 1, 2 and B1. It also draws the Fig. 6 endpoint estimates and reports the curve RMSEs. It runs offline with the Python standard library.

For the cross-model comparison, see the [archived endpoint plot](archive/Fig6_receipt_summary.svg) or [refit and redraw Fig. 6](FIGURE6.md) using the six included CSVs.

## Change the crown thickness

Install the CPU dependencies and give the crown thickness in metres. The command prints linear σ⁰ and its derivatives for seven scattering paths and their total in HH, HV, VH and VV.

```sh
python -m pip install -r environment/crown-cpu.txt
python -B tools/crown_height.py --stand stand_025 --height-m 12
python -B tools/crown_height.py --check
```

The check uses the published Fig. 7 crown-pathway comparisons and finite differences at two new thicknesses. [Model, input files and Python API](docs/CROWN_HEIGHT.md)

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
| 4 | [100 matched-AGB stand inputs](paper/figures/fig04/matched_agb_100_inputs.csv) and 300 archived derivative records |
| 5 | Paired wet and dry simulations and archived bootstrap bands |
| 7 | Archived comparisons for the six panels. The crown-height command recomputes the DC, TG and GT results in panel e. |
| B1 | Paired ablation responses and archived curves for 500 stands |

To redraw Fig. 4 using the fonts supplied with Matplotlib, run the following commands. The PNG, PDF and SVG are saved in `outputs/fig4/fig04_portable/`. For the numerical results alone, use `--no-render` in place of `--portable-fonts`.

```sh
python -m pip install -r environment/fig06-supported.txt
python -B tools/reproduce.py figure4 --portable-fonts --out outputs/fig4
```

The full figure command uses the archived layout and original rendering environment. Figs. 2–5, 7, A1 and B1 are exported as PNG, PDF and SVG. The quick check needs no fonts. Some figure renderers require an existing, separately licensed Cambria Math font file; if you have one, point `CAMBRIA_MATH_FONT` to it. The release does not provide fonts or convert font files during the quick check.

## Stand inputs and optional fits

```sh
python -B tools/reproduce.py stands --out outputs/design
python -B tools/reproduce.py forward-inputs --stand stand_025 --out outputs/example
```

These commands rebuild the sampled design and write the mapped parameters for one stand. To refit Fig. 5, install `environment/fig06.lock` in the same way as the render dependencies, then run `python -B tools/reproduce.py figure5-refit --out outputs/fit5`. These commands do not run the study solvers. [Model versions and package contents](SCOPE.md)

## Repository layout

`analysis/` holds the calculations, `tools/` the command-line tools, and `data/` the archived analysis inputs. Generated files go under `outputs/`. Run `python -B tools/reproduce.py --help` to list the individual commands.

## License

See [LICENSE](LICENSE) for the original code. That license does not apply to data, archived simulation outputs, third-party software or fonts.
