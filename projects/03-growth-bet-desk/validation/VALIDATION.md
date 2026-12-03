# Validation: does the desk stop founders from crowning fake winners?

**Status:** final. The single confirmatory run was made on 18 Nov 2026 and is frozen. Its output is `validation/final/results.json`, SHA-256 `661624fc…0de4`, recorded in `SPLIT.lock`. The hunch-study outputs are frozen with their hashes in `SPLIT.lock` → `hunch_final`. The development results are in the Appendix.

> **Founder headline:** On real A/B tests at startup-sized samples (about 10 clicks per version), picking the leader crowned the wrong winner about 1 time in 8. The desk's verdicts were wrong about 1 time in 100, because it says "not yet" instead of guessing, and it refuses tests too small to answer before you run them.
>
> Second tier: on tests with no clear winner, the leader rule always names one.

**Data:**
- J. N. Matias, K. Munger, M. Aubin Le Quere and C. Ebersole (2021), *The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media*, Scientific Data 8:195, https://doi.org/10.1038/s41597-021-00934-7. Licence CC BY 4.0.
- Author Correction (2024), Scientific Data 11:765, https://doi.org/10.1038/s41597-024-03600-w.

These are headline A/B tests on a **US consumer media site, 2013–15. Not B2B.** Every number here is measured on that archive. None comes from a B2B test or a live campaign.

**Method:** pre-registered in `PROTOCOL.md` (Amendments 1–2). Freeze rules were written in `FREEZE_RULES.md` and hashed before the run. Each "seed 11" number is printed with its range across the 3 pre-registered pair seeds (11, 22 and 33), because one seed can flatter or punish a result.

## 1. Results in plain language (confirmatory split, 17,806 tests after the erratum exclusion)

**About 10 clicks per arm** (n = 1,000 impressions per arm; like a cold-email test of about 250 sends per arm at a 4% reply rate):
- On tests where the true winner is known, **naive picking was wrong 12%** of the time (12–13% across seeds).
- The desk gave a verdict on **37%** of those tests (32–37% across seeds). It was **wrong on 5 of its 491 verdicts**: 1.0%, 95% CI 0.4–2.4% (0.8–1.3% across seeds).
- On tests with no clear winner, the desk still declared one **10%** of the time (10–11% across seeds); 9.0% when "clear" is judged at the looser 0.95 threshold. The naive rule always declares one.

**About 3 clicks per arm** (n = 300):
- Naive picking was wrong **22%** (22–25% across seeds).
- The desk spoke on **11%** (11–12%) and was **wrong on 5 of 205 verdicts**: 2.4%, CI 1.0–5.6% (0.5–2.4% across seeds).
- It declared a winner on 4% of no-clear tests (4%; 3.5% at 0.95).

**About 1 click per arm** (n = 100):
- Naive picking was wrong **35%** (33–35%). A third of naive "picks" were coin flips on tied counts.
- The desk spoke on only **4%** (3–4%), and even then it was **wrong on 9 of 72 verdicts**: 12.5%, CI 6.7–22.1%. Across seeds the range is **2–14%**, and seed 11 sits at the top of it.
- It declared a winner on 2% of no-clear tests.
- **Tests this small shouldn't be run.** That's what the desk's decidability check is for: it refuses them before any sends.

**Per 100 tests with a known winner, at about 10 clicks per arm:**

|  | Right | Wrong | "Not yet" |
|---|---|---|---|
| Naive picking | 88 | 12 | 0 |
| The desk | 36.5 | 0.4 | 63 |

**The desk trades decisions for reliability.**
- When it acts, it's wrong about 1 time in 100. Naive picking is wrong about 12 times in 100, and on tests with no clear winner the naive rule *always* names one.
- The trade is worth it when acting on a wrong winner is costly: rewriting the homepage, retraining a sales team, or killing a channel. It isn't worth it if any decision is better than none.
- The decidability check exists so that fewer tests end in "not yet": it pushes founders towards bolder variants, higher-volume metrics or longer windows before any send.

**Caveats:**
- **"No clear winner" isn't "no difference".** Truth comes from each test's held-back remainder, which has about 24–31 clicks per arm. Some of the desk's declarations on no-clear tests may be right but unconfirmable, so 10% is an *upper bound* on false declarations.
- **Threshold:** the desk's 0.97 threshold was calibrated for two looks at the data. Here it is used at a single look, so in this study it is conservative.
- **The final run contradicts development on one headline number, and the final is reported as it is** (freeze rule 3). Development showed naive picking wrong 20% at about 10 clicks per arm, on 285 decisive pairs. The confirmatory split, with 1,333 decisive pairs, shows 12%. The development number was at the top of its own seed range (13–20%).

## 2. Full tables (confirmatory; pair seed 11; truth threshold 0.99; judge t = 0.97)

| Clicks per arm (median, p10–p90) | n per arm | Eligible pairs | Decisive | No clear truth | Naive ties | Naive wrong (95% CI) | Desk speaks on decisive | Desk wrong / verdicts (95% CI) | Correct per 100 decisive | Desk declares on no-clear |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 (0–3) | 100 | 9,392 | 1,910 | 7,482 | 32.2% | 34.8% (32.7–36.9) | 3.8% | 9/72 = 12.5% (6.7–22.1) | 3.3 | 2.2% |
| 3 (0–8) | 300 | 9,351 | 1,818 | 7,533 | 16.0% | 22.5% (20.6–24.5) | 11.3% | 5/205 = 2.4% (1.0–5.6) | 11.0 | 3.6% |
| 10 (3–24) | 1000 | 7,971 | 1,333 | 6,638 | 7.9% | 12.0% (10.4–13.9) | 36.8% | 5/491 = 1.0% (0.4–2.4) | 36.5 | 10.4% |

**Seed ranges** (seeds 11, 22 and 33; same setting):

| Metric | n = 100 | n = 300 | n = 1000 |
|---|---|---|---|
| naive wrong | 33.4–34.8% | 21.9–24.6% | 12.0–13.4% |
| desk speaks (decisive) | 3.1–3.8% | 10.8–12.4% | 32.5–36.9% |
| desk wrong when it speaks | 1.7–13.5% | 0.5–2.4% | 0.8–1.3% |
| desk declares on no-clear | 2.1–2.2% | 3.6–4.1% | 10.0–11.0% |

**Sensitivity, truth threshold 0.95** (seed 11, t = 0.97), n = 1000:
- 2,546 decisive pairs;
- naive wrong 18.3%;
- the desk speaks on 27.3% and is wrong on 18 of 694 verdicts (2.6%, CI 1.6–4.1%);
- it declares on 9.0% of no-clear tests.

At n = 100 and n = 300 the desk is wrong on 18/106 (17.0%) and 14/261 (5.4%) of its verdicts.

**Judge at t = 0.95** (single look; seed 11; truth 0.99):

| n | Speaks | Wrong / verdicts | Declares on no-clear |
|---|---|---|---|
| 100 | 4.2% | 10/81 | 2.6% |
| 300 | 17.7% | 11/322 | 7.0% |
| 1000 | 43.5% | 9/580 (1.6%) | 15.5% |

**Remainder clicks per arm** (median, p10–p90), from which truth is computed:

| Set | n = 100 | n = 1000 |
|---|---|---|
| decisive | 39 (12–95) | 31 (10–78) |
| no clear | 31 (11–76) | 24 (9–60) |

**Erratum and hygiene (confirmatory):**
- 4,937 of 22,743 tests dropped under the ±1-day window; 4,910 under the exact window;
- 17,806 tests kept;
- 0 of 105,551 packages dropped for bad counts.

## 3. AI-hunch study: can a model guess the winning headline? (confirmatory, 200 pairs)

Same-image, different-headline pairs, decisive on the full data (P ≥ 0.99 or ≤ 0.01). The same 200 pairs in the same seeded order went to both models, in 4 batches of 50, in one pass.

| Picker | Correct | Accuracy (95% CI) | Answered "1" (truth: 47.5% are "1") |
|---|---|---|---|
| Claude Sonnet 5.5 | 143/200 | **71.5%** (64.9–77.3%) | 36.0% |
| Claude Haiku 5.5 | 126/200 | **63.0%** (56.1–69.4%) | 55.5% |
| H-emo (more emotional words, then longer) | 119/200 | 59.5% (52.6–66.1%) | 53.0% |
| H-len (longer headline) | 103/200 | 51.5% (44.6–58.3%) | 54.0% |

- **Both models beat a coin flip**: neither interval includes 50%. Sonnet's interval sits above the simple rules' point estimates, though it overlaps H-emo's interval (52.6–66.1%). Haiku's interval overlaps H-emo's.
- **Position bias:** Sonnet leaned towards the second headline (36% "1" against 47.5% in the truth). Haiku leaned slightly towards the first.
- **Haiku and Sonnet agree** on 61.5% of pairs (54.6–68.0%).
- **Archive cross-check:** on the 28 pairs where exactly one headline carries the archive's own `winner` flag, it agrees with our truth 28 of 28 times. This is a cross-check only, never used as truth.
- **What this does and doesn't mean:**
  - A model's hunch is better than chance on big, obvious consumer-headline gaps (these pairs were selected for that). It is still wrong about 3 times in 10 for Sonnet and 4 in 10 for Haiku, on exactly the cases where a real test would have been decisive.
  - It is evidence for using AI to *draft* variants, and against letting it *pick* winners.
  - **An AI hunch is a ranking hint, not a verdict.** At about 7 in 10, it can help decide *which bet to test first*. It can't declare a winner: the desk's verdicts are wrong about 1 in 100. If the desk ever uses the hunch, it is labelled "ranking hint only" and stays out of verdicts.
  - In the desk, the AI hunch appears only as "AI hunch (measured accuracy …)" and never affects a verdict.
- **Development vs final:** in development (50 pairs) Haiku led, 72% against Sonnet's 58%. The final, with 4× the pairs, reverses that. The final is reported as it is.
- **Limitations:**
  - the headlines may be in the models' training data;
  - this is 2013–15 US consumer media, not B2B;
  - choosing pairs that are decisive on the full data favours large gaps, which flatters every picker;
  - 200 pairs leaves intervals about ±6 points wide.
- **Evidence that no tools were used:**
  - each subagent reported 0 tool uses;
  - each batch call's total tokens (Haiku 77–78k, Sonnet 75–76k) is only about 4–7k above the measured empty-call overhead (Haiku 71,506; Sonnet 71,238).

  That margin is consistent with reading 50 items and writing 50 short lines. A web search or file read would add far more. This is an inference from token counts; the harness can't prove it.

**Cost** (API-equivalent from list prices, 90/10 input/output blend; **no charge**: Claude Code subagents on Aryaman's plan):

| Model, final run | Tokens | API-equivalent | $ per correct, with the per-call overhead | $ per correct, without |
|---|---|---|---|---|
| Haiku | 311,666 | $0.044 | $0.00035 | $0.00003 |
| Sonnet | 302,357 | $0.847 | $0.0059 | $0.0003 |

The fixed overhead (about 71k tokens per call) is over 90% of the cost, so batching matters more than model choice for cost. Running total for all of Project 3's model calls so far, including probes and development: **$1.32 API-equivalent.**

## 4. Simulation (`SIMULATED`, truth known; not archive data)

The A/A calibration is in `validation/calibration.json`: 20,000 runs per cell, two looks at 50% and 100%, 3% baseline.
- **Build-prompt threshold 0.95:** false switch 7.7–7.9%, false stop 7.8–8.2%. That is above 5%, so the threshold was tightened.
- **Calibrated threshold 0.97:** false switch 4.7–4.9%, false stop 4.7–5.0%. The largest false-stop value, 5.02%, has a Wilson CI of 4.7–5.3%.
- **With guardrails, at the demo schedule:** false switch 4.5%, false stop 5.0%. Power at a +50% lift is 86.6%.

## 5. Freeze rules and integrity

`FREEZE_RULES.md` (SHA-256 `fd30a608…8712`) was written and hashed before the run:
- no study-logic changes after the output;
- later bug fixes are reported alongside the frozen result, never instead of it;
- a final that contradicts development is reported as it is.

No study code was changed after the final outputs were produced.

**Timing note:** the freeze rules were written and hashed immediately before the run, in the same session. The file's modification time is 09:12:25.79 UTC; `final/RUN.lock` is 09:12:25.99; `results.json` is 09:13:03. The content and hash were set before the run started.

**Hashes** are in `SPLIT.lock`:
- protocol `81f6e8a0…6f14`;
- calibration `8ee562ae…bdbe`;
- final results `661624fc…0de4`;
- hunch key `ef2c6009…`, answers (Haiku `e65ccfa1…`, Sonnet `24f442a4…`) and scores `6da6bbda…`.

## Appendix: development results (exploratory split; superseded by §1–3)

At **about 10 clicks per arm** (285 decisive pairs):
- naive wrong 20% (13–20% across seeds);
- the desk spoke on 28% (28–30%) and was wrong on 0 of 81 verdicts (95% CI up to 4.5%; 0–1% across seeds);
- it declared on 10% (10–11%) of no-clear tests.

At **about 3 clicks per arm:** naive wrong 25% (24–26%); the desk spoke on 11% and was wrong on 2 of 40.

At **about 1 click per arm:** naive wrong 37% (30–37%); the desk spoke on 6% and was wrong on 3 of 23 (0–13% across seeds).

**Hunch development** (50 exploratory pairs): Haiku 36/50 = 72%, Sonnet 29/50 = 58%, H-len 58%, H-emo 54%; agreement 70%.

Raw files: `validation/dev/` and `validation/hunch/dev-*`.
