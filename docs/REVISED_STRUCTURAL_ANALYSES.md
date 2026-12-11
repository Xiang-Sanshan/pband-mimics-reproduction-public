# Revised structural analyses

Run from the package root with Python 3.12 or newer:

```sh
python -I -S -B review.py revision
```

No extra dependencies are needed for the CSVs. The default quick-look command also performs these calculations and links them from the generated reviewer index. To draw the new Figure C1 alongside the other figures, install `environment/render-supported.txt` and run `python -I -B review.py figures --portable-fonts`. That command draws C1 as PNG, PDF and SVG.

| Analysis | Included inputs | Output |
|---|---|---|
| Local structural directions | `data/analysis/fig03_stand_elasticities.csv.gz` | `directional_elasticities.csv`, `directional_counts.csv` |
| Diameter response at fixed AGB | `paper/figures/fig04/elasticities.csv`, `data/analysis/figc1_reference_status.csv` | `fixed_agb_elasticities.csv`, `fixed_agb_counts.csv`, optional Figure C1 |
| Native finite-difference replay | `data/analysis/figc1_native_endpoints.json` and the Fig. 4 elasticities | `fixed_agb_native_fd.csv` |
| Height–diameter screen | `data/analysis/fig02_pband_responses.csv`, `data/stands500/stand_inputs.csv`, `paper/figures/fig04/matched_agb_100_inputs.csv`, Fig. 4 backscatter | `screen_membership.csv`, `screen_path_contrasts.csv`, `screen_endpoint_support.csv`, `screen_matched_ranges.csv` |

## Local structural directions

At constant live crown ratio, the two layer heights increase proportionally. For the illustrative self-thinning direction, the log slopes for trunk diameter, stem density and both layer heights are 1, −1.605 and 2/3, respectively. Each directional elasticity is the sum of the archived partial elasticities weighted by those log slopes. These are prescribed model perturbations, not fitted trajectories or fixed-AGB changes. The coefficients follow [Reineke (1933)](https://research.fs.usda.gov/download/treesearch/60134.pdf) and [Niklas and Spatz (2004)](https://doi.org/10.1073/pnas.0405857101).

For joint height growth, direct crown HH increases in all 500 stands; both trunk–ground returns weaken in 199. Total HH, HV and VV increase in 291, 500 and 500 stands. The illustrative thinning direction gives corresponding counts of 275, 447 and 466.

## Diameter response at fixed AGB

With layer heights, material densities and crown inputs unchanged, holding stem density times trunk diameter squared constant keeps modeled dry AGB fixed. The diameter elasticity along this direction is its independent elasticity minus twice the independent density elasticity. All 100 matched designs contribute to the figure. The separate historical reference-status field is preserved; nine records from three designs are marked `FAIL_PRESERVED`. The new native comparison covers four designs, not all 100. HH sign reversals relative to the diameter partial occur in 9, 14, 6 and 0 of the 25 designs at the four AGB targets. The compensated response is negative in 68 HH, 86 HV and 65 VV cases out of 100 per polarization.

The four native comparisons use opposite perturbations of ±0.0025 in log diameter and ∓0.005 in log density. The included three sets of geometry/powers per design come from the recorded output-instrumented MIMICS-I study build. The replay divides the difference in log linear power by the realized log-diameter span and checks mass-proxy drift after native input rounding. All 12 archived secants agree in sign with AD; the maximum absolute difference is approximately 0.000188, and the maximum relative difference is 0.189%. Native underflow warnings for these runs are retained in the receipt. The replay does not launch the solver; it contains no third-party model source, exact executable or complete input decks.

## Height–diameter screen

Whole-tree height is the sum of trunk-layer height and crown thickness. Model cylinder diameter is used as a proxy for DBH. The comparison uses the pantropical relation and residual standard error (5.479 m) from [Feldpausch et al. (2012), Table 3](https://doi.org/10.5194/bg-9-3381-2012). The one-residual-standard-error screen retains 387/500 reference stands and all 100 matched designs. The twice-error screen retains all 500 reference stands. This checks one relationship, not the joint distribution of forest structure in any observed population.

The seven archived path powers are converted from dB to linear units. Both endpoints use local linear intercepts with tricube weights based on AGB and a common 0.25 span; 0.20 and 0.30 are included as sensitivity cases. The summed path powers give the total used for the contrast. With the one-error screen, the fitted total changes between 300 and 430 Mg·ha⁻¹ are −0.01319, +0.00502 and +0.01790 in HH, HV and VV. The unscreened fits at span 0.25 also reproduce all 24 Fig. 2 path and total differences. The matched-design spreads use archived native total dB, not AD primal outputs.
