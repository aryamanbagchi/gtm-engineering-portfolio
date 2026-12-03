# Reviewer: CP3 development results (18 Nov 2026)

**Verdict: GO for the single confirmatory run**, after the small pre-run fixes below. The development work is honest and reproducible, and the Amendment 2 discipline was followed exactly.

## Verified by the reviewer

- **Hashes:** `PROTOCOL.md` SHA-256 = `81f6e8a0…6f14` = `SPLIT.lock` amendment 2; `hunch_prompt.txt` = `5a8907b9…0ef3` as registered.
- **Q1:** `upworthy.headline()` uses exactly the Amendment 2 symbols: X = naive wrong on decisive pairs; Z_dec = judge decision rate on decisive pairs; Y = wrong on the judge's verdicts among decisive pairs; U = declares on no-clear pairs.
- **Q2:** the dev JSON's primary rows match the `VALIDATION.md` tables (decisive 380/367/285; verdicts 23/40/81; naive wrong 36.8/25.3/20.0%). The seed spreads match too.
- **Q3:** `dev-prompt.txt` is the registered prompt with only `{ITEMS}` filled in. Items contain headlines only; no truth or IDs leak. The answers are saved verbatim.
- **Erratum:** 1,057/1,050 dropped, 3,816 kept, 0 bad packages.
- **Tool use:** subagent token totals (about 75–77k against a probe of about 71k) leave about 4–6k tokens of work per 50 items. That's consistent with answering without tool use. Record this inference in `VALIDATION.md` as the evidence that no tools were used, since the harness can't prove it.

## Answers to the builder's questions

1. **n = 100, wrong on 3 of 23:** keep it in the headline table, as written. It's a strong argument *for* the decidability refusal.
2. **U as an upper bound:** accepted. Report U next to its 0.95-sensitivity value (8.3% at n = 1000) in the plain-language section.
3. **Seed:** keep seed 11 (registered), but always print the 3-seed range **next to it**. This matters: naive-wrong at n = 1000 for seed 11 (20%) is the **top** of its range (13–20%), which flatters the story. A reader must see "20% (13–20% across seeds)".
4. **Hunch final:** 200 pairs per model, same pairs and order for both, as registered. Accepted.
5. **Haiku vs Sonnet:** no change. Report whatever the final shows.

## Required before the confirmatory run (cosmetic or reporting only; no method change)

A. **Headline grammar and zero counts.**
   - Pluralize correctly ("about 1 click").
   - When Y has 0 errors, print counts and the upper CI ("wrong on 0 of 81 verdicts; 95% CI up to 4.5%"), not "0%". That keeps the banned "never wrong" impression out.
   - Apply the same rule in `VALIDATION.md` §1: replace "right every time so far" with the counted form.

B. **Add a "per 100 tests" picture** to §1, built from the existing metrics (no new analysis). At about 10 clicks per arm, out of 100 tests with a known winner:
   - naive: about 80 right, 20 wrong, 0 abstain;
   - desk: about 28 right, 0 wrong, 72 "not yet".

   Then one sentence: the desk trades decisions for reliability; it's worth it when acting on a wrong winner is costly, and the decidability check exists so fewer tests end in "not yet". This is the founder-facing truth, and it pre-empts "the naive rule gets more right answers".

C. **Freeze rules for the final run** (write them in `VALIDATION.md` before running):
   - no code changes to study logic after the final output is produced;
   - if a bug is found afterwards, the frozen result stays and is reported, with the fix and a corrected re-run reported **alongside** it, labelled as such;
   - if the final contradicts development, report the final as-is. Development numbers move to the appendix either way.

## Go

After A–C, run `upworthy.py final` once (fake-winner on the confirmatory split, then the 200-pair hunch study per model). Freeze, hash, update `SPLIT.lock`, finish `VALIDATION.md`, and write `review/03-validation-final.md`. Then stop for review before CP4.
