# CP2: Core, tests and A/A calibration (Project 3, Growth Bet Desk)

**Date:** 18 Nov 2026 · **Responds to:** `review/01-design-REVIEW.md` (changes 1–6) and Aryaman's threshold confirmation (§11 as proposed).
**State:** core code and 59 passing tests. **No Upworthy outcome has been read by study code.** The first development run is CP3. The confirmatory file is untouched.

## Headline results (all `SIMULATED`, truth known)

- **The A/A calibration tightened the switch threshold from 0.95 to 0.97, as expected.** These are the first and final measurements (20,000 runs per cell, two looks at 50% and 100%, baseline 3%):

  | p_switch | 1,000 per arm: false switch / false stop | 2,500 per arm | 5,000 per arm | Meets ≤ 5%? |
  |---|---|---|---|---|
  | 0.95 (build-prompt default) | **7.8% / 7.8%** | 7.9% / 8.1% | 7.7% / 8.2% | no |
  | **0.97 (t_cal)** | **4.7% / 4.7%** | 4.9% / 5.0% | 4.9% / 5.0% | yes |

  - **False stop** (STOP_B with no true difference) is reported as Amendment 1 requires. At t_cal it reaches 5.0%; the largest measured value is 5.02%. The mirrored `p_stop = 0.03` was **not** tightened separately, because the pre-registered rule calibrates on false switches only. I'm flagging it rather than adjusting it after the fact.
  - **Chance B leads at the interim look under A/A:** 46.5–48.7% (ties count as "not leading"). This is the base rate the demo memo will print next to the "seed was chosen" note.
- **Demo-volume power and the guardrail block** (reviewer §15 answer 2). Bet: baseline 3% (assumed), MDE +50%, 1,000 per arm per week, two guardrails (unsubscribe +0.5 pp, negative reply +1 pp), 2,000 runs:
  - planned weeks **3** (3,000 per arm; checkpoints at 1,500 and 3,000), against **2,515** per arm from the classic formula;
  - **chance of an answer: 86.6%**, by week: 1 → 37.9%, 2 → 69.2%, 3 → 86.6%;
  - wrong STOP_B: 0.05%;
  - **a SWITCH blocked only by an "inconclusive" guardrail: 2.3% of runs**. That's small at these volumes, so the three-zone rule stays.
  - A/A at this schedule, with guardrails on: false switch 4.5%, false stop 5.0%.
- **Refusal example**, demo week 1's second bet (meetings, 0.3% baseline, +50%, 1,000 per arm per week, 6 weeks):
  - **chance of an answer 31%, so it is refused**, and the classic formula needs 26,061 per arm;
  - suggested fixes, each re-simulated:

    | Fix | Chance of an answer |
    |---|---|
    | Bolder variant (+100%) | 77% |
    | Measure replies instead, with the caveat "replies are not meetings" | 99% |
    | Run longer | about 27 weeks needed |
    | Pool segments | 4,344 per arm per week needed |

## What was built

| File | What it does |
|---|---|
| `tools/stats.py` (pure, no I/O) | closed-form P(B>A); closed-form expected loss (both arms); regularized incomplete beta and a deterministic P(B − A > tol) for guardrails (CDF-difference sum; accurate when there are very few events); seeded credible interval; Wilson; classic two-proportion n; SRM p; **stdlib binomial and hypergeometric samplers** (Python 3.10 has no `binomialvariate`); `decide()` (the locked rule); `decide_lazy()` (same verdict, skips quadrature when it can't change the outcome; tested equal on 300 random cases); the symmetric single-look judge for validation |
| `tools/simulate.py` | checkpoint-schedule simulator; `decidability()` (planned weeks = smallest w with power ≥ 0.8; refuse < 0.6; A/A at the same schedule; classic cross-check; re-simulated fix suggestions); the KEEP_RUNNING forecast (posterior draw, then the rest of the sample simulated); `calibrate()` (Amendment 1 rule); seeded contacts and outcomes. Everything is stamped `SIMULATED (truth known)` |
| `tools/betdesk.py` | the gate CLI (commands below); ledger in SQLite with `journal_mode=TRUNCATE`; bulk inserts in one transaction |
| `tools/upworthy.py` | checks the PROTOCOL hash against `SPLIT.lock` before anything else; load, hygiene, erratum (exact and buffered counts); pair rule; the fake-winner study with every pre-registered metric, both truth thresholds, both judge thresholds and 3 pair seeds with their spread; hunch pair selection (headlines only, seeded order), the comparators **H-len** and **H-emo**, scoring, and agreement between models; `final` runs once (`final/RUN.lock`), freezes its JSON and writes the hash into `SPLIT.lock`; `split` refuses |
| `tools/guard_words.json` | number words, quantity patterns and direction words for the number guard |
| `tools/mappings/` | `generic.json` (tested); `lemlist`, `instantly` and `hubspot` are **UNTESTED stubs** with placeholder columns |
| `tools/model_prices.json` | copied from P2 with `copied_from`, plus a note that P3 makes no paid calls |
| `seeds/lemlist/` | 6 seed beliefs, one per non-dropped P1 finding, all hypotheses; 3 approved claims with sources; the seed banned list |
| `validation/` | `PROTOCOL.md` + **Amendment 1** (rehashed: `7441a7fb…2e58`); `calibration.json` (`8ee562ae…bdbe`, in `SPLIT.lock`) |

Copied pattern: `connect()`, `write()` and the append-only versioned rules with a `rule_versions` hash table follow P2's `desk.py`. They are re-typed, with a comment saying where they came from; P2 is unchanged.

## CP1 review changes 1–6

| # | Change | Done | Test |
|---|---|---|---|
| 1a | Number words and quantity patterns rejected (list in `tools/guard_words.json`) | ✓ | `test_number_words_and_patterns_rejected` |
| 1b | Direction words rejected unless there is a final SWITCH or STOP_B; the fake-winner panel is code-generated | ✓ | `test_direction_words_rejected_without_verdict` |
| 1c | The model can't emit `<<copy>>`/`<<spec>>` markers or fact keys outside its slot's allow-list | ✓ | `test_markers_and_unknown_keys_rejected` |
| 1d | Model prose is limited to 3 short slots (headline sentence ≤ 240 chars, market summary ≤ 400, one line per belief ≤ 200). Everything else is a code template. **Also:** the render fails if the *code template itself* has a digit outside a fact, a code span or a verbatim spec/copy block, so every number in the memo traces to `facts.json` | ✓ | `test_template_digit_check`; it caught my own "## 1." headings and "P1" during development |
| 2 | A/A false-STOP, and the t_cal rule as Amendment 1, written **before** the calibration run; `PROTOCOL.md` rehashed into `SPLIT.lock` | ✓ | `test_calibration_file_records_first_and_final` |
| 3 | The fake-winner panel cites the archive bucket nearest in **events per arm** and names the gap; it never says "at this size" | ✓ (code path; validation results come at CP3) | rendered in `review/02-fixture-MEMO.md` ("Archive validation: not run yet") |
| 4 | PII check uses whole headers plus strong tokens (`work_email` is refused; `campaign_name` and `sequence_name` are allowed); value patterns unchanged | ✓ | `test_benign_name_columns_allowed`, `test_personal_data_columns_refused`, `test_personal_data_values_refused` |
| 5 | The demo memo states the A/A interim-lead base rate and that the seed was chosen (bet field `demo.seed_chosen`) | ✓ (the base rate is printed in the fixture memo) | CP4 |
| 6 | Unknown IDs print the first 5; duplicates keep the first send and show both timestamps | ✓ | `test_unknown_ids_block_with_examples`, `test_duplicates_first_send_counts` |

## Commands and test output

```
cd projects/03-growth-bet-desk
python3 -m unittest discover -s tests -v       # 59 tests, about 27 s
Ran 59 tests in 26.994s
OK
python3 tools/simulate.py calibrate --runs 20000 --out validation/calibration.json   # about 11 s
python3 tools/upworthy.py check                # protocol ok, t_cal 0.97, both data files ok
python3 tests/fixture_memo.py                  # FIXTURE memo -> review/02-fixture-MEMO.md (+ facts.json)
```

**Tests by build-prompt §5 item:**

| Requirement | Test(s) |
|---|---|
| closed form vs Monte Carlo | `test_closed_form_matches_monte_carlo` |
| expected loss | `test_expected_loss_matches_monte_carlo` |
| Wilson | `test_wilson_known_values` |
| sample size | `test_sample_size_known_values` (3% +50% → 2,515; 3% +30% → 6,452; 10% → 12% → 3,839 by hand) |
| decidability refusal and override audit | `test_refusal_suggestion_and_audited_override` |
| determinism | `test_decidability_is_deterministic`, `test_same_seed_same_outputs`, `test_binomial_mean_variance_and_determinism` |
| assignment balance and stability | `test_assignment_balanced_and_stable` |
| SRM | `test_srm`, `test_srm_blocks_verdict` |
| contamination | `test_contamination_excluded_and_blocks_above_5pct` |
| duplicates | `test_duplicates_first_send_counts` |
| outcome lag | `test_outcome_lag_flag` |
| no verdict between checkpoints | `test_no_verdict_between_checkpoints` (status returns counts only) |
| lock blocks edits and imports | `test_lock_blocks_spec_edits`, `test_import_into_unlocked_bet_refused` |
| each verdict branch, including the guardrail | `test_switch`, `test_stop_b_when_worse`, `test_guardrail_harm_stops_b`, `test_guardrail_inconclusive_blocks_switch`, `test_keep_running_and_no_difference`, `test_blocked_without_integrity_or_lag` |
| belief refusals | inside `test_full_flow_no_difference_then_belief_unresolved` (no verdict, widened scope, wrong status after NRD, wrong approval hash) |
| replay detects tampering | `test_replay_detects_tampering` |
| rules and beliefs hash checks | `test_rules_hash_check`, `test_belief_file_hash_check` |
| number guard | the 6 `TestNumberGuard` tests |
| banned language | `test_banned_language_refused` |
| PII | 3 tests |
| TRUNCATE mode | `test_sqlite_truncate_mode` |
| simulator stamps | `test_outputs_are_stamped` |
| split lock | `test_split_lock_refuses_resplit` |
| confirmatory runs once | `test_confirmatory_runs_once` |
| extras | erratum window pinned at both edges (`test_erratum_window_pins_dates`); pair rule; fake-winner eligibility (remainder ≥ 1,500); protocol hash refusal; lazy = full verdicts; guardrail quadrature vs Monte Carlo, including the 1-event edge; hypergeometric bounds; unknown claim; dropped finding; rejections → proposals, never auto-applied; cost log with the $4 stop |

## Fixture memo

`review/02-fixture-MEMO.md` and `02-fixture-facts.json` show the rendered layout from a temp workspace. The outcomes are `SIMULATED` with no true difference, at the interim checkpoint. A led 19 to 12, the verdict was KEEP_RUNNING, and the forecast chance of an answer by the final checkpoint was 49%. It's a layout check, not the CP4 demo.

## What I'm unsure about

1. **False stop at t_cal is 5.0% (max 5.02%).** It's just over a 5% line. That line was never pre-registered for stops, so I report it and haven't changed `p_stop`. Should a later amendment calibrate `p_stop` too? That would have to happen before any development run.
2. **Decidability takes about 29 s** at 2,000 runs with two guardrails, mostly guardrail quadrature. That's fine for a weekly CLI. `--runs` can be lowered for drafts.
3. **The memo headline says "verdict(s)"**, which reads a little clumsily. Proper plurals would need the number inside the template logic; I've kept it simple until CP4.
4. **The exact identity `loss_A = loss_B + E[pB] − E[pA]`** is used, and tested against Monte Carlo for both arms.
5. **The hunch pair file contains test IDs in the key file only.** The model sees just item numbers and headlines.

## For the reviewer to check

1. `tools/stats.py` `decide()`, `decide_lazy()` and `guardrail_state()`: are the three-zone guardrail and the pre-screen (P(diff > tol) ≤ P(diff > 0)) logically equivalent to the full rule?
2. `simulate.calibrate()` against Amendment 1: is the setting exactly as registered (sizes, ladder, seeds, primary only)?
3. `betdesk.cmd_memo()`: is there any path where a model string reaches the memo without `guard_prose()`, or a number reaches it without a fact?
4. `upworthy.fake_winner()`: is the remainder-only truth, the without-replacement sample and the tie coin exactly as PROTOCOL §2 says?
5. Should false-STOP at 5.0% trigger an amendment to calibrate `p_stop` separately, before CP3's first development run?
