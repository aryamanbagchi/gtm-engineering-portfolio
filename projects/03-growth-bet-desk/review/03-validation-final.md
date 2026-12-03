# CP3 (part 2): Confirmatory run, frozen. STOP before CP4.

**Date:** 18 Nov 2026 · **Responds to:** `review/03-validation-dev-REVIEW.md` (fixes A–C, the seed-range rule, the tool-use inference).

## Pre-run fixes (done before `upworthy.py final`)

| Fix | What | Where |
|---|---|---|
| A | The headline pluralizes ("about 1 click"). A zero error count prints as "wrong on 0 of N verdicts (95% CI up to X%)", never "0%". The **3-seed range is printed next to every seed-11 number** in the headline. `VALIDATION.md` no longer says "right every time" | `upworthy.headline()`; tests `test_zero_error_wording_and_plural`, `test_headline_denominators_match` |
| B | "Per 100 decisive tests" (right / wrong / not yet, for naive and the desk), built from existing metrics only. It's in the results JSON (`per_100_decisive_tests`) and `VALIDATION.md` §1 | `upworthy.per_100()` |
| — | U at the 0.95 truth threshold is carried next to U (`judge_declares_no_clear_at_truth095`) | `run_study` |
| C | Freeze rules written to `validation/FREEZE_RULES.md` and hashed into `SPLIT.lock` (`fd30a608…8712`) **before** the run | `SPLIT.lock` → `freeze_rules` |
| — | Batches of 50 per subagent call (`final-prompt-b1..b4.txt`). The registered prompt hash is checked before writing them | `cmd_hunch_pairs` |

**Tests:** 63 pass (the CP3 summary message said 64; that was a miscount). Amendment 2's protocol hash was checked by `upworthy.py check` before the run.

**Run order:**
1. `upworthy.py final`, once: about 38 s, writing `final/RUN.lock` and then `final/results.json`, SHA-256 `661624fc…0de4`, added to `SPLIT.lock`.
2. `hunch-pairs --split final`: 200 pairs; 47.5% of the truth answers are "1".
3. 8 subagent calls, 4 per model, in one pass with no repeats.
4. `hunch-score`, with the outputs hashed into `SPLIT.lock` → `hunch_final`.

No study code was changed after the outputs existed.

## Confirmatory results

The full write-up is in `validation/VALIDATION.md`. Erratum: 4,937 of 22,743 confirmatory tests dropped (4,910 under the exact window); 17,806 kept.

**About 10 clicks per arm:**
- naive picking was wrong **12%** (12–13% across seeds);
- the desk gave a verdict on **37%** (32–37%) and was wrong on **5 of 491** (1.0%; 95% CI 0.4–2.4%; 0.8–1.3% across seeds);
- on no-clear tests it declared a winner **10%** of the time (10–11%; 9.0% at the 0.95 truth threshold).
- **Per 100 decisive tests:** naive gets 88 right and 12 wrong; the desk gets 36.5 right, 0.4 wrong and 63 "not yet".

**About 3 clicks per arm:** naive wrong **22%** (22–25%). The desk spoke on **11%** (11–12%) and was wrong on **5 of 205** (2.4%; 1.0–5.6%; 0.5–2.4%). It declared on 4% of no-clear tests.

**About 1 click per arm:** naive wrong **35%** (33–35%). The desk spoke on **4%** (3–4%) and was wrong on **9 of 72** (12.5%; 6.7–22.1%; **2–14% across seeds**, with seed 11 at the top). It declared on 2% of no-clear tests.

**AI hunch** (200 decisive pairs, same image):

| Picker | Accuracy (95% CI) | Note |
|---|---|---|
| **Sonnet** | **71.5%** (65–77%) | leans to the second headline: 36% "1" answers against 47.5% in the truth |
| **Haiku** | **63.0%** (56–69%) | |
| H-emo | 59.5% (53–66%) | |
| H-len | 51.5% (45–58%) | |

- The models agree with each other on 61.5% of pairs.
- The archive's `winner` flag agrees with our truth on 28/28 defined pairs (cross-check only).

**Tool use:** every subagent reported 0 tool uses. Batch totals sit 4–7k tokens above the empty-call overhead (about 71k), which is consistent with answering without tools. This is an inference, recorded in `VALIDATION.md` §3.

**Cost:** final hunch run $0.89 API-equivalent; all Project 3 model calls so far **$1.32 API-equivalent**. No charge.

## What changed against development (freeze rule 3: final reported as it is)

1. **Naive wrong at about 10 clicks per arm: 20% → 12%.** Development had 285 decisive pairs, and seed 11 sat at the top of its range (13–20%). The confirmatory split has 1,333. The honest story is now "12%, about 1 in 8", not "1 in 5".
2. **The desk's verdicts at about 10 clicks per arm: 0/81 → 5/491.** That's still about 1%, now with a measured non-zero error rate. That's better for credibility than a zero.
3. **The hunch result reversed:** Haiku 72% / Sonnet 58% in development; Sonnet 71.5% / Haiku 63% in the final. Development used 50 pairs.
4. **At about 1 click per arm**, the desk's rare verdicts are still wrong about 1 time in 8 (seed range 2–14%). That supports the decidability refusal.

## What I'm unsure about

1. **The founder headline.** The strongest honest line is probably the per-100 picture: "Naive picking was wrong 12 times in 100; the desk was wrong 0.4 times in 100 but said 'not yet' 63 times." Is that the right lead for the memo and the README, or should "on tests with no clear winner, naive always names one; the desk did 10% of the time" lead instead?
2. **The fake-winner panel** in the CP4 demo will cite the n = 1000 bucket (about 10 clicks per arm), because it's the nearest in events. The demo's interim look has about 35–45 replies per arm, so the panel must name the gap, per Amendment 1 item 6.
3. **The hunch result is stronger than I expected for Sonnet** (71.5%). The training-data caveat matters more as accuracy rises. It's stated, but it can't be tested here.

## For the reviewer to check

1. `validation/final/results.json` against `SPLIT.lock` → `final_results.sha256`, and the hunch hashes against `hunch_final`.
2. That `FREEZE_RULES.md` was hashed before `final/RUN.lock`'s `started_at` (compare `SPLIT.lock` order and file times).
3. The `VALIDATION.md` §1 wording: the seed range is next to every seed-11 number; 5/491 is printed as a count with its CI; the "trades decisions for reliability" paragraph; the upper-bound caveat.
4. `final-answers-*.txt` are verbatim. Haiku's batch 3 used "101. 2" formatting, which the registered parser accepts, so no answer was edited.
5. Go for CP4 (the 3-week `SIMULATED` lemlist demo, with drafting and memo calls under the remaining budget).
