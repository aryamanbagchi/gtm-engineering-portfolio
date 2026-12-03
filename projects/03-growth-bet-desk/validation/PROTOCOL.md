# Validation protocol (pre-registered)

**Status:** registered 18 Nov 2026, at CP1, before any code reads outcomes for a study. Its SHA-256 is recorded in `SPLIT.lock`. `tools/upworthy.py` refuses to run if this file's hash doesn't match. Any change after registration goes in a dated **Amendment** section at the end, with the reason, and gets a new hash in `SPLIT.lock`. The original text above it is never edited.

## 0. Data and splits

- **Development:** `upworthy-archive-exploratory-packages-03.12.2020.csv`. All coding and debugging happens here, with as many runs as needed.
- **Final:** `upworthy-archive-confirmatory-packages-03.12.2020.csv`. **One run**, after CP3 sign-off on the development results. Its output JSON is frozen and its SHA-256 recorded. `upworthy.py final` refuses a second run once `validation/final/RUN.lock` exists.
- **Holdout:** unused.
- **Erratum exclusion:** drop a whole test if any package's `created_at` date (first 10 characters) falls between **2013-06-24 and 2014-01-11 inclusive**. That's the official window plus 1 day on each side. Also count the drops under the exact window, **2013-06-25 to 2014-01-10**, and report both.
- **Package hygiene:** drop packages with `impressions ≤ 0`, or with `clicks < 0` or `clicks > impressions`, and report the count.

## 1. Pair rule (both studies)

- **Candidate pairs:** within a kept test, two packages with the **same non-empty `eyecatcher_id`** and **different headlines** after `.strip()`.
- **One pair per test:** choose uniformly among the test's candidate pairs. Candidates are listed in file-row order of (first package, second package), and the choice uses `Random(sha256(f"{pair_seed}|{test_id}"))`.
- **Arm labels:** which package is "A" and which is "B" is a seeded coin flip from the same RNG. Labels are arbitrary, so the analysis treats A and B symmetrically.
- **Pair seeds:** `11` is primary. Seeds `22` and `33` are for the seed-sensitivity check (§4).

## 2. Fake-winner study

**n-grid:** n ∈ {100, 300, 1000} impressions per arm.

**Eligibility:** for a given n, a pair is eligible if both arms have `impressions − n ≥ 1500`.

**Founder sample:** for each arm, independently:
- draw n of its N impressions **without replacement**;
- sample clicks k ~ Hypergeometric(N, K, n) with the sequential draw: each draw succeeds with probability K_rem/N_rem, and both counts are decremented;
- use `Random(sha256(f"{sample_seed}|{test_id}|{n}|{arm}"))`, with `sample_seed = pair_seed`;
- the remainder is (N − n, K − k).

**Truth:** computed from the **remainder only**, with independent Beta(1,1) priors:
- `p = P(p_B > p_A)`, closed form via `math.lgamma`;
- **B truly better** if p ≥ 0.99, **A truly better** if p ≤ 0.01, otherwise **no clear truth**;
- **sensitivity:** repeat the whole study at 0.95 / 0.05.

**Naive rule:**
- pick the arm with the higher sample CTR k/n;
- **ties** (equal k, which includes 0–0) are broken by a seeded coin flip `Random(sha256(f"tie|{pair_seed}|{test_id}|{n}"))` and **count as a pick**;
- the tie rate is reported separately.

**Judge** (the desk's rule at a single look):
- compute `p = P(B>A)` from the sample;
- it **speaks for B** if p ≥ t and the expected loss of choosing B is ≤ 0.05 × the pooled sample rate, where the pooled sample rate is (k_A + k_B + 1) / (2n + 2);
- it **speaks for A** if p ≤ 1 − t and the expected loss of choosing A is ≤ 0.05 × the same rate;
- otherwise it says **"not yet"**;
- thresholds: run at **t = 0.95** and at **t = t_cal**, the threshold fixed by the CP2 A/A calibration (equal to 0.95 if no tightening was needed);
- **primary is t_cal**, and it is written into an Amendment before the first development run.

**Metrics:** for each n, each truth set (decisive, no clear truth) and each truth threshold (0.99 primary, 0.95 sensitivity). Every proportion gets a **Wilson 95% CI**.

| Metric | Definition |
|---|---|
| set sizes | eligible, decisive, no-clear-truth |
| naive wrong-pick rate | on decisive pairs, the share where naive picks the truly worse arm |
| naive tie rate | all eligible pairs |
| judge decision rate | the share of pairs where it speaks |
| judge wrong-when-speaks | on decisive pairs: wrong calls ÷ calls |
| judge correct calls per 100 pairs | on decisive pairs: correct calls ÷ decisive pairs × 100 |
| false-winner rate | on no-clear-truth pairs: the share where a rule declares a winner (naive = 100% by construction, because it always picks; judge = its decision rate on these pairs) |
| events per arm | median and p10–p90 of sample clicks per arm |
| remainder clicks | median and p10–p90 for the decisive and no-clear-truth sets separately |

**Headline sentence**, filled from the primary numbers at n = 1000 and repeated for each n in a table:

> "At founder-scale samples (about {e} clicks per arm), naive picking was wrong {X}% of the time. The desk spoke on {Z}% of tests and was wrong {Y}% of those."

It may **not** lead with "never wrong". If the judge rarely speaks, the text says so plainly.

## 3. AI-hunch study

- **Pairs:** the pair rule (§1, seed 11). Truth is computed on the **full data** of the pair, because the model never sees counts. A pair is used only if p ≥ 0.99 or ≤ 0.01.
- **Development:** at most **50** exploratory pairs per model, sampled with `Random(sha256("hunch-dev"))`.
- **Final:** at most **200** confirmatory pairs per model, sampled with `Random(sha256("hunch-final"))`. Haiku and Sonnet get the same pairs.
- **Order:** a seeded coin flip per pair, `Random(sha256(f"order|{test_id}"))`, decides which headline is shown as "1". The same order is used for both models.
- **Prompt:** fixed, and stored as `validation/hunch_prompt.txt` before the first call (its SHA-256 goes into the Amendment). Headlines only. The task is "Which headline got more clicks from website readers? Answer with 1 or 2 for each item." Batches of **50 pairs** per subagent call, with output lines `<item>: <1|2>`.
- **Models:** Claude Code subagents `model: haiku` and `model: sonnet`. No API keys and no paid calls.
- **Scoring:**
  - a missing or unparseable answer counts as **not correct**, and its count is reported;
  - **accuracy** = correct ÷ pairs, with a Wilson 95% CI, compared with 50%;
  - **position bias** = the share of answers "1";
  - **Haiku–Sonnet agreement** = the share of pairs where both gave the same valid answer;
  - **tokens** and **API-equivalent $ per correct pick**, reported both **with** the per-call overhead and **without** it. The overhead is the token count of an empty probe call to the same model, measured once per model and logged.
- **Deterministic comparators** (no model), on the same pairs and order:
  - **H-len:** pick the headline with more characters; on a tie, pick "1".
  - **H-emo:** pick the headline with more words, case-insensitive and stripped of punctuation, from this fixed list. On a tie, fall back to H-len.

    `amazing, incredible, shocking, heartbreaking, heartwarming, powerful, beautiful, hilarious, outrageous, terrifying, stunning, brilliant, awesome, epic, insane, unbelievable, genius, perfect, worst, best, love, hate, cry, tears, never, everyone, you, your, this, why`
  - If either comparator matches or beats a model, that's reported as a finding.
- **Archive columns:** `winner`, `significance` and `first_place` are **never** truth. The share of pairs where the archive's `winner` flag agrees with our truth is reported as a cross-check only.
- **Limitations stated with the results:**
  - the headlines may be in the models' training data;
  - the data is US consumer media from 2013–15, not B2B;
  - selecting pairs that are decisive on the full data favours large gaps.

## 4. Robustness and simulation

- **Seed sensitivity:** rerun the §2 primary metrics with pair seeds 22 and 33 (with sample seeds equal to the pair seeds). Report the min–max spread for each headline number.
- **A/A and power:** this part is `SIMULATED`, with known truth, and it does not use Upworthy.
  - baseline 3%, two looks at 50% and 100% of the planned sample;
  - 20,000 runs per setting, `Random(20261118)`;
  - report the false-switch rate under no difference, and power at the bet's MDE.
- **Calibration rule (CP2):**
  - if the A/A false-switch rate with t = 0.95 is above 5%, try t = 0.97, 0.975, 0.98, 0.99 in that order;
  - adopt the first t whose rate is ≤ 5%;
  - record **every** measured rate.

## 5. Reporting

`validation/VALIDATION.md` explains each result in plain language first, then the method. It reports **every** pre-registered metric, whether it flatters the desk or not. It cites the archive and the 2024 correction. The frozen final JSON's SHA-256 is recorded in `SPLIT.lock`.

---

## Amendment 1 (18 Nov 2026, CP2, before the A/A calibration run and before any development run)

**Reason:** CP1 review changes 2, 3 and 5, plus fixing exactly how t_cal is chosen. No study outcome had been read when this was written.

1. **A/A calibration setting** (refines §4):
   - baseline 3%, primary metric only, two looks at 50% and 100% of the planned sample;
   - planned sizes of **1,000, 2,500 and 5,000 per arm**;
   - 20,000 runs per (t, size), each seeded with `sha256("20261118|t|size")[:12]`;
   - guardrails are excluded here, because they can only lower the false-switch rate, so leaving them out is the conservative measurement.
2. **t_cal rule:** try t ∈ (0.95, 0.97, 0.975, 0.98, 0.99) in order. **t_cal** is the first t whose A/A false-switch rate is ≤ 5% at **every** planned size. Then `p_stop = 1 − t_cal`. The value and every measured rate are written to `validation/calibration.json`, whose SHA-256 goes into `SPLIT.lock`. The README reports the first (t = 0.95) rates as well as the final ones.
3. **The A/A false-STOP rate** (STOP_B with no true difference) is reported next to the false-switch rate, at every t tried and every size, each with a Wilson 95% CI. Killing a good challenger by mistake also costs money.
4. **The A/A chance that B leads at the interim look** (naive count, B strictly ahead) is reported at each size. The demo memo's "How we know" fold quotes this base rate, next to the statement that the demo seed was chosen.
5. **Validation threshold:** §2's primary judge uses t = t_cal. `VALIDATION.md` must say in one sentence that t_cal was calibrated for two looks, so it is conservative for the single look used in the archive study.
6. **Fake-winner panel citation:** the memo cites the validation n-bucket closest in **events per arm** to the interim look, and names the gap. Example: "in the archive at about 10 clicks per arm; this look had about 37 replies per arm". It never says "at this size" unless the event counts match within ±25%. n = 3000 is not added back.

---

## Amendment 2 (18 Nov 2026, CP3, before the first development run and before the first hunch call)

**Reason:** CP2 review change 1. The §2 headline mixed denominators: Z was over every eligible pair, but "of those" meant decisive pairs. This amendment also registers the hunch prompt (§3). No study outcome had been read when it was written.

1. **Headline (replaces the §2 headline sentence).** Filled from the primary numbers: pair seed 11, truth 0.99, judge t = t_cal. Written for each n:

   > "On tests where the true winner is known (about {e} clicks per arm), naive picking was wrong {X}%. The desk gave a verdict on {Z_dec}% of those and was wrong {Y}% of its verdicts. On tests with no clear winner, the desk still declared one {U}% of the time; the naive rule always does."

   | Symbol | Metric | Pairs it is measured on |
   |---|---|---|
   | X | `naive_wrong_pick` | decisive |
   | Z_dec | `judge_decision_rate_decisive` | decisive |
   | Y | `judge_wrong_when_speaks` | the judge's verdicts on decisive pairs |
   | U | `false_winner_judge_no_clear` | no-clear-truth |
   | e | median sample clicks per arm | all eligible |

   `judge_decision_rate_all` is still reported in the full tables, but it is not used in the headline.
2. **Hunch prompt registered:** `validation/hunch_prompt.txt`, SHA-256 `5a8907b9095153b99274a5a9c347f338bee6b1d8a9ec8a90603fc77dcd530ef3`. The item list replaces `{ITEMS}` as lines `"<i>. (1) <headline> | (2) <headline>"`.
3. **How the models are called in this session:** Claude Code subagents via the Agent tool, `subagent_type: general-purpose`, `model: haiku` and `model: sonnet`, one batch of at most 50 items per call. The `.claude/agents/hunch-*.md` files hold the same instructions for Claude Code on the Mac.
4. **Overhead probe:** the per-call overhead is the reported total tokens of one call with the prompt "Reply with exactly the word: ok. Do not use any tools.", made with the same mechanism. For Haiku this was measured at CP0: **71,506 tokens**. Sonnet is probed once before its first hunch call. Cost per correct pick is reported with and without this overhead.
5. **Sizes:** development uses at most 50 exploratory pairs per model (§3). The CP3 review sees the development results before the confirmatory run.
