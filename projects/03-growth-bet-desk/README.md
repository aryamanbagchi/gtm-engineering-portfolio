# Growth Bet Desk (Project 3)

**Small startups fool themselves with A/B tests.** They call winners on a handful of replies, peek until something looks good, and trust a hunch about which message will win. This desk turns market evidence into **one decidable bet a week**, splits the audience fairly, judges results with a **pre-registered rule written in code**, and changes what the company believes only when the evidence earns it.

**Measured on the Upworthy archive's confirmatory split** (17,806 real A/B tests; 1,333 had a clear winner at startup-sized samples), in one frozen run (details below):

> On real A/B tests of US consumer news headlines (Upworthy, 2013–15), at startup-sized samples (about 10 clicks per version), picking the leader crowned the wrong winner about **1 time in 8**. The desk's verdicts were wrong about **1 time in 100**, because it says "not yet" instead of guessing, and it refuses tests too small to answer before you run them.

- **The trade:** out of 100 tests with a known winner, naive picking gets 88 right and 12 wrong. The desk gets about 36 right, under 1 wrong, and says "not yet" 63 times. It trades decisions for reliability. That's worth it when acting on a wrong winner is costly: rewriting the homepage, retraining sales, or killing a channel.
- **The refusal:** a test that can't give an answer is refused *before any email is sent*, with fixes the desk has re-simulated. In the demo, a "book a meeting" bet had only a 32% chance (`SIMULATED` estimate) of ever answering. The desk offered three fixes: measure replies (99%), make the change bolder (+100% lift needed), or run it for 27 weeks.
- **Second tier:** on tests with no clear winner, the "pick the leader" rule always names one. The desk did 10% of the time, and that's an upper bound.

**Status (18 Nov 2026):** built through CP5. 70 tests pass. One frozen validation run. A 3-week **`SIMULATED`** lemlist demo with 3 memos. **Nothing has been sent, published or written to a CRM.** Outcomes in the demo are simulated, with a known truth.

## The Monday memo: what the founder gets

Three memos from the demo, all `SIMULATED`. **The memo dates (23 Nov, 8 Dec and 15 Dec 2026) are a simulated calendar:** the demo was run on 18 Nov 2026, so two of the dates are after the day it was built, and no week actually passed between them.
- [`2026-11-23`](review/04-demo-memos/2026-11-23-MEMO.md): one bet ready to approve, one refused as undecidable.
- [`2026-12-08`](review/04-demo-memos/2026-12-08-MEMO.md): checkpoint 1, "keep running (not a verdict)", with the fake-winner panel.
- [`2026-12-15`](review/04-demo-memos/2026-12-15-MEMO.md): the final verdict.

Memo 3's punchline, as the code printed it:

> **Both looks (replies): Interim: B ahead 45–34 · Final: B ahead 93–80 · no reliable difference at either look.** (`SIMULATED`; truth: no difference)

B looked ahead twice. It wasn't better. The desk never crowned it.

**Every memo has:**
1. a headline count;
2. what changed in the market (real Project 1 findings, with receipts);
3. the last bet's result in plain language: the chance B is actually worse, and the expected loss of switching per 1,000 contacts;
4. a "Caught a fake winner" panel whenever the raw leader differs from the verdict. It leads with the simulated chance of a lead that size under no true difference, then gives the archive comparison as context;
5. what we believe now, with each belief's scope and status, and any change awaiting approval with its hash;
6. this week's bet: hypothesis, the belief it tests, evidence IDs, both variants, chance of an answer and weeks needed;
7. a "How we know" fold: statistics, integrity checks, calibration, validation, cost and honest limits.

Every number in a memo is a `{{fact:…}}` resolved from that memo's `facts.json`, and each fact carries its source.

## Run it

```
cd projects/03-growth-bet-desk
python3 -m unittest discover -s tests -v     # 70 tests, standard library only (Python 3.10+), about 30 s
python3 tools/upworthy.py check              # protocol, data and calibration hashes against validation/SPLIT.lock
                                             # (prints "MISSING OR CHANGED" for development and final_run until you download the CSVs: see data/upworthy/SOURCE.md)
bash demo/run_demo.sh                        # the 3-week SIMULATED lemlist demo -> workspace/lemlist/memos/ (about 1 min)
```

- `run_demo.sh` replays the saved, verbatim model outputs in `demo/` (bet drafter, memo writer), so the demo is reproducible without new model calls.
- It refuses to run if `workspace/lemlist` exists. Move the old one to `workspace/_superseded/` first.
- The full log of the run behind these memos is `demo/run_demo.log`.

**The weekly loop** (`tools/betdesk.py --target <slug> …`; the full list is in `CLAUDE.md` and `.claude/skills/growth-bet-desk/SKILL.md`):

```
bet-new <bet.json> → decidability --bet <id> → approve --bet <id> --hash <h>      (refused below a 60% chance of an answer)
assign --bet <id> --contacts <csv> → import --bet <id> <results.csv> → judge --bet <id>
belief-propose --from-verdict <id> → belief-apply <proposal> --approve <h> → beliefs-replay
memo --date <YYYY-MM-DD> [--prose <file>]
```

## Method

**The judge** (`tools/stats.py`, pure code):
- Beta(1,1) prior per arm. P(B>A) in closed form. Expected loss of choosing each arm in closed form, cross-checked by Monte Carlo in tests.
- **SWITCH:** P(B>A) ≥ **0.97**, the expected loss of B ≤ 5% of the baseline, and every guardrail *passes*. A guardrail passes when P(harm > tolerance) ≤ 0.2.
- **STOP_B:** P(B>A) ≤ 0.03, or any guardrail shows harm, meaning P(harm > tolerance) ≥ 0.8. A guardrail in between blocks SWITCH but doesn't stop B.
- Otherwise **KEEP_RUNNING** at an interim checkpoint, with a forecast chance of an answer by the final one, or **NO_RELIABLE_DIFFERENCE** at the final checkpoint: "choose on cost or brand; the belief stays unresolved".
- Verdicts come only at locked checkpoints (50% and 100% of the planned sample). Between them the desk shows counts only: no rates, no leader.

**Calibration** (`validation/calibration.json`, `SIMULATED`):
- With two looks, the build prompt's default of 0.95 gave **7.7–7.9% false switches** and **7.8–8.2% false stops** under no true difference.
- The pre-registered ladder tightened the threshold to **0.97**: **4.7–4.9% false switch, 4.7–5.0% false stop**. The largest false stop, 5.02%, has a 95% CI of 4.7–5.3%, and `p_stop` stays at 0.03.
- The calibration **excludes guardrails, as registered**, because they can only lower false switches. With guardrails on at the demo schedule, A/A gives **4.5% false switch and 5.0% false stop**.

**Decidability (before approval):**
- A seeded simulation of the locked rule at the bet's baseline, MDE, weekly volume and checkpoints.
- Planned weeks are the smallest giving 80% power, capped at `max_weeks`. The bet is **refused below a 60% chance of an answer** unless an `--override` reason is given, and the override is audited.
- The classic two-proportion sample size is shown as a cross-check. Refusals come with re-simulated fixes: a bolder variant, a higher-volume metric (with its caveat), a longer window, or pooled segments.

**Fair split and integrity:**
- Arms come from a seeded hash of (bet, contact).
- **Personal data is refused**: email, name, phone and profile columns or values. Contacts are opaque IDs only.
- **Checks that block a verdict:**

  | Check | Blocks when |
  |---|---|
  | Sample-ratio mismatch | p < 0.001 |
  | Contamination | above 5% (those rows are excluded) |
  | Unknown IDs | any (the first 5 are listed) |
  | Duplicate sends | above 1% (the first send counts) |
  | Outcome lag | the expected lag has not elapsed |

**Beliefs:**
- Append-only, hash-checked versions. Each is scoped by segment, channel and period, with P1 qualitative evidence kept separate from experimental verdicts.
- A status changes only from a judged verdict, and only to the status it allows:

  | Verdict | Status |
  |---|---|
  | SWITCH | supported |
  | STOP_B | contradicted |
  | NO_RELIABLE_DIFFERENCE | unresolved |

- The scope can't be widened beyond the bet's scope. Changes go through **propose → approve by hash**. `beliefs-replay` re-derives every status from the verdict log.

**Bets and the belief they test:**
- Each bet cites real P1 finding IDs and names one belief. Under the hypothesis, the memo and `bet-new` print "**Tests belief B2:** <canonical statement>".
- **Whether a hypothesis really tests that belief is a human judgement made at approval.** Code can't check it.

## Validation: the honest proof (`validation/VALIDATION.md`)

- **Pre-registered:** `PROTOCOL.md` plus Amendments 1–2, hashed into `SPLIT.lock` before any study code read outcomes. A CP0 feasibility probe had already counted pairs on the exploratory split; that is disclosed in `review/01-design.md`.
- **Splits:** development on the archive's exploratory split, then **one** frozen run on the confirmatory split, under freeze rules hashed before the run.
- **Erratum:** tests in the 2024 randomization-erratum window (25 Jun 2013 to 10 Jan 2014, ±1 day) were dropped.
- **Sampling:** founder-size samples are drawn **without replacement**, and truth is computed **only from the held-back remainder**.
- **Seeds:** every pre-registered seed-11 number is printed with its range across three seeds.

**Fake-winner study** (confirmatory):

| Clicks per arm | Naive wrong | Desk speaks | Desk wrong when it speaks | Desk declares on no-clear tests |
|---|---|---|---|---|
| about 10 | 12% (12–13%) | 37% (32–37%) | 5 of 491, 1.0% (0.8–1.3%) | 10% (upper bound) |
| about 3 | 22% (22–25%) | 11% (11–12%) | 5 of 205, 2.4% (0.5–2.4%) | 4% |
| about 1 | 35% (33–35%) | 4% (3–4%) | 9 of 72, 12.5% (2–14%) | 2% |

- At about 1 click per arm, even the desk's rare verdicts were wrong about 1 time in 8. That's why tests that small are refused.
- **The final contradicted development and is reported as it is.** Development showed naive wrong at 20%; the confirmatory run, on 4.7× more pairs, showed 12%.

**AI-hunch study** (200 confirmatory pairs, same image, different headline):

| Picker | Accuracy (95% CI) |
|---|---|
| Sonnet | **71.5%** (65–77%); it leaned towards the second headline, 36% "1" answers against 47.5% in the truth |
| Haiku | **63.0%** (56–69%) |
| "More emotional words" rule | 59.5% |
| "Longer headline" rule | 51.5% |

- Both models agree on 61.5% of pairs.
- The headlines may be in the models' training data, and the pairs were chosen because they have big gaps.
- **An AI hunch at about 7 in 10 is a ranking hint, not a verdict.** Sonnet picked the winning headline 71.5% of the time on 200 consumer headline pairs. That can help pick *which bet to test first*. It never decides a winner, and the desk's verdicts are wrong about 1 in 100.

## Design decisions (and why)

1. **Code judges; the model only drafts.** The model has exactly two jobs in the product:
   - the **bet drafter**: hypothesis and copy from P1 finding IDs. Each variant, control included, must declare its `claims_used` from an approved claims list, and drafts pass a banned-language check;
   - a **market-evidence summary**, written only in weeks with new market evidence.

   Decidability, assignment, integrity, statistics, verdicts, beliefs and rendering are all deterministic code: same inputs and seed, same outputs.
2. **Model prose is a liability, so it was cut down.** The CP4 demo showed why: a model-written headline contradicted the code's verdict count, and model belief lines replaced the canonical statements. Headlines, verdict lines and belief statements are now code-only. The guard refuses any other prose slot.
3. **Placeholders prove where a number came from, not that it's the right number.** The number guard rejects:
   - digits, number words ("twice", "majority") and quantity patterns;
   - win/lose words when no SWITCH or STOP verdict exists;
   - unknown fact keys;
   - any digit in the code template outside a fact.

   In CP4, though, a draft passed the guard and still used the "applied belief changes" count for a *proposed* change. That's why a human reads the memo, and why each fact now comes with its meaning.
4. **No peeking, no moving goalposts.** Specs are locked by hash before any data. Verdicts come only at checkpoints. Thresholds were calibrated, not assumed. The validation was pre-registered, run once and frozen. Even the demo's seed criterion was hashed before the search.
5. **The AI hunch is measured, not trusted.** It's reported as a ranking hint with its measured accuracy, and kept out of verdicts.

## Mapped to GTM-engineering hiring criteria (e.g. Clay)

The criteria come from Clay's published hiring guide, *How to Hire a Go-to-Market Engineer for the Agentic GTM Era* (https://www.clay.com/blog/how-to-hire-a-go-to-market-engineer-agentic-gtm). The same post includes Clay's take-home assignments.

| Criterion | Where it shows |
|---|---|
| Systems thinking | One loop: evidence → bet → decidability → fair split → integrity → judge → belief → memo. Each step has a gate, and the ledger keeps an audit trail |
| AI versus fixed rules | The AI drafts and summarises; fixed, calibrated rules decide. The hunch study measures where AI judgement stops being good enough (about 7 in 10 against about 1 in 100) |
| Human in the loop | Approve by hash for bets and belief changes; overrides are audited; rejections → *proposed* rules, never auto-applied; the bet-belief link is judged by a human |
| Guardrails | Unsubscribe and negative-reply guardrails with a three-zone rule; the decidability refusal; the integrity blocks; the PII refusal; banned language; the claims list; the number guard |
| Cost-aware routing | Measured, not guessed. Per correct hunch pick, Sonnet cost about $0.0059 against Haiku's $0.00035, about 17× more for +8.5 points of accuracy. Per-call overhead (about 71k tokens) dominates, so batching matters more than the model. Drafting uses Sonnet; short constrained prose uses Haiku |
| Defending choices | Every threshold and its measured consequence is in the review trail (`review/00`–`05`), including the numbers that went against the desk |

## Honest limits

- **Demo outcomes are simulated**, with a known truth. No live test has been run, and no message was sent.
- **The validation archive is US consumer media from 2013–15** (headline clicks), not B2B email replies. Event counts per arm are comparable; buyers are not.
- **The hunch study may be affected by training data:** the headlines are public. The pairs were selected for decisive gaps.
- **The demo seed was chosen and disclosed.** The criterion (B leads by at least 25% at the interim look) was hashed before the search; 15 seeds were tried; the A/A base rate for that lead is 14.4%.
- **Demo approvals are scripted** and labelled as such. In real use each approval is Aryaman's decision.
- **Baselines are assumed** (and flagged ASSUMED) until real history exists. The lemlist, Instantly and HubSpot import mappings are **untested stubs**.
- **Code can't catch invented claims in free text**; it checks only the declared `claims_used`. Human approval is the real gate.
- **One reviewer** (a separate Claude chat) checked every checkpoint. There has been no independent human statistical review.

## Cost

All model use for Project 3 (validation probes and hunch study, bet drafting, memo writing, including superseded CP4 run-1 calls) comes to **$1.80 API-equivalent** at list prices with a 90/10 input/output blend (`tools/model_prices.json`, copied from P2).
- **No API key was used and nothing was charged.** The models ran as Claude Code subagents on Aryaman's plan.
- Every call is logged with its tokens: `validation/hunch/costs.json` and the workspace ledger's `costs` table.
- Firecrawl: 0 credits.

## Layout

```
tools/betdesk.py      gate CLI: bets, decidability, lock, assign, import, judge, beliefs, rules, memo, cost (stdlib)
tools/stats.py        pure math: closed-form P(B>A) and expected loss, guardrail quadrature, Wilson, samplers, the rule
tools/simulate.py     seeded simulator (SIMULATED, truth known): decidability, calibration, forecast, demo outcomes
tools/upworthy.py     validation harness (checks the PROTOCOL hash, erratum, pairs, fake-winner, hunch, single final run)
tools/guard_words.json, tools/mappings/, tools/model_prices.json
seeds/lemlist/        seed beliefs (from P1 findings), approved claims with sources, banned language
validation/           PROTOCOL.md, SPLIT.lock, calibration.json, FREEZE_RULES.md, final/, hunch/, VALIDATION.md
demo/                 run_demo.sh, verbatim model outputs, the disclosed seed search, run log
review/               checkpoint notes CP0–CP5 and the reviewer's feedback; review/04-demo-memos/ (the 3 memos)
workspace/<slug>/     ledger.sqlite3 (TRUNCATE journal), beliefs/, rules/, bets/, memos/ (git-ignored)
data/upworthy/        the downloaded archive (git-ignored) + SOURCE.md
```

## Attribution

- **Data:** J. N. Matias, K. Munger, M. Aubin Le Quere and C. Ebersole (2021). *The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media.* Scientific Data 8:195. https://doi.org/10.1038/s41597-021-00934-7. Licence **CC BY 4.0**, from https://osf.io/jd64p/.
- **Correction:** Author Correction (2024), Scientific Data 11:765, https://doi.org/10.1038/s41597-024-03600-w. The erratum window is applied as described in `data/upworthy/SOURCE.md`.
- **Reused patterns:** the gate CLI, append-only hash-checked versions, approve-by-hash, cost logging and the SQLite `journal_mode=TRUNCATE` pattern come from Project 2 (`projects/02-buying-signals/tools/desk.py`). They were re-typed with a comment, and P2 is unchanged. Bet evidence comes from Project 1's lemlist findings, read-only.
