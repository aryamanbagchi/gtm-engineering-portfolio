# Source: Upworthy Research Archive

- **What:** headline A/B tests run by Upworthy.com, Jan 2013 – Apr 2015 (32,487 tests in the full archive).
- **Where from:** Open Science Framework project https://osf.io/jd64p/ (folder `upworthy-archive-datasets/`), via `https://osf.io/download/<id>/`. Archive documentation: https://upworthy.natematias.com/about-the-archive
- **Downloaded:** 18 Nov 2026 (IST), with curl from the Mac's connected folder.
- **Licence:** CC BY 4.0, as stated on the archive's documentation page. The licence field on the OSF project itself has not been checked separately.
- **Citation:** Matias, J. N., Munger, K., Aubin Le Quere, M., & Ebersole, C. (2021). The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media. *Scientific Data* 8, 195. https://doi.org/10.1038/s41597-021-00934-7
- **Correction:** Author Correction (2024), *Scientific Data* 11, 765. https://doi.org/10.1038/s41597-024-03600-w

## Files

| File | OSF id | Bytes | SHA-256 | Use |
|---|---|---|---|---|
| upworthy-archive-exploratory-packages-03.12.2020.csv | 3vqmp | 14,260,949 | 8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce | development (all tuning) |
| upworthy-archive-confirmatory-packages-03.12.2020.csv | vy8mj | 66,517,697 | b2a88288c88f2b67d40413c9bdbebe79a1c0b5d9a9354180549f59f3bfff685f | the single frozen final run only |
| upworthy-archive-holdout-packages-03.12.2020.csv | ynf3k | 14,174,776 | 93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea | **unused** (see below) |
| 02.2021-create-research.samples.py | 8g6hd | 9,169 | 49bfd05a2e20817acd0d45855a53a3dc03bfa6cc1b390ae9ba51734727923bab | reference: how the authors made the splits |

Sizes match the OSF API listing. The sampling script's SHA-256 matches OSF's published hash in full. For the three CSVs, the first 16 hex characters were compared against OSF's listing, and all matched.

**Holdout:** the reviewer's interim check saw this file at 5.7 MB, cut off mid-row, because it was read while the download was still running. The finished file has the full OSF size and ends with a newline. By the reviewer's decision it is **not used** in any study.

## Randomization erratum (2024)

- The 2024 Author Correction (https://doi.org/10.1038/s41597-024-03600-w) defines the window in these words: researchers doing causal analysis should "omit all experiments from June 25, 2013 through the end of January 10, 2014". About 7,004 tests (22%) may be affected.
- The correction and the archive site say a flag column (`problem`, also documented as `randomization_imbalace_risk`) was added. **The public OSF files above don't contain it**; their header was checked. No per-test list is published.
- **Exclusion used here:** drop a whole test if any of its packages has `created_at` from 2013-06-24 to 2014-01-11 inclusive. That's the official window plus one day on each side, because `created_at`'s timezone is unknown.
- In the exploratory file this drops 1,057 of 4,873 tests (1,050 under the exact window). No test straddles the window edge.
