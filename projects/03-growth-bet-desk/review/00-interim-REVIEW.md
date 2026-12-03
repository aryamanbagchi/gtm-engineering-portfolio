# Reviewer notes: Phase 0, interim (18 Nov 2026)

**Status: in progress. Not a CP0 sign-off.** The data is downloaded. There's no `review/00-feasibility.md`, no code, no `SOURCE.md`, no `.gitignore` yet.

## What I checked (read-only)

| File | Rows (packages) | Tests | Median CTR (IQR) | Note |
|---|---|---|---|---|
| exploratory | 22,666 | 4,873 | 1.25% (0.75–2.03%) | complete |
| confirmatory | 105,551 | 22,743 | 1.26% (0.75–2.05%) | complete |
| holdout | 11,262 | 3,238 | 1.38% | **truncated: the file ends mid-row** |

- The split is by the archive authors: 15% exploratory, 70% confirmatory, 15% holdout (per `02.2021-create-research.samples.py`).
- Median impressions per package: about 3,100 (p10 about 2,100). So a typical arm has only **about 40 clicks**.
- Exploratory has 20,543 within-test pairs with the **same image and a different headline**.
- The median CTR of about 1.25% sits in the same range as B2B reply rates (1–5%). That's good for relevance, and worth saying in the README.

## Must fix before CP0

1. **Holdout file is truncated** (5.7 MB, last line cut off mid-text). Decision: **don't use the holdout at all.** Use exploratory for development and confirmatory for the single frozen final run. Record that in `SOURCE.md`, and either re-download the holdout with a size check or mark it "incomplete, unused".
2. **No erratum flag in the columns.** Find the 2024 randomization-bug erratum and its list of affected tests (from the paper page or OSF). Implement the exclusion from that list and report how many tests are dropped. Don't treat this as optional.
3. **Add `SOURCE.md`** (URL, download date, licence, citation, file sizes and SHA-256) and a project `.gitignore` covering `data/` and `workspace/`. There's no root git repo or root `.gitignore`.
4. **Python version on the Mac.** Check it there. The sandbox shell shows 3.10, which has no `random.binomialvariate`. Plan the stdlib sampler either way.

## Design correction (the prompt had a flaw; reviewer's fault)

5. **The truth sample and the test sample must not overlap.** With about 3,100 impressions per arm, the `n = 3000` grid point *is* the full data, so the judge would be graded against itself. Smaller n drawn from the same clicks also leaks.
   **Fix:** for each arm, draw the "founder-size" sample **without replacement** (hypergeometric split of clicks between the sample and the remainder), and compute truth **only from the remainder**.
   **Grid:** n ∈ {100, 300, 1000}. Drop 3000. Require the remainder to have at least 1,500 impressions per arm.
6. **Selection bias in the "decisive truth" set.** With about 40 clicks per arm, only large true gaps will reach P ≥ 0.99, and that flatters the naive picker. Report:
   - the size of the decisive set and of the no-clear-truth set;
   - results on both sets;
   - a sensitivity run at a 0.95 truth threshold.

   Say this plainly in `VALIDATION.md`.
7. **Frame sizes by event count, not impressions.** For example, "n=1000 ≈ 12 clicks per arm ≈ a 300-email test at 4% reply". That's what makes the finding mean something to a B2B founder.
8. **Hunch study:** use only same-image, different-headline pairs. Don't use the archive's own `winner`/`significance` columns as truth; at most, cross-check them and report agreement.

## Questions for the builder

- Where exactly was the archive downloaded from, and what's the licence? (Needed before any study is published.)
- Did the confirmatory split get opened beyond counting rows? From now on it should only be touched by the single final run. Note this in `validation/SPLIT.lock`.

Proceed to finish Phase 0 and write `review/00-feasibility.md` covering the points above.
