# Package contents and model versions

The repository contains the authors' analysis and plotting code, stand parameters, selected simulation outputs, and the archived numerical summary for Fig. 6. File names and SHA-256 values are in [the inventory](REVIEW_MANIFEST.json). The forward-input templates describe the stand parameters and their mapping to the models.

| External component | Version used and where to find it |
|---|---|
| MIMICS-I | Version 1.5a, March 1993, Fortran 77. The upstream record lists `mimics15a.zip` (461,288 bytes, MD5 `4dcfa114c28ffe6ba05f1676512043e7`). A file in the local data directory contains CC0 1.0 text. Its scope for the full model and decks is unconfirmed. [IEEE GRSS record 466, DOI 10.21982/M8KW2D](https://tools.grss-ieee.org/rscl1/coderecord.php?id=466) |
| PolSARproSim+ | NASA/JPL commit `25bcbdaef88a07778499e58a6ef601af92ed360d`. The local `LICENSE.txt` contains Caltech's conditional source and binary redistribution terms and an Apache-2.0 reference. The study used two modified builds. Their identifiers are in [cross_model.json](forward/cross_model.json). The upstream build uses a C toolchain, Meson/Make and libxml2. [Pinned upstream source](https://github.com/nasa-jpl/PolSARproSimPlus/tree/25bcbdaef88a07778499e58a6ef601af92ed360d) |
| Python packages and fonts | Install the packages listed in `environment/`. The publication renderers use Times New Roman and Cambria Math from the reader's system. |

Third-party source code, solver binaries, complete input decks, and scene files are not included. The six study-generated Figure 6 CSVs are included; the linked simulators are not needed to refit them. See section 3.5 of the manuscript for the full figure. [Figure 6](FIGURE6.md)
