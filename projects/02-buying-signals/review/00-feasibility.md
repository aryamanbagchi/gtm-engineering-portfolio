# CP0 — Feasibility check (Phase 0)

**Date:** 16 Nov 2026 · **Status:** waiting for review · **Recommendation: ADJUST, then go**

All numbers below come from the raw results saved in `workspace/_feasibility/` (git-ignored). File numbers in brackets point to them. Nothing was written to any CRM and no account was created.

## 1. What I ran

17 tool calls in total: 7 Firecrawl `jobs_search`, 5 Firecrawl web/news searches, 1 page scrape, 2 Alexandria provider reads, 2 free catalogue lookups. Plus 1 read-only HubSpot identity check.

**Firecrawl credits: 148 confirmed, plus 5 marked "pending" by the tool. Two further calls returned no result, and I can't tell whether they were charged.** Apify was not tried: Firecrawl was not thin for job boards (see 2.1).

## 2. Findings by signal type

### 2.1 Hiring outbound roles (SDR/BDR): usable, needs cleaning

| Query | Rows | Dated | Company domain given | Confirmed open on employer board |
|---|---|---|---|---|
| "SDR", last 14 days, worldwide [01] | 25 | 14 (4 of them only relative, e.g. "13 days ago") | 2 | 4 |
| "Business Development Representative", France, 14 days [03] | 5 | 5 | 1 | 0 |
| "SDR Apollo Instantly cold email", 30 days [02] | 0 | – | – | – |

- **Volume is fine, but rows need work.** 11 of 25 SDR rows came from a search index with **no company and no date**, only a board URL (e.g. `jobs.ashbyhq.com/pervado/...`). The company can be read from the board slug, but that is a guess to confirm, not a fact.
- **Domains are mostly missing** (3 of 30 rows). Domain resolution is a real pipeline step with a cost, not a free field.
- **False positives seen in one query:** "Senior DSP/SDR Engineer" (SDR = software-defined radio), "Revenue Enablement Readiness Manager - SDR", an inbound-only SDR role (Snap Molar Labs), a recruiter/training outfit (Prospect Academy, part-time), a staffing firm (Hustlr), large enterprises (ReviewHub). One aggregator listed the employer as "Indeed" for a URL that another source attributes to Qlyx [03].
- **Date quality:** Indeed dates are date-only (`T06:00:00Z`), Glassdoor gives relative dates ("13 days ago") that must be anchored to `fetched_at` and marked approximate.

### 2.2 Job posts naming competitor tools: works, but only via web search

- `jobs_search` matches titles, not description text: the competitor-tool query returned **0** [02].
- A plain web search restricted to Ashby/Greenhouse/Lever/Workable returned 15 posts; **4 snippets visibly name a tool** (Apollo, Instantly, SmartLead) [04]. Search results carry **no posting date**.
- Checking those 4 URLs [05] gave dates and status for all of them, and exposed two false positives the desk must catch:
  - **InnerScale**: an outsourced-SDR agency, post dated **2022-06-24** and still listed as "open" (evergreen repost).
  - **Pavilo**: a staffing marketplace hiring for unnamed clients (no company field).
  - The two plausible ones are Ember Labs (posted 2026-09-17) and ShadeRack (2026-07-02), so both are 2–4 months old.
- **The quote gate works on job pages.** The scraped ShadeRack post [06] gave ~6,000 characters of clean text containing "Build accurate, enriched prospect lists using tools like Apollo, Unify, Crunchbase, and LinkedIn Sales Navigator." That's verbatim and ≥5 words. The scraped page itself has **no date**, so posted_at must come from the job-board record, never from the page.
- Batch URL checks cost 5 credits per URL and did not return descriptions [05]; a scrape costs 1 credit and does.

### 2.3 Funding: good via a structured provider; open web search is noisy

- Web/news search [07]: of 13 news items, only a couple were clearly single B2B software company raises (Mosaiq, arguably geniosAI). The rest were round-ups, funds, paywalls or non-B2B. Dates are relative ("4 days ago").
- **Fireround** (an Alexandria provider inside Firecrawl) [09, 10]: **140 seed/Series A rounds announced in the last 14 days**. In the 50 rows read, **50/50 have an exact date, 49/50 have a domain**, one domain is wrong (`pr.report`, a press-release host) and one is missing. Cost: 5 credits per 50 rows. It also exposes "the sentence that states" each round, a natural verbatim quote.
- **Fit is the issue, not access.** On a quick read of the one-line descriptions (my judgment, unverified), only about 15–20 of the 50 look like B2B software. Most are biotech, medtech, hardware or consumer. Free-text filtering is weak: `q="B2B SaaS"` returned 0 rows.
- Funding alone says "has money", not "does outbound". It should weigh less than hiring, and score highest when it co-occurs with a hiring signal on the same domain.

### 2.4 New sales leader (announcement): recommend dropping

- News search returned **0** items; web search returned 15 [08]. Of those, most were undated social posts (Instagram/LinkedIn/Facebook), large or non-SaaS companies (Tremor, Citadel-sized firms, a bedding firm, FR clothing), one duplicate, one false positive, and one dated January 2026.
- **Every hit names an individual.** Storing "role + date" is still possible, but the raw text contains personal data, and finding these reliably needs person-centric search.
- **Better substitute, `sales_leader_hiring`:** an open Head of Sales / VP Sales posting is a company-level, dated, name-free signal for the same moment ("about to build or rebuild a sales motion"). The 14-day `Head of Sales` query [11] returned 13 rows, all dated and all confirmed open. 5 had domains; others are resolvable from the board. Noise: "Fashion Retail Group Sales Advisor - Harbour Town **Hilton Head**" (a place name) and Citadel appearing 4 times (one role, four cities). A title regex and per-company dedup handle both.

## 3. CRM

- **A HubSpot connector is available in this environment** [12]: hub ID 246452800, Companies read **and write** available, portal **not onboarded**. I read only the identity call. I did not start onboarding, create properties or touch records.
- **Question for you:** is portal 246452800 your own free/test portal, and may the desk ever write to it (each write still approved by you in chat)? If not, or until you say so, everything goes to LocalCRM.
- **LocalCRM plan:** a `crm_companies` table in SQLite that mirrors HubSpot's companies object (`domain` as the unique key, `name`, plus only `signal_desk_*` properties: score, top_signal, signal_date, angle_id, evidence_url, rule_version, run_id). `crm.py` exposes one adapter interface (`get_by_domain`, `upsert(domain, props)`, `list`) with a `LocalCRM` and a `HubSpotCRM` backend. Because the HubSpot calls go through Claude's connector rather than an API key, the HubSpot backend's role in code is to emit an exact, hashed write plan that Claude executes only after your per-write OK. The adapter never handles contacts, notes, tasks or emails.

## 4. Proposed signal types for v1 (changed from the prompt)

| Type | Source | Why |
|---|---|---|
| `hiring_outbound` (SDR/BDR/outbound/growth roles), **+ bonus `tool_named`** when the post names Apollo/Instantly/Smartlead/Outreach/La Growth Machine/HeyReach | `jobs_search` (title) + web search on job-board domains (tool mention) + 1-credit scrape for the quote | Most direct evidence of an outbound motion |
| `sales_leader_hiring` (open Head/VP of Sales, first sales hire) | `jobs_search` | **Replaces `sales_leader_change`**: dated, company-level, no personal data |
| `funding` (seed/Series A, last ~90 days) | Fireround via Alexandria | Exact dates and domains; lower weight; strongest combined with hiring |

**Exclusion found during this check:** a post that names **lemlist itself** means the company is probably already a customer. Exclude it (`existing_customer_signal`) rather than score it. Fireround also surfaced sales-data/sales-agent vendors (Leadsmith [07], Chatora [10]), so the competitor exclusion needs a "sells outbound/sales-data tooling" rule, not only named competitors.

## 5. Estimate per weekly run for lemlist (an estimate, not a measurement)

| Step | Calls | Credits (approx.) |
|---|---|---|
| `hiring_outbound` titles, 2–3 queries (US/EU/remote) | 3 | 60–100 |
| `tool_named` web searches on job-board domains | 2–3 | 8–12 |
| `sales_leader_hiring`, 1–2 queries | 2 | 40–70 |
| `funding`, Fireround 2–3 pages of 50 | 2–3 | 10–15 |
| Domain resolution for rows without one (board slug first, search only if needed) | ≤10 | ≤40 |
| Page snapshots for the quote gate (scrape, 1 credit each) | ≤30 | ≤30 |
| **Total** | **≤50 (cap 60)** | **~170–270** |

- Model work: about 25–35 extractions (one per snapshot, under the 40 cap), 1 skeptic subagent pass, angle matching in the same pass as extraction.
- Accounts: about 100–150 raw rows, which I expect to dedupe to roughly 60–90 companies. After fit rules and exclusions, perhaps **15–30 plausible accounts and a shortlist of 8–15**. The first live run will replace these guesses with real counts.
- I don't know your Firecrawl plan's remaining credit balance. ~200 credits/week may matter on a small plan.

## 6. Recommendation: ADJUST, then go

1. Swap `sales_leader_change` → `sales_leader_hiring`.
2. Fetch `tool_named` evidence through web search + scrape. `jobs_search` keywords can't do it.
3. Use Fireround for funding, not news search; give funding a lower weight and a co-occurrence bonus.
4. Build domain resolution and title false-positive rules (radio "SDR", place-name "Head", inbound-only SDR, staffing/recruiting/outsourced-SDR firms, evergreen posts older than `max_age_days`) into code from day one. These all appeared in a single small sample.
5. Take `posted_at` only from the job-board record. Search snippets and scraped pages carry no reliable date; an aggregator's relative date is marked `approximate`.

## 7. What I'm unsure about

- Whether Fireround's B2B coverage is wide enough to find 3–5 funding signals per week that pass lemlist's fit rules. The 14-day sample suggests yes, but barely.
- How often funded companies also show a hiring signal. Measuring that per company costs credits (a `jobs_search company=<domain>` lookup per funded company), so v1 will only count overlaps found by the general queries.
- Whether "evergreen" posts (InnerScale-style) can always be spotted from posted_at; some boards refresh the date on repost.
- Whether HubSpot portal 246452800 is safe to write to at all.

## 8. Reviewer: please check

1. Is replacing "new sales leader" with "open Head/VP of Sales posting" acceptable, or does it lose something the founder test needs?
2. Is ~170–270 Firecrawl credits per weekly run reasonable for a portfolio demo, or should v1 drop to two signal types?
3. Are funding signals worth keeping for lemlist given ~1/3 B2B software fit in the sample, or should funding count only as a bonus on accounts that already have a hiring signal?
4. Is "post names lemlist → exclude as probable existing customer" the right call, vs. a separate "expansion" bucket?
5. Spot-check two raw files (e.g. [05] InnerScale's 2022 date, [11] the "Hilton Head" row) to confirm the false-positive examples are real.

**Questions for Aryaman:** (a) Is HubSpot portal 246452800 a free/test portal the desk may write to later, with each write approved by you? (b) Is there a Firecrawl credit budget per week I should stay under?

## Decisions from Aryaman (16 Nov 2026, 20:09 IST)

- **CRM: SQLite LocalCRM only for now.** The HubSpot backend stays out of v1 (interface kept so it can be added later); no HubSpot reads or writes.
- **Firecrawl budget: no weekly credit cap set for now.** The per-run limits from the build prompt (≤60 Firecrawl calls, ≤40 model extractions) still apply, and actual usage is logged per run.
