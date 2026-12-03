# CP4b: Demo fixes and rerun. STOP for review.

**Date:** 18 Nov 2026 · **Responds to:** `review/04-demo-REVIEW.md` (blocking 1–3, required 4–7).
**Rerun:** `bash demo/run_demo.sh` into a fresh `workspace/lemlist`. It took about 1 min and exited 0. The full log is `demo/run_demo.log`.
- The previous workspace was moved to `workspace/_superseded/lemlist-cp4-run-1/`, with its log.
- One intermediate CP4b run (before a wording fix) is in `_superseded/lemlist-cp4b-trial-1/`.
- The old memos are in `review/04-demo-memos/_cp4-run-1/`.

Nothing was deleted. **Every outcome is `SIMULATED (truth known)`; the truth is no difference.**

## Fixes, each with its test (69 tests pass)

| # | Fix | Test |
|---|---|---|
| 1 | **Memo 3 had dropped the final verdict.** The root cause was the "since last memo" window: it used wall-clock `created_at > judged_at` at one-second resolution, and the scripted run judged and rendered within the same second. The windows now use **ledger row order**: each memo stores the highest `verdicts` and `decidability` rowid it has seen. The "honest limits" line now comes from the `imports` table: no outcomes yet, SIMULATED, or real | `test_same_second_verdicts_reach_the_next_memo` (memo, judge and memo in the same second; the interim appears in memo 2 and the final in memo 3); `test_headline_pluralizes_and_counts_proposals` checks "no outcomes yet" |
| 1 | **The two-look line on the final verdict**, built by code from every checkpoint file of the bet: "**Both looks (replies): Interim: B ahead 45–34 · Final: B ahead 93–80 · no reliable difference at either look.** (`SIMULATED`; truth: no difference)". The numbers are facts with their checkpoint-file source | asserted in `test_same_second_verdicts_reach_the_next_memo` |
| 2 | **Belief statements are canonical.** The Belief column is always `beliefs/vN.json`, rendered by code. The `belief_line` model slot is gone | `test_removed_prose_slots_are_refused`; the canonical statement is asserted in the cross-week test |
| 3 | **`headline_sentence` slot removed.** `market_summary` is allowed **only in a week with new market evidence**, and the context asks for that evidence only. With no new evidence, `--context` offers no slot and any prose is refused | `test_context_offers_only_existing_fact_keys`, `test_removed_prose_slots_are_refused` |
| 4 | **Checkpoint wording.** Interim: "1 checkpoint result (keep running)" in the headline and "## Checkpoint 1 of 2: keep running (not a verdict)" as the block title. "Verdict" is used only for final, SWITCH or STOP. The section heading is now "Last bet's result" | cross-week test (`"1 checkpoint result (keep running), 0 verdicts"`, `"keep running (not a verdict)"`) |
| 5 | **`claims_used` is required for both variants**, control included (an empty list is allowed). It's enforced at `bet-new`. **C4 "lemlist includes a lead database"** was added, sourced to the P1 brief's finding 1, which quotes the database page's "650M+ leads". The bet drafter was re-called with the rule (Sonnet, 73,384 tokens): both controls now say "lemlist includes a lead database" and declare `["C4"]`. The "large" adjective is gone | `test_claims_used_required_for_both_variants` |
| 6 | **Pre-declared seed criterion**: B ahead by **≥ 25% relative** at the interim look (1,500 per arm), KEEP_RUNNING there, and NO_RELIABLE_DIFFERENCE at the final. It was written into `demo/choose_seed.py` and hashed before the search: SHA-256 `b03476b4…e16a`, at 2026-11-18T10:49:34Z (`demo/choose_seed.sha256`). The run-1 criterion and result are kept in `demo/demo_seed-cp4-run-1.json` (seed 3, B 39–36) | the search is deterministic; the disclosure is printed by code from `bet.json` → `demo` |
| 7 | **Memo 2 forecast made prominent**, as the second bullet: "**Chance of an answer by the final checkpoint: 45%.** If that is too low for you, decide now whether to extend the test or stop it; the rule itself does not change." | in the regenerated memo 2 |

## The new seed disclosure (code-computed)

- **Seeds tried: 15**, so the first seed meeting the pre-declared criterion was 15.
- **A/A probability of a B lead of at least 25%** at 1,500 per arm with both arms at 3%: **14.4%**. That's 20,000 seeded runs; P(B ≥ 1.25·A and B > A).
- **Memo 2 prints:** "Scripted demo: the outcome seed was chosen from 15 tried so that B led by at least 25% at this look. With no true difference, a B lead that big happens 14.4% of the time at this size (`SIMULATED`)."

## The regenerated memos (`review/04-demo-memos/2026-*`)

- **Memo 1 (23 Nov):** "0 verdicts, 0 belief changes, 1 bet ready for your approval".
  - The bill bet is decidable: 89% chance of an answer, 3 weeks.
  - The meetings bet is refused at 32%, with re-simulated fixes.
  - The **only model prose** is a market-evidence summary of the first memo's 6 findings.
- **Memo 2 (8 Dec):** "**1 checkpoint result (keep running)**, 0 verdicts…".
  - **B 45 vs A 34** (B ahead by 32%). Chance B is worse: 11%. Forecast chance of an answer by the final checkpoint: **45%**.
  - **Fake-winner panel:** a lead this big happens by chance in **26%** of no-difference tests (`SIMULATED`), followed by the archive context line ("about 1 in 8 … this look had about 40 replies per version, where naive error is lower") and the seed disclosure.
  - No model prose: there was no new market evidence.
- **Memo 3 (15 Dec):** "**1 verdict**, 0 belief changes, 0 bets ready, 1 belief change awaiting your approval".
  - **NO_RELIABLE_DIFFERENCE**, with the **two-look line**.
  - B stayed ahead at both looks (45–34, then 93–80; gap chance 34%), yet the truth is no difference. That's the Loom moment: "B looked ahead twice. It wasn't better. The desk never crowned it."
  - The B2 row shows its canonical statement, marked "change proposed", with the approve-by-hash command.
- After the scripted approval: beliefs v2, and **`beliefs-replay` reports no differences**.

**The guard rejection is still shown.** The script replays CP4 run 1's 8 Dec memo-writer attempt, and it is now refused twice over (`headline_sentence` and `belief_lines` are no longer allowed slots). The CP4 doc's 15 Dec semantic-misuse example led to dropping those slots altogether.

## Model calls and budget

| Call | Model | Tokens | API-equivalent |
|---|---|---|---|
| bet-drafter rerun (`claims_used` for both variants) | Sonnet | 73,384 | $0.205 |
| memo-writer, market evidence only (23 Nov) | Haiku | 74,431 | $0.010 |

- All CP4 run-1 calls are still logged in the new ledger as "CP4 run 1 (superseded)".
- Workspace ledger: **$0.47**. Whole of Project 3: **$1.80 API-equivalent**, under the $4 stop. No charge, and 0 tool uses by any subagent.

## Notes for the README (CP5), as the reviewer asked

- **Prose generation is a liability in this design, so it was cut down.** The model writes only a market-evidence summary in weeks with new evidence. Headlines, verdicts and belief statements are code. The model's main job is the bet drafter.
- **Placeholders prove where a number came from, not that it's the right number.** The 15 Dec CP4 example shows this, so a human still reads the memo.
- **The calibration note** (CP2 review change 5) and **false stop next to false switch**.

## What I'm unsure about

1. **B led at both looks** (45–34, then 93–80). That's a stronger fake-winner story than a flip, and the truth really is no difference. But it follows from the chosen seed. The disclosure is next to it with the 14.4% base rate, and the final-look gap chance (34%) is printed too.
2. **The memo 1 market summary is a fair compression of the evidence**, but it is model text in the memo. The guard checks numbers and direction words, not accuracy. It's limited to evidence that week, and a human reads it.
3. **The `demo/*.csv` and `demo/context-*.json` files are git-ignored**, because `run_demo.sh` regenerates them. The drafter and prose JSON files are kept because they're the verbatim model outputs.

## For the reviewer to check

1. `review/04-demo-memos/2026-12-15-MEMO.md`: the verdict block, the two-look line and the canonical B2 statement.
2. `review/04-demo-memos/2026-12-08-MEMO.md`: the checkpoint wording, the forecast prominence and the panel order.
3. `demo/choose_seed.sha256` against the hash in `demo/demo_seed.json` (`choose_seed_sha256`): the criterion was fixed before the search.
4. `demo/run_demo.log`: two expected refusals (the meetings bet, and the replayed prose attempt) and `"differences": []`.
5. Go for CP5.
