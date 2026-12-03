# CP3 (part 1): Development results. STOP before the confirmatory run.

**Date:** 18 Nov 2026 · **Responds to:** `review/02-core-and-tests-REVIEW.md` (changes 1–5).
**The confirmatory split has not been opened.** `validation/final/` does not exist. `upworthy.py final` hasn't been run.

## Changes applied before the first development run

| # | Change | Where | Test |
|---|---|---|---|
| 1 | **Amendment 2**: the headline is now two sentences with matching denominators (Z_dec and Y on decisive pairs, U on no-clear pairs). It also registers the hunch prompt (SHA-256 `5a8907b9…0ef3`), the calling mechanism and the overhead-probe definition. `PROTOCOL.md` SHA-256 is now `81f6e8a0…6f14`, added to `SPLIT.lock` → `protocol_amendments[1]`, before the development run and the first hunch call. `res["fake_winner"]["primary"]` carries `judge_speaks_decisive`, `judge_wrong_when_speaks`, `judge_declares_no_clear` (with CIs) and the generated headline | `tools/upworthy.py` `headline()` | `test_headline_denominators_match` |
| 2 | **Fake-winner panel** now prints P(\|lead\| ≥ observed gap) under A/A at the bet's baseline and the checkpoint size (20,000 seeded runs, `SIMULATED`). It is computed in `judge`, stored in the verdict, and has its own fact with a source. The fixture memo now reads: "A lead this big or bigger happens by chance in 27% of identical tests with no true difference (`SIMULATED`)." | `simulate.chance_of_gap`, `betdesk.cmd_judge`, `cmd_memo` | `test_chance_of_gap` |
| 3 | **Verdict lines:** "Chance B is actually worse: 90% (the rule needs 97% worse-chance to stop B, or 97% better-chance to switch)" and "If you switched to B now, expected loss: about 12.1 replies per 1,000 contacts" (1 decimal place, the loss of choosing B) | `cmd_memo` | `review/02-fixture-MEMO.md` regenerated |
| 4 | **Guardrail tolerance** must be a number with 0 < tol < 1 at `bet-new`; booleans and strings are refused | `validate_bet` | `test_guardrail_tolerance_validated` |
| 5 | README note for CP5 (below) | this file | — |
| — | `p_stop` stays 0.03. The README states false stop next to false switch. Its largest value (5.02%, at 2,500 per arm) has a Wilson CI of 4.7–5.3%, which includes 5% | — | — |
| — | **Bug found and fixed:** the archive-`winner` cross-check counted pairs where *neither* package was flagged. It now counts only pairs where exactly one is flagged: 5 of 50 in development. The item list and truth are unchanged, and this was verified by regenerating the key and comparing | `hunch_select` | — |

**Tests:** 62 pass (`python3 -m unittest discover -s tests`, about 25 s).

**README note for CP5 (change 5):** the A/A calibration excludes guardrails, as registered, because guardrails can only lower the false-switch rate. With guardrails on, A/A at the demo schedule (3% baseline, 1,000 per arm per week, checkpoints at 1,500 and 3,000) gives **4.5% false switch and 5.0% false stop**.

## Development results (exploratory split)

The full write-up is in `validation/VALIDATION.md` (DRAFT). The raw run is `validation/dev/fakewinner-2026-11-18T090129+0000.json` (SHA-256 `eac6ff14…799d`), and it reruns with `python3 tools/upworthy.py dev` in about 8 s.

**Headlines (Amendment 2 shape)**, primary setting: pair seed 11, truth 0.99, t = 0.97.

- **n = 1000, about 10 clicks per arm:** naive picking was wrong **20%** (16–25%). The desk gave a verdict on **28%** of those tests and was wrong on **0 of 81** (0–4.5%). On no-clear tests it declared a winner **10%** of the time.
- **n = 300, about 3 clicks per arm:** naive wrong **25%**. The desk spoke on **11%** and was wrong on **2 of 40** (5%). It declared on 4% of no-clear tests.
- **n = 100, about 1 click per arm:** naive wrong **37%**, with 33% ties. The desk spoke on **6%** and was wrong on **3 of 23** (13%, CI 5–32%). It declared on 2% of no-clear tests.

Also reported: correct calls per 100 decisive tests (5.3, 10.4 and 28.4), the 0.95 truth sensitivity, the judge at t = 0.95, seed spreads, and remainder-click distributions. All are in `VALIDATION.md` §2.

**AI hunch (development, 50 pairs per model):**

| Picker | Accuracy |
|---|---|
| Haiku | **72%** (58–83%) |
| Sonnet | **58%** (44–71%) |
| H-len | 58% |
| H-emo | 54% |

- Haiku and Sonnet agree on 70% of pairs.
- Neither model shows a strong position bias: 42–44% "1" answers, against 48% "1" in the truth.
- The API-equivalent cost so far, including both probes, is **$0.43**. No charge.

## What I'm unsure about, and want your call on before the confirmatory run

1. **The judge at n = 100 was wrong on 3 of its 23 verdicts.** A verdict at 1 click per arm means a big raw gap (e.g. 0 vs 6), and some of those still go the wrong way. The interval is wide (5–32%). Nothing changes; the decidability check already refuses tests this small. Make sure the final write-up says it plainly rather than averaging it away.
2. **"Desk declares on no-clear tests" (10% at n = 1000) is an upper bound on false declarations, not a false-positive rate.** The remainder has only about 24 clicks per arm, so many no-clear pairs probably do differ. I wrote this into the plain-language section. Is that framing acceptable, or would you rather it was reported only alongside the 0.95 sensitivity?
3. **Seed spread for naive-wrong at n = 1000 is wide (13–20%).** That's the reason the protocol has 3 seeds. Should the final headline give the seed-11 number with the range beside it, or the mean of the 3 seeds? Seed 11 is what's registered, so I'd keep it and print the range next to it.
4. **The hunch final run is 200 pairs per model, so 4 calls each.** At about 76k tokens per call, Sonnet comes to about $0.85 API-equivalent and Haiku about $0.04. That brings the projected total to about $1.3 before CP4's drafting and memo calls, still under the $4 stop.
5. **Haiku beat Sonnet in development**, but 50 pairs can't separate them: their intervals overlap. I've not changed anything.

## For the reviewer to check

1. Amendment 2's text against `upworthy.headline()`: are the denominators exactly as written?
2. The `dev` run JSON: do the primary rows and the seed spread match the `VALIDATION.md` tables?
3. `validation/hunch/dev-prompt.txt` is the registered prompt with only `{ITEMS}` filled in. The model answers are saved verbatim in `dev-answers-*.txt`.
4. Is the plain-language framing in `VALIDATION.md` §1 honest enough, especially "fewer wrong calls, not more right ones" and the upper-bound caveat?
5. Go / no-go for the **single confirmatory run** (fake-winner on the confirmatory split, then the 200-pair hunch study per model).
