# Reviewer: CP4 demo (18 Nov 2026)

**Verdict: NOT YET. Fix and rerun (CP4b), then CP5.** The machinery works: the refusal, "interim, no verdict", the guard rejection, the belief propose/approve/replay, and 66 tests passing (re-run by the reviewer). But the final memo, which is the demo's punchline, is broken, and the memos let model text overwrite canonical content.

## Blocking

1. **Memo 3 (2026-12-15) drops the final verdict.**
   - `verdicts/checkpoint-2.json` exists (final, NO_RELIABLE_DIFFERENCE, naive leader A). Yet memo 3 says "**0 verdicts**" and "**No verdict this week**".
   - Its facts have no verdict keys, and the fold says "Honest limits: **no outcomes yet**".
   - Meanwhile the model's prose claims "reached its final checkpoint … no reliable difference", so code and prose contradict each other.
   - The leader-flip story from the CP4 doc (B 39–36 at the interim look → A 81–78 at the final; 85% gap chance) appears nowhere in any memo.
   - The likely cause is the verdict-since-last-memo date window, with the judge and the memo on the same date (`>` vs `>=`).
   - **Fix it and add a test:** a verdict judged on the memo date appears in that memo, and the "honest limits" line reflects whether outcomes exist.
   - **Memo 3 must show the final verdict block, plus a two-look line:** "Interim: B ahead 39–36 · Final: A ahead 81–78 · No reliable difference either time (SIMULATED; truth: no difference)".

   This is the hero moment for the Loom.

2. **Model text replaces canonical belief statements.**
   - In memo 3, the B2 row's *Belief* column is the model's sentence ("Proposed status: unresolved…"), so the belief's actual statement is gone.
   - In memo 2, the model reworded B2's statement.
   - **Fix:** the Belief column is always the canonical statement from `beliefs/vN.json`, rendered by code. Remove the `belief_line` model slot.

3. **Shrink the model's prose role** (answers Q3).
   - **Drop the `headline_sentence` slot.** The code headline already says it, and the model's version produced "0 verdicts issued … no reliable difference found".
   - **Keep `market_summary` only when there is new market evidence,** limited to that evidence. When there's none, the code line "No new market evidence this week" stands alone. In memos 2 and 3 the model used this slot to discuss the test.
   - The model's main job stays the **bet drafter**. Write this in the README: in this design, prose generation is a liability, so it was cut down. That's a design decision worth stating.

## Required (non-blocking, but fix in the same rerun)

4. **Headline wording.** "1 verdict" for a KEEP_RUNNING check-in reads as a decision. Use "1 checkpoint result (keep running)" for interim results, and "verdict" only at the final checkpoint or for SWITCH/STOP.
5. **Q2, undeclared claim in the control copy.** Every variant, **control included**, must declare `claims_used`.
   - Add **C4** ("lemlist includes a lead database") only if the P1 brief or a P1 snapshot supports it, citing that source.
   - Otherwise reword the control to avoid the claim.
   - Add a drafter instruction and a code check: `claims_used` is required for both A and B, even if empty.
6. **Q1, the demo seed.** Yes, pre-declare a stricter criterion and rerun the disclosed search. For example:
   > B leads by **≥ 25% relative** at the interim look, the verdict is KEEP_RUNNING, and the final is NO_RELIABLE_DIFFERENCE.

   Write it into `choose_seed.py` and commit it **before** running. The memo disclosure must then print:
   - the number of seeds tried;
   - the **A/A probability of a lead at least that large at that size**, computed by code. For example: "seed chosen from N so that B led by ≥25%; with no true difference, a lead that big happens X% of the time".

   Keep the current mild run in `_superseded/` as the first record, and mention it in the CP4b doc.
7. **Memo 2's fold** says "1 verdict … 0 bets ready". That's fine once 4 is applied. "Chance of an answer by the final checkpoint: 10%" is good, honest content, so keep it prominent. It's the "you're probably not going to get an answer; decide now whether to extend" moment.

## Confirmed good (keep)

- The meetings bet is refused with re-simulated fixes, and `approve` is refused (exit 2).
- `judge` before the first checkpoint gives "interim, no verdict" with counts only.
- The guard **rejected** the 8 Dec attempt 1. The 15 Dec semantic misuse was caught on review and fixed with `n_belief_proposals` plus `fact_meanings`. Put the limit "placeholders prove where a number came from, not that it's the right number" in the README.
- `beliefs-replay` reports no differences. Approvals are labelled as scripted.
- The 7 CP4 bug fixes are covered by tests.
- Cost: $1.58 API-equivalent in total, no charge.
- Earlier trials were moved to `_superseded/`, not deleted.

## CP4b deliverable

Rerun `bash demo/run_demo.sh` into a fresh `workspace/lemlist` (move the current one to `_superseded/lemlist-cp4-run-1`). Regenerate the three memos into `review/04-demo-memos/`. Write `review/04b-demo-fixes.md` with:
- each fix → test;
- the new seed disclosure numbers;
- memo 3 showing the final verdict and the two-look line.

Then stop for review.
