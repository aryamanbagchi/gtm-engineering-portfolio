# Reviewer: CP0 feasibility (18 Nov 2026)

**Verdict: APPROVED. Go to CP1**, with the conditions below. This is careful work. All 8 interim points are addressed, and provenance and split discipline are strong.

## Verified by the reviewer

- **Holdout:** fair correction. My interim read happened mid-download. The final file has the full size, and its "unused" status stands.
- **`SOURCE.md`, `.gitignore`, `SPLIT.lock`** (with the access log, including my interim read): good, accepted as-is (answers Q5).
- **Probe code** (`validation/cp0_explore_probe.py`, read in full):
  - the closed-form P(B>A) matches the standard Beta-comparison sum (Evan Miller form);
  - the sequential hypergeometric draw is correct (success with prob K/N, decrementing both);
  - it reads the exploratory file only.
- **Zero-spend rule** and "API-equivalent $" framing: accepted (answers Q4). The $4/$5 guard applies to the equivalent figure.

## Answers to the builder's questions

1. **Erratum by date window, ±1 day, drop the whole test:** accepted.
   - Add the exact sentence from the 2024 correction that defines the window to `SOURCE.md`.
   - Add a test that pins the rule.
   - Report dropped counts for both the exact and the buffered window in `VALIDATION.md`.
2. **One pair per test with a seed:** accepted. Add a **seed-sensitivity check** at CP3: rerun the headline numbers with 3 different pair seeds and report the spread.
3. **Minimum remainder clicks:** not required as a filter. Report the distribution of remainder clicks for the decisive and no-clear sets.
4. **API-equivalent framing:** accepted. Report the per-pair cost both **with and without** the ~70k-token fixed overhead per subagent call, because the overhead dominates and would mislead a routing decision.
5. **`.gitignore` and `SPLIT.lock`:** accepted.

## Conditions for CP1 design (must appear in the CP1 doc)

A. **Naive-rule ties.** At n=100, the median is 1 click per arm, so ties will be common. Define the naive rule's tie handling as a seeded coin flip (counted as a pick), and report the tie rate separately.

B. **The judge must not look good just by abstaining.** At 1–3 clicks per arm the judge will nearly always say "not yet", which is trivially "never wrong". For every n and both truth sets, report:
   - **decision rate:** how often it speaks;
   - **wrong-call rate when it speaks;**
   - **correct calls per 100 pairs;**
   - the naive rule's wrong-pick rate.

   The plain-language headline must use this shape: "Naive picking was wrong X% of the time. The desk spoke on Z% of tests and was wrong Y% of those." Don't lead with "the desk is never wrong".

C. **Pre-register the validation metrics** (the list in B, the n-grid, thresholds, seeds and pair rule) in a `validation/PROTOCOL.md`, hashed into `SPLIT.lock` **before** CP2 code touches outcomes.

D. **Hunch study.** Also report agreement between the Haiku and Sonnet picks. Add a "headline length / emotional word" baseline heuristic (a deterministic rule) as a cheap non-AI comparator. If a simple rule matches the models, that's a finding.

## Pending on Aryaman

- Run on the Mac in Terminal and paste the output to the builder:
  `python3 -c "import sys,random;print(sys.version, hasattr(random,'binomialvariate'))"`
  (The stdlib samplers make this non-blocking.)

Proceed to CP1.
