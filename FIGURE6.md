# Figure 6

**Manuscript figure.** See the complete six-panel figure in section 3.5 of the manuscript. The archived checks below do not depend on a specific Word image export.

**Numerical summary.** Open the [archived endpoint plot](archive/Fig6_receipt_summary.svg), or run `python -I -S -B review.py` to redraw it from the [saved fit results](docs/validation/fig06_final32.json). The SVG and two CSVs are saved in `outputs/reviewer/fig6/`. They contain the nine changes from 300 to 430 Mg ha⁻¹ in panels d–f, their within-model 95% bootstrap intervals, and the curve RMSEs from panels a–c.

| Polarization | Partial-match RMSE (dB) | Structure and mass match RMSE (dB) |
|---|---:|---:|
| HH | 1.339 | 0.443 |
| HV | 1.019 | 0.592 |
| VV | 3.918 | 1.172 |

For HH, the fitted change was −0.605 dB [−0.865, −0.217] for MIMICS-I, +0.117 dB [−0.293, +0.682] for the partial match and −0.224 dB [−0.642, +0.357] for the structure and mass match. The two comparisons use the same MIMICS-I curve. The saved summary gives the RMSE over the 405-point grid (60–464 Mg ha⁻¹) but does not contain the individual curve values.

**Full refit.** The six study-generated inputs are included for the two matching configurations. The [configuration](paper/figures/fig06/refit_config.json) records their roles and SHA-256 hashes. Run the commands below from the repository root.

```sh
python -m pip install -r environment/fig06-supported.txt
python -B tools/reproduce.py figure6 --fig6-mode refit --out outputs/crossmodel
```

The supported versions were tested with Python 3.13 on Windows. The original numerical and rendering versions remain in `environment/fig06.lock` and `environment/render.lock`. The command uses the bundled configuration by default. Pass `--fig6-config PATH` only to use another copy of the input configuration.

The refit uses all 500 stands in each model and polarization. It fits relative power and recalculates the intervals from 300 within-series stand resamples. There are 112 reference stands between 300 and 430 Mg ha⁻¹ and nine above 430. Results and a six-panel replot are saved in `outputs/crossmodel/fig06/`. This command reads archived simulation outputs and does not run a forward model.
