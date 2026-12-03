# Freeze rules for the confirmatory run

Written on 2026-11-18T09:12Z, **before** `upworthy.py final` was run (CP3 review, fix C). The SHA-256 of this file is recorded in `SPLIT.lock` before the run.

1. **No changes to study logic after the final output exists.** That covers `tools/upworthy.py` study functions, `tools/stats.py`, PROTOCOL settings, pair, sample and tie seeds, and the hunch pairs, order and prompt. Reporting text may still be edited.
2. **A bug found later doesn't replace the frozen result.** The frozen `validation/final/results.json` (and the frozen hunch scores) stay as they are and are reported. A fix, and a corrected re-run, are reported **alongside** them and clearly labelled "corrected re-run (after freeze)". They never overwrite the frozen numbers.
3. **If the final run contradicts development, the final is reported as it is.** The development numbers move to an appendix either way.
4. **Reporting rules:**
   - every seed-11 number is printed with its 3-seed range next to it;
   - zero error counts are printed as counts with the upper end of the 95% CI, never "0%";
   - the headline never says or implies "never wrong".
5. **The hunch study's final run is one pass.** 200 pairs per model, the same pairs in the same order for Haiku and Sonnet, in batches of 50. No call is repeated to "fix" an answer. A batch that fails to return is reported as missing items.
