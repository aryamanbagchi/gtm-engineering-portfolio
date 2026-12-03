# CP1: Design (Project 3, Growth Bet Desk)

**Date:** 18 Nov 2026 · **Status:** design only. No core code has been written, and no study outcome has been read since CP0.
**Responds to:** `review/00-feasibility-REVIEW.md` (Q1–Q5, conditions A–D; see §10).
**Aryaman confirms:** the thresholds in §11.

## 1. In one paragraph

Every Monday the desk:
1. takes a real P1 finding about lemlist's buyers;
2. turns it into **one bet** with a control (A) and a challenger (B);
3. **refuses the bet if the test can't give an answer** in the time and volume available;
4. splits contacts fairly by hash;
5. after each locked checkpoint, judges the results with a fixed, pre-registered rule in code;
6. changes a belief only when a verdict earns it, and only with approval;
7. writes a one-screen memo in which every number is filled in by code.

The model drafts bets and memo prose, and is the test subject in the hunch study. It never decides anything.

## 2. Layout (as in the build prompt, plus the validation files)

```
tools/betdesk.py   gate CLI           tools/stats.py      pure math, no I/O
tools/simulate.py  seeded simulator   tools/upworthy.py   validation harness (checks PROTOCOL hash)
tools/model_prices.json (copied from P2, source + date inside)
validation/PROTOCOL.md (registered)   validation/SPLIT.lock   validation/hunch_prompt.txt (before the first call)
workspace/lemlist/ledger.sqlite3, beliefs/vN.json + CHANGELOG.md, bets/<id>/..., memos/<date>/..., banned.json, claims.json
```

## 3. Bet spec (`bet.json`) and the lock

```json
{
  "bet_id": "2026-W48-pricing-clarity",
  "hypothesis": "Small outbound teams reply more to a cold email that leads with a predictable monthly bill than to one that leads with database size.",
  "evidence": ["bill-creep-drives-instantly-switch"],
  "belief_id": "B2-price-predictability",
  "variants": {"A": {"label": "control", "subject": "...", "body": "..."},
               "B": {"label": "challenger", "subject": "...", "body": "...", "claims_used": ["C3"]}},
  "channel": "cold_email",
  "scope": {"segment": "b2b_saas_2_20_reps", "channel": "cold_email", "period": "2026-12..2027-01"},
  "unit": "contact",
  "primary_metric": "reply",
  "guardrails": [{"metric": "unsubscribe", "max_harm_abs": 0.005},
                 {"metric": "negative_reply", "max_harm_abs": 0.01}],
  "baseline_rate": 0.03, "baseline_source": "assumed",
  "mde_relative": 0.5,
  "weekly_volume_per_arm": 1000,
  "max_weeks": 6,
  "checkpoints": [0.5, 1.0],
  "decision_rule": {"p_switch": 0.95, "p_stop": 0.05, "el_max_frac_of_baseline": 0.05,
                    "guard_harm_p": 0.8, "guard_pass_p": 0.2, "decidable_min": 0.6},
  "expected_outcome_lag_days": 7,
  "seed": 4207
}
```

**Validation** runs in code at `bet-new`:
- every field present with the right type;
- `evidence` IDs must exist in P1's lemlist finding list (read-only), and at least one is required;
- `primary_metric` and each guardrail metric must be one of `reply`, `positive_reply`, `click`, `open`, `meeting`, `unsubscribe`, `negative_reply`, `spam_complaint`;
- rates in (0, 1), `mde_relative > 0`, checkpoints rising and ending at 1.0;
- `baseline_source: assumed` is printed as "**ASSUMED baseline**" everywhere it appears.

**Lock:**
- `approve --bet <id> --hash <h>` takes the SHA-256 of the canonical JSON (sorted keys, UTF-8). It writes `LOCK` and a ledger row, and also records the decidability report's hash.
- After that, any byte change to `bet.json` makes every command on the bet fail ("spec changed after lock; make a new bet").
- `import` on an unlocked bet is refused.

## 4. Decidability check (runs before approval)

**Planned sample:**
- for w = 1..`max_weeks`, simulate the locked rule with checkpoints at 50% and 100% of `w × weekly_volume_per_arm`;
- the **planned weeks** are the smallest w where P(SWITCH | true lift = MDE) ≥ **0.8**;
- if no w reaches 0.8, the planned weeks are `max_weeks`;
- the planned sample per arm is w × weekly volume.

**Simulation:** seeded Monte Carlo, 2,000 runs per w by default. Each run:
- draws binomial replies per arm per week at `baseline` and `baseline × (1 + MDE)`;
- applies the rule at each checkpoint (interim: SWITCH or STOP_B or continue; final: also NO_RELIABLE_DIFFERENCE);
- draws guardrails at their baselines, with no true harm.

**Report:**
- the **chance of an answer** = P(SWITCH by the final checkpoint | lift = MDE);
- the planned sample and weeks;
- P(wrong STOP_B);
- the **false-switch rate under A/A**, with the same schedule and 2,000 runs;
- the classic two-proportion n per arm (α = 0.05 two-sided, power 0.8) as a cross-check. Examples, from the formula only:

  | Baseline | Relative MDE | n per arm |
  |---|---|---|
  | 3% | +30% | 6,452 |
  | 3% | +50% | 2,515 |
  | 0.3% (meeting) | +50% | 26,061 |

**Refusal:**
- the bet is refused if the chance of an answer is < **0.6**, unless `--override "<reason>"` is given, which is audited and printed in every memo that mentions the bet;
- the refusal prints concrete fixes, each re-simulated so the suggestion is honest:
  1. the smallest MDE that reaches 0.6, which means a bolder variant;
  2. a higher-volume metric (`reply` instead of `meeting`, with the caveat "replies are not meetings");
  3. the weeks needed at the current volume;
  4. the volume needed if segments are pooled (the belief's scope then widens to match, which is stated).

## 5. Assignment, import, integrity

**Assign:**
- `arm = "A" if int(sha256(f"{bet_id}|{seed}|{contact_id}"), 16) % 2 == 0 else "B"`;
- the seed is stored with the bet, and re-running gives identical arms;
- it prints counts and an SRM p-value;
- `assignment.csv` holds `contact_id, arm`.

**Personal-data refusal**, for contacts and imports alike:
- refuse any column whose name matches `email|e-mail|mail|name|first|last|phone|mobile|tel|linkedin|profile|url|address`;
- refuse any value matching an email regex, a `linkedin.com/in/` URL or a phone-like pattern;
- IDs must match `^[A-Za-z0-9_-]{4,64}$`.

**Import:**
- per-contact CSV columns are `contact_id, arm_sent, sent_at` plus a 0/1 column for each metric;
- arm-level aggregates are accepted but stamped "integrity checks limited";
- column mappings are small JSON files: `generic.json` is tested, and `lemlist.json`, `instantly.json` and `hubspot.json` are stubs labelled **untested**.

**Checks that block a verdict:**

| Check | Rule |
|---|---|
| SRM | chi-square on sent counts vs 50/50; block if p < 0.001 |
| Contamination | `arm_sent ≠ assigned` rows are excluded and counted; block if > 5% |
| Unknown IDs | IDs not in the assignment are excluded and counted; block if any |
| Duplicate sends | the same contact twice; the first is kept, the rest counted; block if > 1% |
| Outcome lag | the checkpoint is not judged until `max(sent_at) + lag ≤ today`, with the flag "outcomes may not have arrived" |

## 6. The judge (`stats.py`, code only)

**Posterior:** Beta(1 + k, 1 + n − k) per arm.

**P(B>A):** the exact closed form, summing over i = 0..a_B − 1 of `exp(lbeta(a_A+i, b_A+b_B) − log(b_B+i) − lbeta(1+i, b_B) − lbeta(a_A, b_A))`. Tests cross-check it against 200k seeded Monte Carlo draws to within 0.005.

**Expected loss of choosing B** = E[max(p_A − p_B, 0)], closed form:

`E[p_A]·h(a_A+1, b_A, a_B, b_B) − E[p_B]·h(a_A, b_A, a_B+1, b_B)`, where `h(a,b,c,d) = P(X>Y)` for X ~ Beta(a,b), Y ~ Beta(c,d).

The expected loss of choosing A is symmetric. Both are cross-checked by Monte Carlo in tests.

**Credible interval:** 90% CrI of p_B − p_A from seeded Monte Carlo (50k draws, seed = bet seed).

**Guardrail harm:** h = P(p_B,g − p_A,g > tolerance), seeded Monte Carlo with 50k draws.
- **harm:** h ≥ 0.8;
- **pass:** h ≤ 0.2;
- **inconclusive:** in between. It blocks SWITCH but doesn't stop B.

**Verdicts**, issued only at a locked checkpoint whose integrity checks pass and whose outcome lag has elapsed:

| Verdict | When |
|---|---|
| `SWITCH` | P(B>A) ≥ 0.95, EL(B) ≤ 5% of baseline, every guardrail passes |
| `STOP_B` | P(B>A) ≤ 0.05, or any guardrail shows harm |
| `KEEP_RUNNING` | interim checkpoint, neither of the above |
| `NO_RELIABLE_DIFFERENCE` | final checkpoint, neither of the above. "Choose on cost or brand. The belief stays unresolved." |

`KEEP_RUNNING` also shows a forecast: draw (p_A, p_B) from the current posterior, simulate the remaining sample, apply the final-checkpoint rule, and report P(SWITCH or STOP_B) over 2,000 seeded runs.

**Between checkpoints:** "interim, no verdict". It shows sent and event counts per arm only. No rates, no leader, and never "B is winning".

**Plain-language line** for every verdict:
- the action;
- "Chance B is actually worse: {1 − P(B>A)}";
- "Expected cost of being wrong: {EL × 1000} replies per 1,000 contacts".

**Calibration (CP2):** measure the A/A false-switch rate with 2 looks at B2B rates (20,000 runs). If it's > 5%, tighten `p_switch` along 0.97 → 0.975 → 0.98 → 0.99 until it's ≤ 5%. The README records both the first and the final rate. `p_stop` is mirrored to 1 − `p_switch`.

## 7. Beliefs (append-only, scoped, earned)

```json
{"id": "B2-price-predictability",
 "statement": "For small B2B SaaS teams on cold email, a predictable-bill message gets more replies than a database-size message.",
 "scope": {"segment": "b2b_saas_2_20_reps", "channel": "cold_email", "period": "2026-12..2027-01"},
 "status": "hypothesis",
 "qualitative_evidence": ["bill-creep-drives-instantly-switch"],
 "experimental_evidence": [],
 "history": [{"version": 1, "status": "hypothesis", "by": "seed", "at": "..."}]}
```

**Status mapping:**

| Verdict | Allowed status |
|---|---|
| SWITCH | `supported` |
| STOP_B | `contradicted` (B worse or harmful) |
| NO_RELIABLE_DIFFERENCE | `unresolved` only |
| KEEP_RUNNING | no change |

**Flow:** `belief-propose --from-verdict <bet>` → `proposals/<hash>.json` → `belief-apply <proposal> --approve <hash>` → `beliefs/v{N+1}.json` + a `CHANGELOG.md` line + a ledger row with the SHA-256 of the file.

**Refusals:**
- a status change with no judged verdict;
- a scope wider than the bet's scope on any of segment, channel or period;
- any status other than `unresolved` after NO_RELIABLE_DIFFERENCE;
- editing an earlier version (hash mismatch).

**Replay:** re-derive every status from the verdict log plus the applied proposals. Report any difference from the latest `vN.json`.

**Seed beliefs** come from the six non-dropped P1 findings. All start as `hypothesis`, with no experimental evidence.

## 8. Drafting, claims, rejections

**Bet drafter** (subagent):
- **input:** P1 finding IDs and text, the beliefs, `claims.json` and `banned.json`;
- **output:** up to 3 bets as JSON;
- **code checks:** finding IDs exist; `claims_used` IDs exist in `claims.json`; the banned-language check passes; then the decidability check.

**Product claims:**
- `claims.json` holds product facts Aryaman approves, each with a source URL, e.g. "Email plan lists unlimited users and senders".
- **Limit:** code can't detect every invented claim in free text. The defences are the banned list and the `claims_used` declaration, and **Aryaman's approval is the real gate**. The README says so.

**`banned.json`** (seed list), drawn from P1's unconfirmed items:
- "credits roll over" / "rollover", until billing confirms;
- "your domains are yours" / "transfer your domains", until legal confirms;
- "no upsell";
- "guaranteed", "#1", "best-in-class".

**Ranking:** decidable bets first, then by the expected effect stated in the hypothesis (MDE). Approval is Aryaman's.

**Rejections:** `reject --bet <id> --reason {unsupported_claim, off_brand, wrong_segment, too_timid, duplicate, other} [--note]`. When the same reason appears twice, it **proposes** a banned or taste rule with the same propose → approve-by-hash → append-only versioned file flow as P2. It is never applied automatically.

## 9. Simulator, memo, ledger, CLI

**Simulator** (`simulate.py`):
- seeded generator of opaque contact IDs and per-contact outcomes;
- defaults: reply 3%, positive reply 1%, unsubscribe 0.5%, negative reply 0.5%;
- the true lift per arm is stored in `truth.json`;
- every file and every memo section built from it carries `SIMULATED (truth known)`.

**Monday memo** (`MEMO.md` + self-contained `memo.html`): mock with placeholders in `review/01-memo-mock.md`.
- **Order:** headline · market changes (P1 finding diffs since the last memo, with receipts) · last verdict, with the "Caught a fake winner" panel · beliefs, changed first · this week's bet for approval · "How we know" fold.
- **Facts:** `facts.json` is built by code only. Each key maps to a value and its source: a ledger row, the stats call and its inputs.
- **Number guard:**
  - the model's prose may contain numbers only as `{{fact:key}}`;
  - after stripping quoted copy variants (between `<<copy>>` and `<</copy>>`, inserted by code), **any digit fails the render**;
  - an unknown key fails;
  - unused facts are allowed.
- **Fake-winner panel:** shown when an interim look's naive leader (higher raw rate) differs from the verdict. "Leader B, verdict KEEP_RUNNING" counts, because the desk declined to crown B.

**Ledger** (SQLite, `journal_mode=TRUNCATE`), with these tables:
- `bets`, `locks`, `decidability`, `assignments`, `imports`, `integrity`, `verdicts`;
- `belief_versions`, `belief_proposals`, `rejections`, `rule_versions`;
- `costs` (step, model, tokens, API-equivalent $);
- `audit` (every override and approval, with its hash).

**CLI** (`betdesk.py --target lemlist ...`): `init · bet-new <file> · decidability --bet · approve --bet --hash [--override] · assign --bet --contacts · import --bet <csv> [--mapping] · status --bet · judge --bet --checkpoint k · belief-propose --from-verdict · belief-apply <p> --approve <h> · beliefs-replay · reject --bet --reason · propose-rules · apply-rule <p> --approve <h> · memo --date · cost --step --model --tokens`.

**Cost:** each model call is logged with its tokens and its API-equivalent $, using P2's price file and 90/10 blend. Aryaman's rule: **no API keys and no paid calls**; models run only as Claude Code subagents on his plan. The $4/$5 guard applies to the API-equivalent figure.

## 10. Reviewer CP0 answers and conditions: where each is handled

| Item | Handled in |
|---|---|
| Q1 erratum window: exact quoted phrase, a pinning test, both counts | `SOURCE.md` (phrase added); PROTOCOL §0 (both counts); CP2 test `test_erratum_window_pins_dates` |
| Q2 seed sensitivity | PROTOCOL §4: pair seeds 22 and 33, min–max spread |
| Q3 remainder-click distributions | PROTOCOL §2 metrics table |
| Q4 cost with and without overhead | PROTOCOL §3 (empty-probe overhead per model) |
| Q5 `.gitignore` / `SPLIT.lock` | unchanged; `SPLIT.lock` now also holds the protocol hash |
| A naive ties | PROTOCOL §2: seeded coin, counted as a pick, tie rate reported |
| B judge can't win by abstaining | PROTOCOL §2: decision rate, wrong-when-speaks, correct calls per 100, naive wrong-pick, plus the fixed headline shape that bans "never wrong" |
| C pre-registration | `validation/PROTOCOL.md`, SHA-256 `7fcb390a…2919`, in `SPLIT.lock`. `upworthy.py` refuses to run on a hash mismatch |
| D hunch extras | PROTOCOL §3: Haiku–Sonnet agreement; H-len and H-emo comparators with a fixed word list |

**Disclosure:** the CP0 probe had already computed decisive and no-clear-truth counts on the **exploratory** split before this registration. That's allowed for the development split. Nothing on the confirmatory split has been read.

## 11. Thresholds for Aryaman to confirm

| Setting | Proposed | Why |
|---|---|---|
| SWITCH: P(B>A) | ≥ 0.95, tightened at CP2 if A/A > 5% | build prompt default; calibrated, not assumed |
| STOP_B: P(B>A) | ≤ 0.05 (mirrors SWITCH) | symmetric |
| SWITCH: expected loss of B | ≤ 5% of baseline | build prompt default |
| Guardrail harm / pass | P(harm > tol) ≥ 0.8 → STOP_B; ≤ 0.2 → pass; between → blocks SWITCH | "pass" needs evidence, not just absence of harm |
| Default guardrail tolerances | unsubscribe +0.5 pp abs, negative reply +1 pp abs | about a doubling of the B2B default rates |
| Decidable if chance of an answer | ≥ 0.6 at the planned weeks | build prompt default |
| Planned weeks | smallest w with power ≥ 0.8 at the MDE, capped at `max_weeks` | standard power target |
| Checkpoints | 50% and 100% | build prompt default |
| Integrity blocks | SRM p < 0.001, contamination > 5%, duplicates > 1%, any unknown ID | build prompt plus a duplicate threshold |
| Simulation runs | decidability 2,000; A/A calibration 20,000 | speed vs precision (±1 pp at 2,000) |

## 12. Demo plan (CP4, `SIMULATED`)

- **Week 1:**
  - bet from `bill-creep-drives-instantly-switch`, reply rate, ASSUMED 3% baseline, MDE +50%, 1,000 per arm per week; that's decidable, and the formula gives 2,515 per arm (about 3 weeks);
  - a second bet from `human-support-is-the-wedge` measured on **meetings** (0.3%), which is **refused**; the suggested fix is to switch to replies or make it bolder;
  - the simulator truth for the approved bet: **no true difference**.
- **Week 2:** interim checkpoint. The naive count favours B, and the verdict is KEEP_RUNNING. The fake-winner panel shows.
- **Week 3:** final checkpoint, NO_RELIABLE_DIFFERENCE. That matches the truth, since B wasn't better. B2 goes to `unresolved` via propose → approve.
- **Honesty:**
  - the demo seed is **chosen** so that B leads at the interim look;
  - the memo says so, and cites how often that happens by chance under A/A, measured at CP2 by the simulator;
  - lemlist's sending volume is an assumption.

## 13. Tests planned (CP2, ≥ 30)

Every item in build prompt §5, plus:
- the erratum window pin;
- the PROTOCOL hash refusal;
- the hypergeometric sampler's mean;
- the binomial sampler's mean and variance (Python 3.10 has no `binomialvariate`);
- the closed-form expected loss against Monte Carlo;
- the guardrail "inconclusive" blocking SWITCH;
- the naive tie coin being deterministic;
- `ASSUMED` shown in rendered output;
- `claims_used` with an unknown ID refused.

## 14. What I'm unsure about

- **0.95 with 2 looks will probably exceed 5% A/A.** Peeking twice inflates the false-switch rate. I expect CP2 to tighten to about 0.97. That's fine, but it slightly lowers power, and the decidability numbers will move.
- **The guardrail "pass" rule may block SWITCH at small volumes.** With unsubscribe at 0.5%, a few thousand contacts may sit in "inconclusive". It's measured at CP2; if it blocks most decidable bets, I'll report it and propose a change at CP2 rather than quietly loosening it.
- **The expected-loss cap barely binds.** At B2B rates it is almost always met once P ≥ 0.95. Its job is mainly as a sanity guard.
- **The demo story is a chosen seed.** That's honest only if disclosed, as planned.

## 15. For the reviewer to check

1. Is the planned-sample definition right? It's the smallest w with power ≥ 0.8, and decidable means chance ≥ 0.6 at that w.
2. The guardrail three-zone rule (≥ 0.8 harm, ≤ 0.2 pass, between blocks SWITCH): right strictness?
3. The validation judge is symmetric, single-look, with the EL cap tied to the pooled sample rate. Is that a fair stand-in for the desk's rule?
4. The number-guard boundary: copy variants inside code-inserted `<<copy>>` markers are exempt. Any hole?
5. Does PROTOCOL §2's "primary t = t_cal, written as an Amendment before the first development run" keep pre-registration honest?
