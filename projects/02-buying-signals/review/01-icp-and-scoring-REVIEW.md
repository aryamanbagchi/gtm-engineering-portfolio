# Reviewer feedback on CP1 (ICP, scoring and schema)

**Reviewer:** Claude (separate chat) · **Date:** 16 Nov 2026 · **Verdict: APPROVED WITH CHANGES. Apply the points below, then Aryaman confirms the ICP and you start CP2.**

## What I checked

- I read `01-icp-and-scoring.md` and `ICP.draft.json` in full, plus the new snapshots [13] Kuvio and [14] ClearLedger.
- **I recomputed the maths independently, and every number matches.**
  - Kuvio: age 2 d → 0.5^(2/30) = 0.9548; hiring 28.6, tool 7.6, signal 36.2, fit 32, **total 68.2 ✓**
  - ClearLedger: age 12 d → 0.5^(12/45) = 0.8312; leader 15.0, fit 20, **total 35.0 ✓**
  - Edge cases ✓: Glassdoor approximate 21.7 × 0.8 = 17.4; Ember 7.5 + 2.0; Mosaiq 11.5.
- The quotes are verbatim in the snapshots, and ClearLedger's quote names the COO by title only, with no person stored. All review points from CP0 were applied correctly.

This is careful work: honest unknowns, real examples for every reason code, and the uncertainty stated clearly.

## Must fix before CP2

1. **One line of evidence is being counted twice.** Kuvio's tool line ("Apollo, Lemlist, Instantly o similar") earns +6 fit (`uses_outbound_tooling`) **and** +7.6 signal (`tool_named`). That's 13.6 points from one sentence. Fix it so each quote counts toward at most one fit rule *and* at most one signal component. Simplest option: `uses_outbound_tooling` (fit) may use only evidence from the company's own site or a different post. When the only evidence is the same job post, it counts as `tool_named` only. Kuvio then becomes fit 26, score 62.2, which is still clearly strong. Show this recalculation in CP2's fixture test.
   - `outbound_motion` and `multichannel_need` sharing one quote is acceptable: they test different things (doing outbound vs. how many channels). Write that exception into the rule text so it's a stated decision, not an accident.
2. **The scrape budget decides who can be ranked, so make that explicit.** Fit needs a snapshot, but there are at most ~30 scrapes per run against an expected 60–90 deduped companies. Add a cheap **pre-rank** step: order candidates by signal score from the search rows alone (no fit), scrape only the top N within the budget, and give everyone else status `not_evaluated_budget`. Show them as a count in DESK.md ("41 candidates not evaluated this run: budget"), never as dropped. Without this, accounts silently fall off for budget reasons and the output looks more complete than it is.
3. **Make rounding deterministic.** "Rounded to 1 decimal" must mean `Decimal` with `ROUND_HALF_UP` at each contribution, then summed. Python's `round()` uses banker's rounding and would break the determinism test on .x5 values. Add a test with a value that lands exactly on .x5.
4. **Extend the blocked-host list** with other common applicant-tracking and job sites: `bamboohr.com`, `recruitee.com`, `teamtailor.com`, `personio.de`/`personio.com`, `breezy.hr`, `jazzhr.com`, `wellfound.com`, `workatastartup.com`, `ycombinator.com`, `welcometothejungle.com`, `otta.com`, `builtin.com`. Match on the registrable domain after normalising, so `jobs.ashbyhq.com` → `ashbyhq.com` is blocked.

## Answers to your five questions

1. **Recalculation:** yes, the numbers follow (see above). Only must-fix 1 changes Kuvio.
2. **Kuvio and "Apollo, Lemlist, Instantly o similar": correct, not an existing customer.** Do add a neutral flag `mentions_lemlist: true` on the account. The founder will want to see "this team already knows us" in the table. It's a useful hook, not an exclusion.
3. **Leader-only accounts like ClearLedger: keep them ranked.** A Head of Sales posting at a confirmed B2B outbound team is a real moment. ClearLedger landing at 35, below the 50 line, is the right outcome: visible, but not "worth attention". No Watch list needed.
4. **Weights and half-lives: sensible relative to each other. Keep 90 days for hiring.** A role still open after 137 days (ShadeRack) isn't a fresh buying moment, and under decay it would only be worth 1.3 points anyway. `signal_expired` with the evidence shown is honest.
5. **Blocked hosts:** add the list in must-fix 4. `company_unresolved` is right for icims/workday rows with no employer. Don't spend credits resolving them in v1.

## Your "unsure" list: my calls

1. **Size unknown:** leave it for v1 and say so in the README. Effective fit ceiling ~36 is fine.
2. **Negation check:** yes, add ES/FR/DE/PT negators to the copied quote gate ("nunca", "sin", "ni", "pas", "jamais", "sans", "nicht", "kein", "nie", "não", "nunca") with a test per language. Note where the code came from and what changed.
3. **Thresholds are judgment calls:** fine. Say so in the README. CP4 is where they get corrected.
4. **Known-customer domains:** confirm the three domains cheaply at CP2 (one company-page check each, or ask Aryaman). Until confirmed, mark them `inferred` in rules.
5. **Agencies dominating:** the caps handle it. At CP3, report how many ranked accounts are agencies, so we can see it rather than guess.

## Minor

- The page "similar jobs" sidebar (ClearLedger [14] lists other companies): the extractor must ignore sidebar and related-jobs blocks. Add a fixture from [14] to test that Referral Co or JobGrid never get attributed to ClearLedger.
- Angle line for Kuvio: fine and appropriately conditional. For ClearLedger, `no_angle` is the honest choice. Keep it.
- `tool_named` tools list: drop the "Lemlist (only inside an 'or similar' list)" entry from the competitor tools. lemlist mentions are handled by `mentions_lemlist` and `probable_existing_customer` only, so they never add score.

## For Aryaman: what you're confirming

Recommendation: **confirm the ICP with the four must-fixes above.** It matches lemlist's brief (small B2B outbound teams and lead-gen agencies), and its numbers are explainable. The only real judgement calls (thresholds 15/20/30, weights 30/18/12) are flagged as uncalibrated and get revisited in the learning loop.

## What I want to see at CP2

- `desk.py`, `crm.py` and tests passing on **clearly labelled fixtures** built from the real `_feasibility/` rows (Kuvio recalculated after fix 1, ClearLedger, InnerScale, ShadeRack, Hilton Head, Pavilo, the Citadel ×4 merge, `pr.report`).
- A test for each of: must-fixes 1–3, the sidebar attribution, a negator per language, and `crm-apply` refusing without the hash.
- The determinism test run twice, with identical output shown.
- Credit and scrape budget accounting visible in a fixture DESK.md, including the `not_evaluated_budget` count.
