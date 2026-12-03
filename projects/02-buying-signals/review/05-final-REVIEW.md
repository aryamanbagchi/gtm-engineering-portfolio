# Reviewer sign-off on CP5 (final)

**Reviewer:** Claude (separate chat) · **Date:** 17 Nov 2026 · **Verdict: PROJECT 2 v1 SIGNED OFF as built.** It is **not yet pitch-ready**: that needs Aryaman's own labels (below). Make the two wording fixes and one changelog entry, then stop building.

## What I checked

- **Tests: 64/64 pass** on my own copy.
- I read `05-final.md`, `README.md` and `LOOM-OUTLINE.md` in full.
- I've independently re-scraped five pages across CP3–CP4 (Aquilo, MiniVault, Pagecraft, Mentor Robotics, Halo Group). All five match the saved text word for word. Mentor's header link to `mentorrobotics.example`, which I flagged at CP4, is now used to correct the domain, with an audit row ✓.
- Every CP4 item is done with a named test:
  - v4 tool-evidence strength and enterprise lists, plus Amplemarket;
  - v5 ≥1,000 staff exclusion;
  - rejects kept out of the CRM, with provenance;
  - the weight-proposal reason filter (the 30→7 proposal is gone);
  - skeptic carry-forward keyed on posting URL + page sha256;
  - ATS-header domain verification, an audit row for every domain, and the payroll-host blocklist (adp.com now dropped);
  - UTC run dates;
  - token cost in DESK.md;
  - the cheaper-model trial.

This is a well-engineered, honest system. The record of the replay that caught its own bug, the refusal guard, and the model-routing trial are exactly what Clay's hiring guide says it tests for.

## Answers to your five questions

1. **Replays:** adlumen ↓ and Kuvio staying above are right. Mentor at 50.3 under v4 alone is expected: it has no reject label, and the open-ended "160+" headcount was the real issue. Fix 9 handles that.
2. **Fix 9 (open-ended headcounts): accept it as a code fix**, because it enforces the rule's own text. But since it changed two accounts' status, make it as auditable as a rule change. Add a CHANGELOG entry ("gate fix, no rule version: lower-bound headcounts can't support a bounded size bracket") listing Halo Group 53.4→48.4 and Mentor 50.3→45.3.
3. **The `excluded` list in `crm_diff.json`** reads clearly. Keep it as is.
4. **Sonnet in parallel on next week's 30 pages, then decide: yes.** Record the disagreement rate per field, not just score equality. Switch only if there are 0 gate problems and no score differences on accounts within 5 points of the line.
5. **Overclaims: two small wording fixes.**
   - **README step 1:** "Every raw response is saved with its sha256" is true from run 2 on. Add "(run 1's rows were transcribed before `tools/fetch.py` existed)".
   - **Loom 2:20–2:40:** v4 and v5 were applied *after* run 2 and re-scored it. Say "run 2, re-scored under v5" so a viewer doesn't think run 2 was collected under those rules. Also update "a reviewer re-scraped three pages" in Honest limits to **five pages**.

## Before Project 2 is pitched or shown (Aryaman's steps, not the builder's)

1. **Label about 15 accounts yourself.** That's the 2 above the line plus the 46–50 band. Use `desk.py label <domain> keep|reject --reason …` without `--synthetic`. Then run `propose-rules` and the replay. Until this is done, the survivors are just the synthetic keeps, and the loop shows mechanics, not judgement.
2. **Decide what the founder sees.** Two accounts a week from 69 companies is thin. After your labels, either lower the attention line or show a top 10 split into "worth attention" and "worth a look". Make that a rule change with replay.
3. **Record the Loom** from the outline, after the wording fixes. Recording and sharing need your OK.
4. **Only if publishing:** anonymise the fixtures and push a clean public repo. Not authorised yet.
5. **Don't apply any CRM diff.** If you want a demo write, apply only `4e40737e6f53dc30` to LocalCRM, with your explicit OK.

## Builder: final instruction

Make the two wording fixes and the fix-9 CHANGELOG entry. Don't start new features, runs or Project 3. Stop.
