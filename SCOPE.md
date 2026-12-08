# Package contents and model versions

The repository contains the authors' analysis and plotting code, stand parameters, selected simulation outputs, four sets of fixed optical properties, and the six statistical inputs to Fig. 6. File names and SHA-256 values are in [the inventory](REVIEW_MANIFEST.json). The forward-input templates describe the stand parameters and their mapping to the models.

The [crown-height calculation](docs/CROWN_HEIGHT.md) recomputes seven paths and their total at a new crown thickness in four stands. Its inputs are fixed, aggregated scattering and extinction matrices plus the two ground operators. The remaining physical derivatives in Figs. 3–5 and 7 are archived results. Rebuilding optical properties from new particle dimensions, regenerating finite scenes, and AGB inversion require additional models. Fig. 6 fits the archived backscatter of the two simulators.

| External component | Version used and where to find it |
|---|---|
| MIMICS-I | Version 1.5a, March 1993, Fortran 77. The upstream record lists `mimics15a.zip` (461,288 bytes, MD5 `4dcfa114c28ffe6ba05f1676512043e7`). A file in the local data directory contains CC0 1.0 text. Its scope for the full model and decks is unconfirmed. [IEEE GRSS record 466, DOI 10.21982/M8KW2D](https://tools.grss-ieee.org/rscl1/coderecord.php?id=466) |
| PolSARproSim+ | NASA/JPL commit `25bcbdaef88a07778499e58a6ef601af92ed360d`. The local `LICENSE.txt` contains Caltech's conditional source and binary redistribution terms and an Apache-2.0 reference. The study used two modified builds. See [the two matching protocols](POLSARPROSIM_CHANGES.md) and [build identifiers](forward/cross_model.json). The upstream build uses a C toolchain, Meson/Make and libxml2. [Pinned upstream source](https://github.com/nasa-jpl/PolSARproSimPlus/tree/25bcbdaef88a07778499e58a6ef601af92ed360d) |
| Python packages and fonts | Install the packages listed in `environment/`. The publication renderers use Times New Roman and Cambria Math from the reader's system. |

Third-party source code, solver binaries, complete input decks, and scene files are not included. The six study-generated Figure 6 CSVs are included; the linked simulators are not needed to refit them. See section 3.5 of the manuscript for the full figure. [Figure 6](FIGURE6.md)

For Fig. 4, the [stand parameter table](paper/figures/fig04/matched_agb_100_inputs.csv) is keyed by the same stand IDs as the archived derivative table (four target AGBs, 25 stands each). It gives the numeric stem, crown, branch and foliage settings used for the plotted stands. Total height and live crown ratio are calculated from the clear-bole height and crown thickness. Geometry-card hashes were verified for 83 stands. The remaining 17 use the recorded inputs from the executed cases. All 100 stand IDs, diameters and stem densities match the plotted derivative records.
