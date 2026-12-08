# PolSARproSim+ matching used in Figure 6

Both configurations compare the same 500 simulated stands at P band and a 35° incidence angle. The horizontal axis is the reference MIMICS-I stand AGB including needles, not the AGB of the PolSARproSim+ scene.

## Partial match

The PolSARproSim+ trunk shape keeps the native vertical reference axis and its curvature. Branch orders 1–4 are adjusted to match the reference branch fraction of woody mass and the distribution of that mass across orders. That matches relative allocation, not absolute trunk and branch mass per unit area. The archived scene-to-reference AGB ratio has a median of 0.614.

## Structure and mass match

The trunk is represented by a ground-anchored straight cylinder of the reference radius and clear-bole length, with inclination drawn from the reference cos⁸ distribution. The canopy layer remains vertical independently of trunk tilt. Branch orders 1–4 are assigned the reference absolute mass per area rather than rescaled to the native trunk mass; balanced rounding across trees limits the scene-level count error to less than one branch per order. Foliage retains the native thin-sheet scattering representation while matching equivalent area, thickness, volume, LAI and physical count with isotropic orientation. The verified complex material permittivities are unchanged. The median scene-to-reference AGB ratio is 1.000.

See [build identifiers and matching tolerances](forward/cross_model.json) and [the archived-data refit](FIGURE6.md). This is a description of the experimental changes, not a source patch or a recipe for rebuilding either solver.
