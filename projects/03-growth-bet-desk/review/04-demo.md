# CP4: The 3-week lemlist demo (`SIMULATED`). STOP for review.

**Date:** 18 Nov 2026 · **Responds to:** `review/03-validation-final-REVIEW.md`.
**Every outcome is `SIMULATED (truth known)`. The truth: B is not better** (both arms at 3% reply, 1% positive, 0.5% negative, 0.5% unsubscribe). The bets' evidence IDs are real Project 1 findings. Nothing was sent, posted or written to a CRM.

## Reviewer items from CP3, applied

| Item | Where |
|---|---|
| Founder headline, in the reviewer's wording, with the no-clear point second-tier | `VALIDATION.md` (top); the memo's "How we know" fold, built from facts: about 1 time in 8 against about 1 time in 100, with the denominators taken from the frozen results |
| Fake-winner panel: the **simulated gap chance comes first**; the archive line is context only ("…wrong about 1 in 8. This look had about N replies per version, where naive error is lower") | `cmd_memo` (the direction word is chosen by code from the event ratio) |
| Hunch reported as a "ranking hint only (measured about 7 in 10 on consumer headlines); never used in a verdict" | memo fold; `VALIDATION.md` §3 |
| Freeze-file timing note | `VALIDATION.md` §5 |
| `verdict(s)` pluralization (CP2 Q3) | `cmd_memo` (`test_headline_pluralizes_and_counts_proposals`) |

## Run it

```
bash demo/run_demo.sh            # whole demo, about 2 min; refuses if workspace/lemlist already exists
```

The stages are `week1 | week2 | week2memo | week3 | week3memo`. The memo-writer subagent was called between stages, and its verbatim outputs are replayed from `demo/prose-*.json`. `demo/run_demo.log` is the full log of the clean run.

The earlier trial runs were **moved**, not deleted, to `workspace/_superseded/lemlist-cp4-trial-{1,2,3}`. They were superseded by the bug fixes listed below. Only `workspace/lemlist` is the demo of record.

## What happens (from the log of the clean run)

### Week 1 (memo 2026-11-23)

**Drafting:**
- The **bet-drafter** subagent (Sonnet, 73,236 tokens, 0 tools) drafted 2 bets from real P1 findings: `bill-creep-drives-instantly-switch` and `human-support-is-the-wedge`. Its output is saved verbatim in `demo/drafter-output-2026-11-23.json`.
- The drafter wrote the hypothesis and copy only. `demo/build_bets.py` sets the test parameters on the human side.
- **Both drafts passed** the banned-language and claims checks. No natural rejection occurred, and none was planted.

**Bet 1, predictable bill (reply):**
- Decidable: **89% chance of an answer** (`SIMULATED` estimate), 3 weeks, checkpoints at 1,500 and 3,000 per arm. The classic formula gives 2,515.
- A/A at this schedule: false switch 4.6%, false stop 5.3%.
- **Approved by hash.** This is a scripted demo approval, run on your CP4 instruction.

**Bet 2, human expert, measured on meetings (0.3% assumed baseline):**
- **Refused:** 32% chance of an answer.
- Re-simulated fixes:

  | Fix | Result |
  |---|---|
  | Bolder variant | detectable only at +100% (76%) |
  | Measure replies | 99%, with the caveat "replies are not meetings" |
  | Run longer | about 27 weeks |

- The `approve` attempt is refused (exit 2) in the log.

**Assignment:** 6,400 simulated opaque IDs, split by hash; SRM p = 1.0.

### Week 2 (sends on 24 Nov and 1 Dec; memo 2026-12-08)

- **1 Dec, 1,000 per arm:** before the first checkpoint. The `judge` command prints **"interim, no verdict"** with counts only.
- **8 Dec:** checkpoint 1 at 1,500 per arm. **B 39 vs A 36 replies → KEEP_RUNNING.**
  - Chance B is worse: 36% (the rule needs 97%).
  - Forecast chance of an answer by the final checkpoint: 10%.
- **Fake-winner panel:**
  - "A lead this big or bigger happens by chance in **79%** of identical tests with no true difference (`SIMULATED`)."
  - The archive context line: about 10 clicks per version → wrong about 1 in 8; this look had about 38 replies per version, "where naive error is lower".
  - The scripted-demo disclosure: "seed chosen (3 seeds tried) … B leads at the interim look 46% to 49% of the time under no true difference".

### Week 3 (memo 2026-12-15)

- **Final, 3,000 per arm: A 81 vs B 78 → NO_RELIABLE_DIFFERENCE.** "Choose on cost or brand. The belief stays unresolved." That matches the truth: B is not better.
- **The raw leader flipped from B to A** between the looks. The panel shows it with an 85% chance of a gap that size.
- **Belief:**
  - `belief-propose` produced `B2-price-predictability`: hypothesis → **unresolved**, in the bet's scope;
  - memo 3 shows it as "needs your approval", with the hash;
  - `belief-apply --approve <hash>` (scripted demo approval) → beliefs v2;
  - **`beliefs-replay`: no differences, no problems.**

## Model calls and the number guard (all logged with `cost`)

| Call | Model | Tokens | API-equivalent | Outcome |
|---|---|---|---|---|
| bet-drafter, week 1 | Sonnet | 73,236 | $0.205 | 2 bets, both passed the checks |
| memo-writer, 23 Nov | Haiku | 74,589 | $0.010 | passed the guard; rendered |
| memo-writer, 8 Dec, attempt 1 | Haiku | 73,757 | $0.010 | **rejected by code**: it used `{{fact:n_findings}}`, which doesn't exist that week. The first message was "unknown fact key"; after the context fix it is "not allowed in this slot". The script replays it and shows the refusal |
| memo-writer, 8 Dec, attempt 2 | Haiku | 74,204 | $0.010 | passed; rendered |
| memo-writer, 15 Dec, attempt 1 | Haiku | 74,305 | $0.010 | **passed the guard but was rejected on human review**: it used `n_belief_changes` ("applied") for a *proposed* change, so it would have read "0 belief change awaits your approval". Never rendered |
| memo-writer, 15 Dec, attempt 2 | Haiku | 74,602 | $0.010 | passed; rendered |

- This demo: **$0.26**.
- All of Project 3 so far, including validation: **$1.58 API-equivalent**, under the $4 stop. No charge.
- Every subagent reported 0 tool uses.

**What the 15 Dec rejection shows:** the number guard proves every number *comes from* `facts.json`. It can't prove the model used the *right* fact. The fix was:
- a new fact, `n_belief_proposals`;
- the context now gives each fact's meaning (`fact_meanings`);
- the code headline itself states "1 belief change awaiting your approval".

That's a real limit, and it belongs in the README: placeholder *semantics* still need a human read.

## Bugs found and fixed during CP4 (each came from running the demo)

1. `memo --context` offered `n_findings` in weeks where that fact doesn't exist. Now only existing keys are offered and allowed. Test: `test_context_offers_only_existing_fact_keys`.
2. Copy containing newlines broke the memo bullets. Copy is now whitespace-normalized.
3. `plain.unit` said "replys"; now "replies".
4. A belief with a *pending* proposal wasn't listed first. It is now first, marked "change proposed".
5. The final-look panel had no gap chance, because `judge` only stored it for interim looks. The memo now computes it with the same seeded formula.
6. A refused bet would have reappeared in every later memo. It is now shown only in the memo of the week it was assessed.
7. The $4 stop only counted the workspace ledger. It now also adds `validation/hunch/costs.json`.

**Tests: 66 pass** (`python3 -m unittest discover -s tests`, about 26 s).

## What I'm unsure about

1. **The fake-winner moment is mild.** The pre-stated seed criterion was "B leads at the interim look with KEEP_RUNNING, and the final is NO_RELIABLE_DIFFERENCE". The first seed that met it (seed 3) gives a lead of only 39 to 36 (79% by chance). I didn't search for a more dramatic seed, because that would be moving the goalposts. If you want a bigger lead for the Loom, say so, and I'll **pre-declare** a stricter criterion (for example "B ahead by at least 20%"), rerun the disclosed search, and print the new number of seeds tried.
2. **The control copy makes an undeclared claim.** The drafter's control says "access to a large lead database". It isn't in `claims.json`, and code can't detect claims in free text (only declared `claims_used` IDs are checked). I left it as drafted and am flagging it: the human approval is the gate. Should I add a claim, C4 "lemlist includes a lead database" (source: P1 brief, finding 1), or have the control reworded?
3. **The memo writer's headline sentence often repeats the code headline.** It's harmless, but memo 3's "1 verdicts issued" is clumsy. Should the headline slot be dropped and the model limited to the market summary and belief lines?
4. **Approvals in the demo are scripted.** They're labelled as such in `run_demo.sh` and the audit table. In real use each one is your decision.

## For the reviewer to check

1. `review/04-demo-memos/2026-12-08-MEMO.md`: the panel order (simulated gap chance first, archive line as context with the gap named, demo-seed disclosure with the A/A base rate).
2. `review/04-demo-memos/*-facts.json`: every number in the memos traces to a fact with a source. The render fails on a stray template digit.
3. `demo/run_demo.log`: the meetings refusal, "interim, no verdict" on 1 Dec, the rejection of the 8 Dec attempt 1, and `beliefs-replay` with no differences.
4. `demo/choose_seed.py` and `demo/demo_seed.json`: the seed search is disclosed, with the criterion fixed in code before the search.
5. Go for CP5 (README, CLAUDE.md, skill, Loom outline, root status lines, the `03-campaign-studio` status line).
