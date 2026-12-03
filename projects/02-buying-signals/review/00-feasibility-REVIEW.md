# Reviewer feedback on CP0 (feasibility)

**Reviewer:** Claude (separate chat) · **Date:** 16 Nov 2026 · **Verdict: APPROVED WITH CHANGES. Go to CP1 after applying the points below.**

## What I checked

- I read `review/00-feasibility.md` in full.
- I spot-checked the raw files. [05] InnerScale `posted_at` 2022-06-24 and Pavilo with no company field are real. [11] the "Harbour Town Hilton Head" row is real, and the Head of Sales rows are dated with board status `open`. [12] is HubSpot read-only, with no name or email stored.
- I compared the plan against lemlist's own brief and COMPANY.md.

This was a good checkpoint. Every number traces to a saved raw file. Credits are reported honestly, including the ones whose cost is unknown. You stopped at the gate, made no CRM writes, and handled personal data carefully. Keep this standard.

## Must fix before CP1

1. **Don't exclude outbound/lead-gen agencies by default. They're lemlist buyers.** lemlist's brief (line 5) names "lead-gen agencies" in its audience, and COMPANY.md says it is "sold to … agencies". Split the agency rule in two:
   - `staffing_on_behalf`: staffing or recruiting marketplaces posting for **unnamed clients** (Pavilo, Hustlr). Exclude, because the real company is unknown.
   - `outbound_agency`: lead-gen or outsourced-SDR agencies hiring for **themselves** (InnerScale-type). **Keep, and let ICP fit score them.** They may be among the best-fit accounts.
   - InnerScale should still drop, but because of its 2022 date (`stale_or_evergreen`), not because it's an agency. Make the reason codes show that.
2. **`sales_leader_hiring` needs a fit gate, or it floods the list.** The [11] sample includes hospitality/MICE (QRT Group), apparel (Alpine Merino) and a software-services shop. An open Head of Sales role only matters for lemlist at a B2B company that sells, and plausibly prospects, outbound. Let it count only when `fit_score` passes a minimum. Weight it below `hiring_outbound`.
3. **Inferred domains are not facts.** A domain taken from a board slug (`jobs.ashbyhq.com/pervado`) or from a provider must carry `domain_source: board|provider|inferred_slug|search`. An `inferred_slug` domain caps the account's signal score (as the undated-signal cap does) until it's verified. Add a blocklist of press-release and aggregator hosts (`pr.report`, newswire sites, `indeed.com`, etc.) that can never be an account domain.
4. **Put the credit cost in the run log, not just the call count.** One `jobs_search` cost 36 credits [11], and feasibility alone used 148+. Aryaman set no weekly cap, so add a *per-run credit guard*: stop collecting at about 300 credits, finish scoring with what you have, and print "stopped at credit guard". Log credits per step in `DESK.md`'s cost section.

## Answers to your five questions

1. **Swapping "new sales leader" for "open Head/VP of Sales posting": yes, approved.** It's dated, company-level and holds no personal data, and the founder test doesn't need a person's name. Apply fix 2 above.
2. **Credits: keep all three types, but build funding last and make it cheap.** Use at most one Fireround page (50 rows) per run in v1. If the budget gets tight, cut funding first, not hiring.
3. **Funding counts as a bonus only.** It adds points only to an account that already has `hiring_outbound` or `sales_leader_hiring`, or that passes fit with a high score. A funded company with no other signal goes to a "watch" list, not the ranked list. Your own sample (about 1/3 B2B software fit, "has money" is not the same as "does outbound") supports this.
4. **A post naming lemlist:** don't score it, but don't hide it either. Put it in a small "Probably already lemlist customers" section with the evidence link. That's useful to the founder (expansion or retention, not new business) and costs nothing. Use reason code `probable_existing_customer`.
5. **Spot checks done**, see above. The false-positive examples are real.

## Smaller points (handle during the build)

- **Title false-positive rules** should be a tested list in code (radio "SDR", place names like "Hilton Head", inbound-only SDR, "Enablement … SDR"), each with a test case taken from these raw files.
- **Dedupe the same role posted in many cities** (Citadel ×4) into one signal per company per role family.
- **Anchor relative dates** ("13 days ago") to `fetched_at`, mark them `approximate`, and treat them at least as cautiously as an exact date of the same age.
- **Watch for evergreen reposts.** Where a board refreshes the date on repost, flag a post as possibly evergreen if the same company + title has been seen in earlier runs over more than `max_age_days`. Run memory makes this possible from week 2.
- **Competitor exclusion** stays as you proposed: named competitors plus a "sells outbound/sales-data tooling" rule (Leadsmith, Chatora). Mark it `competitor_or_adjacent_vendor`.
- **Geography:** don't hard-filter by country in v1, since lemlist sells globally. Record the country so the founder can filter.
- **`BRIEF.md` still says "Selected; not implemented".** Update its status line at CP2, not now.

## Decisions already made by Aryaman (keep them)

- CRM: SQLite **LocalCRM only** in v1. The HubSpot backend stays out (interface kept). No HubSpot reads or writes.
- No weekly credit cap set. The build-prompt per-run limits apply, plus the ~300-credit run guard above.

## What I want to see at CP1

- `ICP.json` v1 drafted from the lemlist brief, with point values for every fit rule, and both agency rule types from fix 1.
- The scoring formula with numbers: weights, half-lives, `max_age_days`, caps, the funding bonus rule, and the inferred-domain cap.
- The exclusion and reason-code list, each with one real example from `_feasibility/`.
- A hand-worked score for three real accounts from the raw files: one strong, one borderline, one dropped. This lets me check the maths before any code exists.
