# CP4: learning loop (synthetic labels), two rule changes with replay, second live run

**Date:** 17 Nov 2026 (IST) · **Status:** waiting for review · **Nothing applied to any CRM.** No outreach, nothing published.

> **Synthetic labels (role-played from evidence); not a human review.** Aryaman chose not to label. I labelled the 9 ranked accounts with `--synthetic`, each reason taken only from that account's full-page quotes and skeptic note. DESK.md, FEEDBACK.md and every replay report carry this line. Nothing below is evidence that the rules match a human's or lemlist's judgement.

Files (all git-ignored under `workspace/lemlist/`):
- `rules/v1.json`–`v3.json` and `CHANGELOG.md`
- `proposals/`
- `FEEDBACK.md`
- `runs/2026-11-16/DESK-rules-v1.md` (before) and `DESK.md` (after, rules v3)
- `runs/2026-11-16/replay-*.md`
- `runs/2026-11-17/` (raw responses, candidates, extraction parts, skeptic, `DESK.md`, `desk.html`, `crm_diff.json`)

## 1. CP3 review must-fixes (done before labels, all tested)

| Fix | What changed |
|---|---|
| 1. Full pages for the gate and the skeptic | `tools/fetch.py clean` saves the full main content with code-only cleanup (forms, sidebars, contact lines, hiring-team sections, redactions), rules `clean-v1`, and the sha256 of raw and cleaned text in `evidence/manifest.json`. Live runs refuse excerpts ("display-only"). Full-page evidence supersedes excerpt rows. |
| 2. Raw collection saved by code | `tools/fetch.py register` saves each complete response with sha256 and provenance; `rows` builds candidates by code. **The API path is unavailable here:** no `FIRECRAWL_API_KEY` in either environment, and the proxy refuses `api.firecrawl.dev`. Every live response is therefore `agent_saved`, and DESK.md's method section says so. The REST client is written but untested against the live API. |
| 3. No guessed domains in the CRM diff | `inferred_slug` and `search` domains are flagged "domain unverified" and kept out of `crm_diff.json`. The old diff `dd574eb2140336e0` is superseded and refused. |
| 4. Headline by companies | e.g. "69 companies found · 42 checked · 33 ranked · 6 worth attention · 23 not checked (budget)". Ingest drops are a row count in the method section. |
| Review notes | Domain verification only from "Visit website"/"Home Page" link lines; the "Outreach" tool vs. the word; board verification carries forward for 7 days; new `replay` re-check command. |

**Run 1 evidence rebuilt from full pages:**
- Source: this run's own scrape responses (no re-scrape, 0 credits). What's saved stops at the first form/sidebar marker, and lines naming people were not retyped. Both are disclosed per file in the manifest.
- The re-run skeptic on full pages kept 4 and downgraded 5. It named the list's mismatch with lemlist's 2–20-seller brief as the biggest risk.
- Defects found and fixed with tests:
  - The look-ahead must also stop at a full stop inside the quote.
  - Evidence IDs collided when an excerpt and a full page had the same quote.
  - I broke the TRUNCATE rule once with an ad-hoc sqlite script. I recovered on a scratch copy (integrity ok, no data change), and it's noted in the audit log.

## 2. Synthetic labels (9, all `--synthetic`)

| Account | Label | Reason | Evidence (page or skeptic note) |
|---|---|---|---|
| Tinkerframe | keep | good_fit | skeptic: nothing against; phone, email and LinkedIn outbound |
| Kuvio | keep | good_fit | early-stage; email, LinkedIn and WhatsApp sequences |
| N-Docs | reject | too_large | "500+ N‑Doccers"; Salesforce, Nooks and Cognism in place |
| Waypoint Education | reject | too_large | "backed by a team of 300+ people" |
| MiniVault | reject | too_large | "Trusted by 77% of the Fortune 100"; 5,000+-employee targets; MEDDICC |
| Aquilo | reject | too_large | "nearly half of the top 100 U.S. patent filers" |
| adlumen | reject | weak_fit | "enterprise and mid-market segments"; Salesloft/Outreach |
| Habitat Ledger | reject | weak_fit | the body hires a "Sales Associate" whose first duty is inbound |
| PropNews | reject | other | 2027 class, "Anticipated start date: July 6th, 2027" |

Before the labels, I added a `size_statement` evidence type, extracted from the 12 full pages. Only 4 pages state size in a checkable way. It records a verbatim quote plus `headcount_min` (digits must appear in the quote) or `enterprise_customers` (the quote must name Fortune/top-100-style customers). This is an extraction-schema extension, made after the first rescore, and I'm disclosing it as such.

## 3. Proposals and the two applied rule changes

`propose-rules` produced:
- **`p_ff32d892` `add_fit_rule size_large` −10** (page states >200 staff or Fortune/top-100 customers). The penalty is the smallest that takes every too_large reject below the 50 line, with a minimum of 10. **Applied → v2.**
- **`p_48e8359f` `min_fit_to_rank` 15 → 27** (from 2 weak_fit rejects). **Refused by the guard:** it would drop the kept Kuvio (fit 26). `replay-v3-v4-refused.md` was made on the re-proposal `p_0c5de62c`. Rules unchanged.
- **`p_e7a912d4` `hiring_outbound` weight 30 → 7** (2 of 9 kept). **Not applied.** The rejects were about company size, not the hiring signal; the counter can't separate causes. See section 7.

**Reviewer-requested tool tiers (`p_39cd8b42`, via `propose --file`): applied → v3.**
- SMB tools (Instantly, Apollo, Smartlead, La Growth Machine, HeyReach, Reply.io, Woodpecker) keep +8.
- Outreach and Salesloft give 0 and an `enterprise_stack` note.

### Replay v1 → v2 (size rule), run 2026-11-16

| Account | Label (synthetic) | Before | After | Flip |
|---|---|---|---|---|
| aquilo.example | reject | ranked 39.0 | dropped 29.0 (below_fit_threshold) | yes |
| waypoint.example | reject | ranked 54.0 | ranked 44.0 | yes (crosses the 50 line) |
| ndocs.example | reject | ranked 56.0 | ranked 46.0 | yes (crosses the 50 line) |
| minivault.example | reject | ranked 41.1 | ranked 31.1 | score only |

The two keeps are untouched.

### Replay v2 → v3 (tool tiers): first report showed a bug, re-check after the fix

- **The first report (`replay-v2-v3.md`, kept as written) showed Aquilo rising** from dropped 29.0 to ranked 31.0, and MiniVault from 31.1 to 33.9.
- **The cause was a code interaction.** With the tool bonus at 0, the same post's tools line started earning `uses_outbound_tooling` fit again. Fixed: a tools line that produced an `enterprise_stack` note counts as used. Tested.
- **`replay-v2-v3-recheck.md`**, rules unchanged:

| Account | Before | After |
|---|---|---|
| aquilo.example | dropped 29.0 | dropped 25.0 |
| minivault.example | ranked 31.1 | ranked 27.9 |

No account rises. The net effect of v1 → v3 is in `replay-v1-v3-recheck.md`.

## 4. Before / after ranked lists

**Run 1, rules v1** (full pages, re-run skeptic): 5 worth attention.

| # | Account | Score |
|---|---|---|
| 1 | Tinkerframe | 62.0 |
| 2 | N-Docs | 56.0 |
| 3 | Kuvio | 55.0 |
| 4 | Waypoint | 54.0 |
| 5 | adlumen | 53.1 |

Below the line: MiniVault 41.1, Habitat Ledger 41.0, PropNews 39.4, Aquilo 39.0.

**Run 1, rules v3:** 3 worth attention.

| # | Account | Score |
|---|---|---|
| 1 | Tinkerframe | 62.0 |
| 2 | Kuvio | 55.0 |
| 3 | adlumen | 53.1 |

Below the line: N-Docs 46.0, Waypoint 44.0, Habitat Ledger 41.0, PropNews 39.4, MiniVault 27.9. Aquilo is dropped (25.0).

**Run 2 (2026-11-17), rules v3:** 6 worth attention.

| # | Account | Score | Note |
|---|---|---|---|
| 1 | Tinkerframe | 61.3 | |
| 2 | Mentor Robotics | 54.9 | domain unverified; 160+ staff (under the 201 cutoff); enterprise stack noted |
| 3 | Kuvio | 54.4 | |
| 4 | Halo Group | 52.9 | |
| 5 | Pagecraft | 52.4 | domain unverified |
| 6 | adlumen | 52.3 | |

**The same mistake does not return in run 2.** The enterprise accounts stay below the line: N-Docs 45.5, Waypoint 43.4, MiniVault 39.3. Aquilo stays dropped. The run 2 newcomers that state a large size also score below the line:
- Blue Heron, 2,300 staff: 37.9
- Idenza, Fortune 500 customers: 35.9
- Riskly, >50% of the Fortune 500: 34.6
- n8n, 260+ staff: 31.2
- Taxora and Megasoft: dropped

## 5. Second live run (2026-11-17)

- **Rules and budget:** v3, page-check budget 30.
- **Collection:** a collector agent made 5 calls. Each complete response was saved, registered with sha256 and `agent_saved` provenance, and turned into 65 candidate rows by `fetch.py rows`.
- **Ingest:** 13 new signals. 32 postings were already known from run 1; memory updates them rather than adding them. 20 rows were dropped before any spend (14 unresolved companies, 6 job-title false positives).
- **Pages:** the pre-rank picked 30 accounts and 3 extractor agents read 30 of 30 pages.
- **Quote gate:** it refused 3 items until fixed:
  - a 13-word hook (trimmed to 11 verbatim words);
  - Assembler's "enterprise customers" claimed from brand names without Fortune-style wording (claim removed; the gate was right);
  - Nordmedia's "11.000+" (a German thousands separator; gate fixed, with a test).
- **Skeptic:** 2 fresh-context agents reviewed 25 accounts on full pages: 17 kept, 7 downgraded, 1 dropped. The drop was `ultipro.com`, whose page is a WebPhys job (`skeptic_wrong_company`).
- **Headline:** "This week: 6 accounts worth attention for lemlist · 69 companies found · 42 checked · 33 ranked · 6 worth attention · 23 not checked (budget)". "Checked" counts both runs (12 + 30).
- **What changed since run 1:**
  - 3 new accounts: adp.com, entropy3d.example, blueheronboots.example.
  - 25 accounts waiting from run 1's budget were checked this week (shown as one grouped line).
  - 41 accounts unchanged.
  - No account crossed the 50 line. Tinkerframe, Kuvio and adlumen each lost under 1 point to decay.
- **CRM:** diff `a66cbde62b621ce6` proposes 4 creates: Tinkerframe, Kuvio, Halo Group and adlumen. Mentor Robotics and Pagecraft are excluded as unverified domains. **Not applied:** LocalCRM has 0 records and 0 writes. Run 1's v1 diff `0b2a7269b1ff94d9` is still marked "proposed" and should not be applied either; it is stale.

## 6. Credits and model use

| | Firecrawl calls | Credits | Model calls |
|---|---|---|---|
| Run 1 (2026-11-16) | 21 | 147 | 28 (12 extractions, 12 full-page re-extractions, 1 size pass, 2 skeptics, 1 angles) |
| Run 2 (2026-11-17) | 35 | **140** | 33 (30 extractions by 3 agents, 2 skeptic agents, 1 angles) |
| Guard / limits | 60 | 300 | 40 |

- **Project total: about 441 credits confirmed** (154 for feasibility through CP2, plus 147 and 140), plus 5 pending and 2 calls of unknown cost.
- **Agent token use in run 2:** about 750k tokens across the collector (126k), 3 extractors (160–181k each) and 2 skeptics (~115k each). In money terms that's far bigger than the Firecrawl spend, and it isn't in DESK.md's cost table, which counts calls, not tokens.

## 7. What I'm unsure about

1. **Everything learned here rests on my synthetic labels.** The loop's mechanics are demonstrated: labels → proposal → replay → refusal guard → applied version → next run. Whether the rules are right is not. A real label pass by Aryaman, or by someone at lemlist, is the missing piece.
2. **adlumen stays above the line although labelled reject.** Its page states no size, and it names Apollo, an SMB-tier tool, alongside Salesloft and Outreach. Neither rule can express "sells to enterprise and mid-market". Options:
   - treat any `enterprise_stack` note as a fit penalty;
   - let human/synthetic rejects keep an account out of the CRM diff (today adlumen is in diff `a66cbde62b621ce6` despite the reject label).
   Both need a decision.
3. **The weight proposal is naive.** The confirmation-rate counter blamed the hiring signal for rejects that were about size. I didn't apply it. A fix: only reject reasons that question the signal (stale, wrong company, not a sales role) should count against a signal's weight.
4. **Domains are still the biggest data risk.** Two of six top accounts are unverified (kept out of the CRM). Other issues, all flagged by the skeptic:
   - Aether links aether.example, not the guessed aether.com.
   - "imagix" merged the consultancy with imagixHealth.
   - Entropy3D vs. Turnview is unclear.
   - Indeed rows mapped jobs to ATS/payroll hosts: `ultipro.com` was a WebPhys job and `adp.com` a Clipcard job. The ATS fix is in `fetch.py` (tested), but **adp.com still sits at #24 (38.6)** because it fell outside the skeptic band. It's below the line and out of the CRM, but it is wrong.
5. **Skeptic verdicts don't carry across runs.** MiniVault's run-1 downgrade didn't apply in run 2: it rose from 27.9 to 39.3 and wasn't in the review band. Carrying forward downgrades for unchanged postings seems right.
6. **Run 2's date.** It is dated 17 Nov (IST); collection happened at about 19:00 UTC on 16 Nov, so ages count one day older than a strict UTC count. That's conservative, but inconsistent with run 1.
7. **"agent_saved" proves what was saved, not what Firecrawl returned.** Pages were retyped by agents, with name lines and form tails omitted (disclosed per file). The API path closes this gap; it needs `FIRECRAWL_API_KEY` in the environment and `api.firecrawl.dev` allowed by the proxy.

## 8. Reviewer: please check

1. Read `replay-v2-v3.md`, then `replay-v2-v3-recheck.md`. Is keeping the buggy report next to the re-check (rules unchanged, code fixed) the right record?
2. Is −10 for `size_large`, triggered at >200 staff or Fortune/top-100 customers, a sensible general rule? Should ≥1,000 staff exclude outright?
3. Spot-check 3 run-2 accounts against their full pages: Halo Group, Pagecraft and Mentor Robotics (`evidence/<domain>-full.md`).
4. Should a `reject` label keep an account out of the CRM diff (adlumen)?
5. Is not applying the weight proposal, and the reason for it, acceptable for the CP4 sign-off?

**CRM:** diff `a66cbde62b621ce6` is proposed only. Applying it needs Aryaman's OK on that hash.
