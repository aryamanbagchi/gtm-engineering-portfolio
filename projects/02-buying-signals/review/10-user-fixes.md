# CP10: three fixes from Aryaman's first real use (20 Nov)

**Date:** 25 Nov 2026 · **Status:** waiting for review.

- No rule-version change: still **v6**.
- No CRM writes: LocalCRM has 0 records.
- **lemlist's scores are unchanged.** All 3 runs were re-evaluated and compared with the totals saved before this change: 0 differences across 58, 69 and 102 accounts.
- Ledger backup: `workspace/lemlist/backups/ledger-before-cp10.sqlite3`. No files deleted.

**Tests: 103 passing.**
- The 90 existing tests still pass.
- 13 are new, in `tests/test_cp10.py`.
- Two existing tests that start a *non-fixture* run now pass `--approved-credits 300`, which fix 3 makes mandatory. No assertions changed.

## What changed

### Fix 1: company snapshot on each review card

The card is now **6 lines** (the CP6 cap). The new last line:

`Company: <what they sell> · Size: <stated or unknown> · Stage: <stated or unknown> · Domain: <verified | unverified>`

How it works:

- **Who gets read:** `desk.py company-plan --run <run>` lists the review queue plus every worth-attention or worth-a-look account whose domain is unverified or has no code trail. That's at most 15 accounts, about 1 credit each, with `estimated_credits` given. Accounts read in the last 90 days are skipped.
- **How pages are saved:** through `fetch.py clean --page company_home --name <domain>-home.md`, with a sha256 in the manifest, the same as other evidence.
- **How values are stored:** `desk.py company-snapshot --run <run> company.json` stores `sells`, `size` (+`headcount_min`) and `stage` (+ a fixed stage code). Every value is a **verbatim quote of 5+ words, passed through the existing quote gate**. Anything else is refused:
  - a `headcount_min` that isn't in the quote;
  - a stage the quote doesn't itself state ("a stage is never inferred");
  - values from a non-company page;
  - values from **a page that doesn't name the company**. This was added after hexagram.example redirected to another firm, and checks the page body only, not the URL in the snapshot header.
  - A field with no quote shows `unknown`. A failed read is recorded as `unreadable` or `other_company`.
- **Separate from scoring:** values are stored as evidence of kind `company`, which scoring never reads. Job-page evidence no longer supersedes company evidence, and company evidence never supersedes job-page evidence.
- **Generic:** nothing lemlist-specific is in the code. The per-run cap can be lowered in rules (`company_snapshot.max_per_run`) without a code change.

### Fix 2: Pagecraft's domain, and routine domain checks

- **Pagecraft is corrected: pagecraftinc.example → pagecraft.example.** This went through the audited path: `verify-domain --domain pagecraftinc.example --snapshot evidence/pagecraft.example-home.md --correct-to pagecraft.example`.
  - Evidence: the saved homepage at https://www.pagecraft.example/ names "Pagecraft".
  - The old guess doesn't resolve: DNS fails, tried twice.
  - The audit row says exactly what the correction rests on.
- **`verify-domain` accepts a company homepage** (`--page company_home`) when its body names the company. That's weaker than a link from the job post, and the audit row says so.
- **Unverified domains now get a homepage read routinely.** During `company-snapshot`, a homepage on the account's own guessed domain that names the company verifies it. Anything left is returned as `still_unverified` with the next step.
- **Run 2026-11-20 results:**
  - **Verified** from their own homepages: vanwise.example, fundfacts.example, rxnorth.example, siteledger.example, valoris.example.
  - **Caught as a wrong guess:** hexagram.example, which redirects to an unrelated sensor maker. No values were taken, and it stays unverified.

### Fix 3: never start a paid run when something else was asked

- **SKILL.md** now opens with "Before anything: what was asked?".
  - Review, show, explain or label uses the **latest existing run and spends nothing**.
  - A new run happens only when asked for, and only after the estimate is stated and the user says yes.
  - The same rule applies to paid steps inside an existing run.
- **In code:** `run-start` refuses a non-fixture run without `--approved-credits <N>`. The run's credit guard becomes the lower of N and the rules' 300, and `cost` stops there ("guard 40 (approved)").
- **Tests:**
  - `test_run_start_refuses_without_approved_credits` (no run row is created);
  - `test_guard_is_the_lower_of_approved_and_rules`.

README, CLAUDE.md (commands and the paid-run rule) and SKILL.md (sections 0 and 4a) are updated.

## Tests added (fix → test)

| Fix | Test |
|---|---|
| Card format (6 lines; unknowns) | `test_card_has_six_lines_and_unknowns_without_a_company_page`, `test_card_shows_gated_company_values`, `test_missing_values_stay_unknown` |
| Quote gate on snapshot values | `test_snapshot_values_pass_the_quote_gate`, `test_only_company_pages_feed_the_snapshot`, `test_a_page_that_does_not_name_the_company_gives_no_values` |
| Scores untouched | `test_snapshot_never_changes_scores_and_survives_new_job_evidence` |
| Domain correction / routine check | `test_own_homepage_naming_the_company_verifies_a_guess`, `test_wrong_guess_is_corrected_from_the_real_homepage`, `test_plan_reads_the_queue_and_unverified_tier_accounts_and_skips_fresh_reads`, `test_tier_account_with_no_domain_code_trail_is_planned_for_a_read` |
| `run-start` refusal | `test_run_start_refuses_without_approved_credits`, `test_guard_is_the_lower_of_approved_and_rules` |

## Example card (real data, run 2026-11-20)

```
**Fleetcheck** (fleetcheck.example) · 48.9 · #7
Why: "helping us open up large fleet accounts" (paraphrased)
Size: unknown
Tools: none named
Signal: hiring_outbound, 2 d old · https://jobs.workable.com/view/FIXTUREposting0000002/...
Company: "One place to run fleet inspections, upkeep and compliance" (paraphrased) · Size: unknown · Stage: unknown · Domain: verified
```

**Backfill results** (14 accounts, run 2026-11-20): 11 "what they sell" values stored.
- **Size and stage: 0 of 13 pages stated either**, so they show `unknown`.
- **Lexflow:** connection closed twice, recorded as unreadable.
- **Valoris:** the page was read but no value was found (see open question 1).
- **Hexagram:** a different company (see fix 2).

## Credits used

| | Firecrawl credits | Calls | Agent tokens |
|---|---|---|---|
| Company backfill (approved: up to 15) | **13** (1 per page returned) | 17 (13 pages + 4 failed: lexflow ×2, browserbaseinc ×2) | 453,071 (3 agents, Opus 5.5, ≈ $2.54 est.) |

- **Failed calls:** the 4 failed calls returned errors with no `creditsUsed`. They're logged as calls, not as credits.
- **Run total:** run 2026-11-20 is now **154 credits** (guard 300), 43 calls and 21 model calls.
- **Correction cost:** the Pagecraft correction used the already-paid pagecraft.example read, at 0 extra credits.

## Open questions

1. **Valoris' homepage was cut short.** The cleaner's form cut (written for job pages) stops at the first form field ("First Name"), and the Valoris homepage has an event sign-up form near the top. So 410 of 426 lines were cut, including what they sell. Options:
   - skip the form cut for `--page company_home` (contact lines would still be removed). That's a cleaner-rules change (clean-v4), so I didn't make it.
   - re-read Valoris' about page instead (1 credit).
2. **Hexagram's real domain is unknown.** hexagram.example is a different firm. I won't guess the real domain from memory. One search (~1–2 credits) or you telling me the domain, then `verify-domain --correct-to`, would fix it. Until then it stays unverified and out of the CRM.
3. **Rotorline is now in the plan** (1 credit, not spent). Its domain has no code trail, so `company-plan` lists a homepage read that could clear it for the CRM.
4. **The CRM diff changed (still only a proposal).** I re-ran `crm-propose` after the Pagecraft correction. **New diff `04e304b694f01752`: 5 creates.** That's Tinkerframe, QFX, Kuvio, Ferrum, plus **Pagecraft**, now a human keep with a verified domain. It supersedes `c2750edb8b2e5ef4`. Nothing is applied.
5. **Size and stage are almost always unknown on homepages.** None of 13 stated them. An about or careers page might, at 1 more credit each. Or, if you allow it as a source, a provider/funding record saved as a page. Your call before spending.
6. **Two "Size" fields on the card.** Line 3 is the job-post size and line 6 is the company-page size. Merge them into line 6 next time? That would change an existing test's expected card text.
7. **Cached pages.** Firecrawl served most homepages from its cache, 1–2 days old. The snapshot records the scrape time, not the cache time. Store Firecrawl's `cachedAt` too?
8. **Weak "what they sell" quotes.** PropNews's is "Our news articles are free to read and will stay that way": verbatim, but it doesn't say what they sell. Flourish IT's describes its platform, not its business. Both are true quotes from the page, just weak.

**Stopping here.**
