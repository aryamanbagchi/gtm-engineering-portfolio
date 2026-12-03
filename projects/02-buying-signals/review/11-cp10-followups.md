# CP11: follow-ups to CP10

**Date:** 25 Nov 2026 · **Status:** waiting for review.

- No rule-version change: still **v6**.
- No CRM writes: LocalCRM has 0 records, and **diff `04e304b694f01752` is still proposed, not applied**.
- **lemlist's scores are unchanged.** All 3 runs were re-evaluated against totals saved before the work: 0 differences.
- Ledger backup: `workspace/lemlist/backups/ledger-before-cp11.sqlite3`. No files deleted. Superseded snapshots stay in place, because the manifest and the read log point at them; their replacements are named `-home-2.md` and `-provider-2.md`.
- The work is logged to a separate maintenance run, `2026-11-25-snapshots`, started with `--approved-credits 84`. That was CP10 fix 3 in use.

**Tests: 112 passing.**
- The 103 existing tests still pass, with the intended updates:
  - the CP6 card test now looks for Size on the company line;
  - the CP10 tests use the 5-line card and give `names` for "what they sell".
- 9 new tests, in `tests/test_cp11.py`.

## What changed

1. **clean-v4: company pages skip the form cut.** `fetch.py clean --page company_home` no longer stops at the first form field; contact lines are still removed. Job pages behave as before.
   - **Valoris** was re-cleaned from the CP10 raw page (0 credits; the raw held the full page): 16 lines became 403, and its "what they sell" line is back.
   - Test: `test_company_pages_skip_the_form_cut_but_drop_contact_lines`.
2. **Hexagram is corrected: hexagram.example → hexagram-ai.example.**
   - 1 `firecrawl_search` (2 credits) found hexagram-ai.example.
   - Its homepage was then saved as `hexagram-ai.example-home.md`. The page names "Hexagram", and the job post describes "the leading conversational AI platform", which matches.
   - The correction went through `verify-domain --correct-to`, with an audit row.
3. **Rotorline's domain is verified** from its saved homepage, `rotorline.example-home.md` (1 credit).
4. **Size and stage.**
   - **About and careers pages:** `company-plan --about` finds about/careers links in each saved homepage for free, falling back to a `/about` guess.
     - 14 accounts were read: 16 page reads, including Hexagram's and Rotorline's homepages.
     - 5 about URLs missed: 404s for rxnorth, siteledger, environmentbank and fefundinfo, and Valoris' `/about` redirects to contegix.com.
     - Own-page result: **only Pagecraft's about page states a stage** (Series B). **No own page states a headcount** in one line; Flourish IT's careers page has "176" and "Employees" on separate lines.
   - **Provider records:** `fetch.py provider-page` saves a `people_company_enrich` record (firmographics only) as `<domain>-provider.md`.
     - Person and contact keys are dropped, the raw record is registered with its sha256, and each value must match **one whole line** of that page.
     - Provider values fill only fields the company's own words leave unknown; this is refused otherwise. The card labels them "(provider data)".
     - 6 companies were done for **7 credits**, not the 66 cap.
     - A bug I found and fixed (with a test): my first key filter dropped camelCase keys (`totalEmployees`). The 4 affected pages were regenerated from the saved raw records at 0 credits, as `-provider-2.md`. Pages are never overwritten.
     - Sizes now known: Fleetcheck 91, Flourish IT 50-200, Pagecraft 73, Rotorline 310, FlowY.AI 50-200, Lexflow 10-50. **No provider record stated a funding stage.**
5. **Card: the two Size fields are merged into the company line.** The card is now 5 lines (cap 6). Size comes from the company's own pages, then the job post (labelled "job post"), then provider data (labelled "provider data"), else `unknown`. Stage comes from own pages, then provider data.
6. **Freshness.** `--cached-at` stores Firecrawl's `cachedAt` next to the scrape time, in the manifest and on the snapshot's header line ("fetched … · cached …"). The CP10 pages have no cache time, because it wasn't captured then.
7. **Weak "what they sell" quotes.** The extractor must give `names`: the 2–8 words of the quote that name the product or category.
   - The gate checks that those words are in the quote and are more than generic words ("news", "data", "platform" alone).
   - With no such quote, the card shows `unknown`. CP10's stored quotes had no `names`, so they're treated as weak until re-extracted, which was done.
   - Example: PropNews's "Our news articles are free…" was replaced by a one-line description of its B2B news product for the commercial property industry (paraphrased) from its about page.
8. **Model cost.** All CP11 extraction used **Sonnet 5.5** agents, logged with model and tokens.

README, SKILL.md (section 4a: about pass, provider pass, `names`, cached-at, Sonnet) and CLAUDE.md (commands) are updated.

## Example cards (run 2026-11-20; names anonymised, page quotes paraphrased)

```
**Pagecraft** (pagecraft.example) · 47.5 · #9
Why: "you'll sit at the front of Pagecraft's pipeline" (paraphrased)
Tools: Amplemarket (SMB), Clay (other), HubSpot (other), Nooks (other) · candidate requirement, not proof of company use (half bonus)
Signal: hiring_outbound, 10 d old · https://www.indeed.com/viewjob?jk=FIXTURE000000001
Company: "A browser your AI agent can drive like a person." (paraphrased) · Size: 73 (provider data) · Stage: "Our Series B, announced in 2025, was led by a US venture fund." (paraphrased; amount and investors removed) · Domain: verified
```

```
**Fleetcheck** (fleetcheck.example) · 48.9 · #7
Why: "helping us open up large fleet accounts" (paraphrased)
Tools: none named
Signal: hiring_outbound, 2 d old · https://jobs.workable.com/view/FIXTUREposting0000002/...
Company: "One place to run fleet inspections, upkeep and compliance" (paraphrased) · Size: 91 (provider data) · Stage: unknown · Domain: verified
```

## Credits and tokens (maintenance run `2026-11-25-snapshots`, approved 84)

| Step | Credits | Calls | Tokens (model) |
|---|---|---|---|
| Hexagram search | 2 | 1 | (main session) |
| 16 page reads (about/careers + Hexagram and Rotorline homepages) | 16 | 16 | 355,824 (Sonnet 5.5, 3 agents) |
| Provider records, 6 companies | 7 | 7 | 84,331 (Sonnet 5.5, 1 agent) |
| **Total** | **25 of 84** | 24 | **440,155 Sonnet** (≈ $1.23 est. at list price) |

For comparison, CP10's similar backfill used 453,071 Opus tokens (≈ $2.54).

## Open questions

1. **Flourish IT's provider record contradicts itself.** `totalEmployeesExact` is 400 but `totalEmployees` is "50-200". I showed the range line. Rule for the future: where both exist and the exact figure falls inside the range (Fleetcheck: 91 within 50-200), use the exact one; otherwise use the range and flag it, as here. OK?
2. **Stage is still unknown for 14 of 15 accounts.** No own page and no provider record stated a stage. Fireround could add it for companies that raised in 2026, at ~5 credits per lookup, misses likely. Worth it, or accept `unknown`?
3. **The CRM diff is now stale.** Hexagram (hexagram-ai.example, a human keep, now verified) and Rotorline (now verified) would join if `crm-propose` were re-run for run 2026-11-20. I didn't re-run it; `04e304b694f01752` stays as proposed. Say if you want a fresh proposal.
4. **Valoris' `/about` redirects to contegix.com.** That may mean Valoris is part of Contegix now. I didn't infer anything and took nothing from that page.
5. **Some about pages were retyped by agents** (`agent_saved`), with logo walls and form fields trimmed by hand. That's disclosed in each manifest note. The quotes still pass the verbatim gate against what was saved.
6. **Some size lines are ranges** ("50-200", "10-50"). The card shows the range as stated, and `headcount_min` takes the lower number for any future use.

**Stopping here.**
