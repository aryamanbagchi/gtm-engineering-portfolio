# CP3: first live lemlist run

**Date:** 16 Nov 2026 (run `2026-11-16`, collected 16:24–16:28 UTC) · **Status:** waiting for review · **CRM diff proposed, NOT applied.** No outreach, nothing published, no HubSpot calls.

**Files to look at:** everything is under `workspace/lemlist/runs/2026-11-16/` and is git-ignored.
- `DESK.md` and `desk.html`: the founder view
- `candidates.json`: 97 rows transcribed from this run's Firecrawl responses
- `extraction.json`, `skeptic_packet.json`, `skeptic.json`, `angles.json`
- `crm_diff.json`
- the snapshots in `workspace/lemlist/evidence/*-1.md`

The live desk is not copied into `review/`. `review/*-DESK.md` is now git-ignored, which also covers the CP2 fixture desk, since both name real companies.

## 1. CP2 review fixes (done first)

| Fix | Change | Test |
|---|---|---|
| Negation look-ahead stops at a sentence end or line break | `quote_problems()` marks line breaks with an invisible separator. Quotes may still span lines; the after-word is cut at `. ! ? ; :` or a newline. | `test_negation_lookahead_stops_at_line_break_and_sentence_end`: real Kuvio lines, plus the in-sentence trap ("great for small teams not") still caught |
| `tests/fixtures/` git-ignored | `.gitignore`; README stub says the tests need the local fixtures and that anonymised copies must ship before any public push | n/a |
| Fit hook (Q3) | `evidence` takes a `hook`: a verbatim 5–12-word quote, gated like every quote. `render` refuses a ranked account without one. Shown first in the "why" column. | `test_fit_hook_is_verbatim_short_and_required` |
| `\bstore\b` false drop | Retail rule narrowed to store associate/manager/assistant, retail associate, in-store | "SDR - App Store partnerships" kept; "Retail Store Associate" dropped |
| Notes from the review | README: "cheap reasons first, first failing reason shown". DESK.md: "The CRM gets accounts above the attention line only." | n/a |

Two fixes came out of the live run itself:
- **Dedupe now keeps the verified posting over unverified twins.** Without this, Aquilo's three city postings could have scored 0.
- **An inferred domain becomes `company_page` when the scraped page links to that domain.** This applied to adlumen and PropNews; it is recorded in the audit log.

**Tests: 36/36 pass** (`python3 -m unittest discover -s tests -v`).

Built this checkpoint:
- `.claude/skills/signal-desk/SKILL.md` (+ `references/formats.md`)
- `.claude/agents/signal-skeptic.md`
- `desk.py skeptic-packet`: gives the skeptic only accounts, quotes, snapshots and reason codes
- `desk.py check-domain`

## 2. Known-customer domains: all three confirmed, no rules v2

One homepage read each, 1 credit each:
- `voicelab.example`: og:site_name "VoiceLab"
- `spendwise.example`: og:site_name "SpendWise"
- `ledgerlane.example`: title "LedgerLane | …"

They are recorded with `check-domain` (ledger table `domain_checks`, audit log). Rules stay v1, and DESK.md now says the exclusions "were checked on 2026-11-16 … and are confirmed."

## 3. Funnel: raw → deduped → evaluated → ranked

| Stage | Count | What happened |
|---|---|---|
| Raw rows collected | **97** | SDR worldwide 40, BDR UK 19, Head of Sales 14, tool-naming posts 20, funding 4 |
| Dropped at ingest (no spend) | 31 | 26 `company_unresolved` (no domain from board, careers site or provider: Indeed/Glassdoor rows without an employer link, Citadel ×4 on SmartRecruiters), 5 `title_false_positive` (2 inbound-only, Hilton Head, sales operations, a non-SDR "New Business Development" rep) |
| Signals kept | 66 | |
| Deduped accounts | **58** | 66 signals → 58 companies (Aquilo 3 cities → 1, N-Docs 2 → 1, Hustlr 4 postings, Vudo 2, Tinkerframe 2) |
| Funding only → Watch | 4 | kickstream, Universal Locale, VISTA XR, CoAudit (not scraped) |
| Pre-ranked and **evaluated** (scraped) | **12** | scrape budget set to 12 for this first run (rules default is 30), see section 7 |
| `not_evaluated_budget` | **42** | shown as a count and list, never as dropped |
| Dropped after evaluation | 3 | Hustlr and Freightbay `staffing_on_behalf`; Gatherer `competitor_or_adjacent_vendor` (sells contact data) |
| **Ranked** | **9** | **8 at ≥ 50** ("worth attention"), 1 below (PropNews, after skeptic downgrade) |

**Headline as rendered:** "This week: 8 accounts worth attention for lemlist (89 found, 34 dropped)". "Found" counts 58 accounts plus 31 ingest drops. "Dropped" is 3 accounts plus those 31.

**Agencies among ranked accounts: 0.** The `outbound_agency` rule didn't fire on any evaluated account. The two agency-like companies found, Hustlr and Freightbay, were staffing firms hiring for clients and were correctly excluded.

## 4. Ranked accounts (from DESK.md)

| # | Account | Score | Fit + signal | Hook (verbatim) | Angle |
|---|---|---|---|---|---|
| 1 | Tinkerframe | 62.0 | 32 + 30.0 | "Start conversations by phone, email and LinkedIn." | execution-layer-not-database |
| 2 | Aquilo | 58.0 | 20 + 38.0 (names Salesloft) | "Call on predefined prospect lists to generate new sales pipeline opportunities" | no_angle |
| 3 | Habitat Ledger | 56.0 | 26 + 30.0 | "Using different approaches including email, phone, events, and referrals" | human-support-is-the-wedge |
| 4 | N-Docs | 56.0 | 32 + 24.0 (aggregator row ×0.8) | (Finnish hook, paraphrased: about 50 calls a day alongside email and LinkedIn) | execution-layer-not-database |
| 5 | MiniVault | 56.0 | 26 + 30.0 (inferred-domain cap) | "personalized outbound sequences via email, phone, and LinkedIn" | no_angle |
| 6 | Kuvio | 55.0 | 26 + 29.0 (names Apollo, Instantly; mentions lemlist) | "cadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)" | execution-layer-not-database |
| 7 | Waypoint Education | 54.0 | 26 + 28.0 | "outbound campaigns through cold calls, emails and LinkedIn outreach" | human-support-is-the-wedge |
| 8 | adlumen | 53.1 | 20 + 33.1 (names Apollo, Outreach, Salesloft) | "Skilled in high-volume cold calling with a consultative sales approach." | execution-layer-not-database |
| 9 | PropNews | 39.4 | 26 + 13.4 (skeptic downgrade) | "Prospect new business daily to build a strong pipeline" | no_angle |

Kuvio scores 55.0 here vs 62.2 in the fixture. This run's provider row marked it `unverified` (search row, not a board read), so the ×0.8 multiplier applied. The facts didn't change; only the board status did.

## 5. Skeptic (fresh-context subagent, binding)

The skeptic **kept 7, downgraded 2, dropped 0**:
- **PropNews, downgrade:** "early recruitment for our 2027 … class" with a start date of July 6th, 2027. Not a current need. Signal ×0.5 → 39.4, below the line.
- **Tinkerframe, downgrade:** the second posting (undated index row, same job) must not double-count. It already counted 0; the downgrade is on record.
- **Biggest risk it named: the MiniVault domain.** `minivault.example` was guessed from the Greenhouse slug and the page links no website. Its next flag was Kuvio's lemlist mention: a "nice to have" skill, not proof of use, but worth checking before a pitch.

Every skeptic drop: **none.** All three drops in this run came from the gate before the skeptic (2 staffing, 1 vendor). The skeptic's role here was to downgrade.

## 6. Credits vs. estimate

| | Firecrawl calls | Credits | Model calls |
|---|---|---|---|
| This run (logged per step in DESK.md) | 21 | **147** | 14 (12 extractions, 1 skeptic, 1 angle pass) |
| CP0 estimate | ≤ 50 | 170–270 | 25–35 |
| Limits | 60 | guard 300 | 40 |

It came in under the estimate for two reasons: the scrape budget was 12, not 30, and funding took one cheap page. At budget 30 the run would cost about 165 credits. The three `jobs_search` calls are 73% of the spend (39 + 32 + 36). The skeptic subagent used about 90k tokens in one call.

**Running total for Project 2:** 154 credits (feasibility, CP1, CP2), plus 5 pending and 2 calls of unknown cost, plus 147 this run = about **301 confirmed**.

## 7. What I'm unsure about (and what the run taught)

1. **The 50 line barely discriminates among evaluated accounts.** Any fresh SDR post (~30) at a B2B company with an outbound quote (fit 20–26) clears it. In practice, ranking is decided by the pre-rank and the scrape budget. Options: raise the line to ~55, or let size/fit separate more (next point).
2. **Large companies rank high.** N-Docs ("500+ N‑Doccers"), Waypoint ("300+ people") and MiniVault ("Trusted by 77% of the Fortune 100") get no size points, but nothing penalises them either. lemlist's brief targets 2–20-person sales teams. A cheap fix is a `too_large` exclusion when a snapshot states >1000 employees, or a negative fit rule for >200. That's a rule change, so it belongs to CP4's labels → proposal → replay loop, not to me now.
3. **Inferred domains are often wrong.** The `<slug>.com` guess produced `minivault.example`, and probably `hexagram.example`, `n8n.com` and `assembler.example` in the not-evaluated list. The cap and the new link-verification step contain the damage for evaluated accounts. For the not-evaluated list the guess is shown as-is. A domain lookup would cost credits per account.
4. **Pre-rank favours companies with many postings.** Hustlr's four undated postings summed to 30 (capped), which spent one of 12 scrapes on a staffing firm; Freightbay took another. Ledger memory now excludes both next week. A labelled "known staffing" list would stop this up front, which is CP4's job.
5. **The tool name "Outreach" collides with the word "outreach".** Today a tool counts only if the extractor names it and the word appears in the quoted line. Kuvio's "herramientas de automatización de outreach" would wrongly qualify if an extractor listed Outreach. I'd add a rule: "Outreach" counts only capitalised and not followed by campaigns/sequences.
6. **26 of 97 rows (27%) were unresolved.** Mostly Indeed/Glassdoor rows without an employer link, plus Citadel. Dropping them is cheap and honest, but it loses real companies (Clevermint, Formbridge, LedgerIQ).
7. **Page oddities the skeptic kept:**
   - Aquilo's Paris post says "United States candidates only please".
   - Habitat Ledger's SDR page calls the role "Sales Associate" and mixes inbound and outbound.
   - Hustlr's unnamed client runs "Lemlist email sequences": a lemlist customer we can't identify.

## 8. Reviewer: spot-check these 5 ranked accounts against their snapshots

Each snapshot is under `workspace/lemlist/evidence/`:

1. **Tinkerframe** (`tinkerframe-1.md`): fit 32 includes `uses_outbound_tooling` from "Cognism or Lusha". Is a data-tool line acceptable fit evidence when no competitor is named?
2. **Aquilo** (`aquilo-1.md`): +8 for Salesloft, and the tooling fit not double-counted. Should "United States candidates only" on a Paris post worry us?
3. **N-Docs** (`n-docs-1.md`, Finnish): are the b2b, outbound and multichannel quotes what they claim? Two lines naming individuals were removed from the snapshot.
4. **Kuvio** (`kuvio-1.md`): fresh fetch. Same quotes as the fixture; 55.0 because of the aggregator-row status.
5. **adlumen** (`adlumen-1.md`): the domain was upgraded from inferred to `company_page` via the page's "Adlumen Home Page" link. Is that verification step sound?

**CRM:** `crm_diff.json` proposes 8 creates (all accounts ≥ 50), hash `dd574eb2140336e0`. LocalCRM has 0 records and `crm_writes` is empty. Applying it needs Aryaman's OK with that hash.
