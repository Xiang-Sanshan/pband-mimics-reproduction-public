# Vary crown thickness

The four cases in `data/crown_height/` contain the fixed optical properties of stands 025, 147, 251 and 464 from Fig. 7. The model evaluates new linear backscatter at the crown thickness you specify and differentiates that calculation with a CPU, double-precision JAX JVP. It returns seven paths and their total in HH, HV, VH and VV.

```sh
python -m pip install -r environment/crown-cpu.txt
python -B tools/crown_height.py --stand stand_025
python -B tools/crown_height.py --stand stand_025 --height-m 12
python -B tools/crown_height.py --check
```

The first two calculations write CSV to standard output. The columns give the reference and requested thicknesses in metres, path, polarization, linear σ⁰, derivative per metre and derivative per unit of relative change. To save the second result, append `> stand025_12m.csv` to the command.

For stand 025, total HH σ⁰ is 0.07007507 at the reference thickness (10.29 m) and 0.06828739 at 12 m. The corresponding slopes are −0.00103991 and −0.00104909 per metre.

## Python API

```python
from analysis.crown_height import PATHS, POLS, forward, forward_jvp, load_case

case = load_case("stand_025")
power, per_metre, per_eta = forward_jvp(case, height_m=12.0)
print(power[PATHS.index("TOTAL"), POLS.index("HH")])
power_at_11m = forward(case, height_m=11.0)
```

Here H₀ is the reference thickness stored for the stand and H = H₀(1 + η). At any requested H, the derivative with respect to η is H₀ times the derivative per metre. H₀ stays fixed when the requested height changes. Each call holds the particle sizes, material properties, number densities, trunk layer, ground and incidence angle fixed. A thickness change therefore changes the propagation distance and the depth over which scattering is integrated. It does not preserve AGB or leaf area per unit ground area.

## Layer calculation

The study used MIMICS-I 1.5a at 0.43 GHz and 35° incidence. In these cases the trunk uses one diameter and clear-bole length per stand (PDF_S = 0). The trunk, branches 1–4, broad leaves and needles use the supplied-density dielectric model. The soil dielectric is model-computed. The JSON files provide the numerical optical properties after these choices have been applied.

For each layer and direction the transfer matrix over vertical distance z is exp(−zK/μ), where K is the 4 × 4 Stokes extinction generator per metre and μ is the cosine of incidence. Each scattering integral propagates to and from a depth in the layer. The implementation integrates the matrix product with Gauss–Legendre quadrature and multiplies by the ground-reflection or ground-backscatter matrix where the path requires it. The polarization projection uses the stored value of π. The seven linear powers are added to obtain the total. The default order is 16; `--nodes 8` and `--nodes 32` allow a convergence check at a new thickness.

| JSON input | Meaning |
|---|---|
| `reference_height_m`, `trunk_height_m`, `incidence_cosine`, `projection_pi` | Reference vertical crown thickness H₀, fixed trunk/clear-bole layer thickness, μ and the study's numerical π |
| `crown_{up,down}_extinction_per_m`, `trunk_{up,down}_extinction_per_m` | Four real extinction generators obtained from the production source modes as Q diag(λ) Q⁻¹ |
| `crown_scattering` | Four density-weighted 4 × 4 matrices in production slice order, used for GCG, CG, GC and DC respectively |
| `trunk_scattering` | Two density-weighted 4 × 4 matrices in slice order, used for GT and TG |
| `ground_reflection`, `ground_backscatter` | Mirror-reflection and direct ground backscatter matrices in the same polarization basis |

Output labels follow the paper. Production path slot 2 (internally CG) maps to paper GC and slot 3 (internally GC) maps to paper CG. HH, HV, VH and VV use receiver row and transmitter column in the V,H intensity block. To supply another set of fixed operators, follow the shape and unit conventions in [stand 025](../data/crown_height/stand_025.json) and pass its JSON path to `load_case` or `--case`. Building those operators from arbitrary tree dimensions requires a separate scattering model.

## Numerical checks

`--check` compares 36 reference-height results with the [Fig. 7e table](../paper/figures/fig07/crown_pathway_pairs_36.csv) for DC, TG and GT in HH, HV and VV. It checks the archived baseline powers and the original AD and 140-digit reference slopes in the η coordinate. Each slope uses the archived row's `jvp_limit`. It also reports the difference from the native finite-step estimate, using the archived realized endpoints and path scale. Those native comparisons retain their original finite-step status.

At 0.8H₀ and 1.2H₀ the check compares all seven paths and the total against new centered differences at H ± 10⁻⁴H₀ (256 outputs across the four stands), and compares 16- and 32-node quadrature. All differences use linear power. These calculations test crown thickness at fixed optics. The other physical derivatives in Figs. 3–5 and 7 are provided as archived study results.
