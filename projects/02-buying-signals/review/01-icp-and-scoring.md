# CP1: ICP v1 (draft), schema and scoring, before any collection code

**Date:** 16 Nov 2026 · **Status:** waiting for review, then Aryaman confirms the ICP · **No collection code written.**

Files to look at:
- `workspace/lemlist/ICP.draft.json` (git-ignored): the full draft. It becomes `rules/v1.json` only after Aryaman confirms it.
- `workspace/_feasibility/13-scrape-kuvio-excerpt.md` and `14-scrape-clearledger-excerpt.md`: two new page snapshots (1 credit each) so the hand-scored "strong" and "borderline" accounts rest on real quotes, not guesses. **Feasibility + CP1 credits: 150 confirmed, 5 pending, 2 calls of unknown cost.**

No test output yet; tests start at CP2.

## 1. Review points applied

| Review item | What changed |
|---|---|
| Must-fix 1: agencies | Two separate rules. `staffing_on_behalf` (unnamed client) is an **exclusion**. `outbound_agency` (hiring for itself) is a **fit rule worth +4**. InnerScale drops for `stale_or_evergreen`, not for being an agency (section 5.3). |
| Must-fix 2: sales-leader flood | `sales_leader_hiring` counts only when `fit_score ≥ 20`. Weight 18 vs. 30 for `hiring_outbound`. |
| Must-fix 3: inferred domains | Every account carries `domain_source` (`board`, `provider`, `company_page`, `inferred_slug`, `search`). `inferred_slug` caps `signal_score` at 30. There's a blocklist of press, aggregator, job-board and social hosts that can never be an account domain. |
| Must-fix 4: credits | Per-run guard of 300 credits: stop collecting, score what is in hand, print "stopped at credit guard". Credits are logged per step in DESK.md. |
| Q1 | `sales_leader_hiring` replaces "new sales leader". |
| Q2/Q3 | Funding is built last, uses at most 1 Fireround page per run, and is **bonus only**. Funding-only accounts go to a **Watch** list. |
| Q4 | `probable_existing_customer` goes in its own section, not scored and not hidden. |
| Decisions kept | LocalCRM only, no HubSpot calls, no weekly cap. |

## 2. ICP v1 (summary of `ICP.draft.json`)

**Who lemlist sells to, per its brief:** small B2B outbound teams (founders, SDRs, sales teams of 2–20) at B2B SaaS companies **and lead-gen agencies**.

### Fit rules (0–40; unknown = 0, every point needs a verbatim quote or a provider field)

| Rule | Points | Test |
|---|---|---|
| `b2b_seller` | 10 | Sells to businesses |
| `outbound_motion` | 10 | The company itself does cold/outbound prospecting, sequences or SDR pipeline |
| `size_small` / `size_mid` | 8 / 5 | Stated or provider headcount 1–50 / 51–200 (mutually exclusive) |
| `multichannel_need` | 6 | Outreach named on ≥2 of: email, LinkedIn, phone, WhatsApp, SMS |
| `uses_outbound_tooling` | 6 | Post names a sequencing or prospecting-data tool |
| `outbound_agency` | 4 | Lead-gen / outsourced-SDR agency hiring for itself |

The rules can add up to 44, so fit is capped at 40. Thresholds: rank only at fit ≥ 15; `sales_leader_hiring` needs fit ≥ 20; funding without another signal needs fit ≥ 30.

### Signal types

| Type | Weight | Half-life | Max age | Type cap | Gate |
|---|---|---|---|---|---|
| `hiring_outbound` | 30 | 30 d | 90 d | 35 | none |
| `tool_named` (bonus on the same post) | 8 | 30 d | 90 d | 8 | rides on a hiring_outbound post |
| `sales_leader_hiring` | 18 | 45 d | 120 d | 18 | fit ≥ 20 |
| `funding` (pre-seed, seed, Series A) | 12 | 60 d | 180 d | 12 | needs a live hiring/leader signal, or fit ≥ 30; else Watch |

### Angles (one per kept account, or `no_angle`)

`execution-layer-not-database`, `bill-creep-drives-instantly-switch`, `human-support-is-the-wedge`, `complexity-vs-one-session-promise`, `instantly-lockin-and-upsell`, `workflow-breakage-risk`.

`deliverability-at-scale-gap` is left out because Project 1's skeptic dropped it. The model may only pick from this list. Because the brief's findings are hedged, every angle line is written conditionally ("if X, then…").

## 3. Scoring formula (goes into the README unchanged)

```
age_days        = run_date − posted_date   (whole UTC days)
contribution    = weight × 0.5 ^ (age_days / half_life_days)        if age_days ≤ max_age_days
                = 0, listed as "expired"                            if age_days > max_age_days
undated         → contribution = 0.5 × weight (no decay), labelled "undated"
approximate     → relative date ("13 days ago") anchored to fetched_at, +1 day, labelled "approximate"
× 0.8 if the posting was not confirmed on the employer's board (aggregator row)
× 0.5 if the skeptic downgraded that signal
each contribution rounded to 1 decimal

signal_score = min(60, Σ min(type_cap, Σ contributions of that type))
               and ≤ 30 if domain_source = inferred_slug
fit_score    = min(40, Σ points of fit rules with evidence)
score        = fit_score + signal_score                      (0–100)

order: score desc → freshest live signal date desc → domain asc
```

- **Ranked list:** not excluded, fit ≥ 15, and at least one live non-funding signal (or funding allowed by its gate).
- **"Worth attention" line:** score ≥ 50.
- **Skeptic reviews:** the top 15, plus every account scoring 40–55.
- **Duplicates:** one signal per company per role family per run. The same role in four cities counts once; the freshest is kept and the rest are listed as merged.

## 4. Reason codes, each with a real example

| Code | When it applies | Real example (raw file) |
|---|---|---|
| `self` | lemlist.com | None in the sample; covered by a fixture test at CP2 |
| `competitor_or_adjacent_vendor` | Named competitor, or sells outbound/sales-data/AI-SDR tooling | Leadsmith, "sales intelligence and B2B lead generation" [07]; Chatora, "AI sales agents for ecommerce businesses" [10] |
| `known_public_customer` | Named on lemlist's own site | VoiceLab, SpendWise, LedgerLane appear in lemlist homepage case studies (Project 1 `sources-company.json`). **The domains are my inference.** None appeared in the sample. |
| `staffing_on_behalf` | Staffing/recruiting marketplace posting for an unnamed client | Pavilo, posting with no company field [05]; Hustlr Ltd., "Entry-Level SDR - B2B Tech Sales" [01] |
| `title_false_positive` | Keyword hit, not a sales role | "Senior DSP/SDR Engineer" (radio) [01]; "Fashion Sales Advisor - Harbour Town Hilton Head" (place name) [11]; "Revenue Enablement Readiness Manager - SDR" [01]; "SDR - Inbound Sales" at Snap Molar Labs (inbound only) [01] |
| `blocked_domain_host` | Only domain is a press/aggregator/board host | EdgeNorth Digital Infrastructure → `pr.report` [10]; aggregator labelled the employer "Indeed" [03] |
| `company_unresolved` | No company name and no usable domain | `careers-americas.icims.com/jobs/10001` "Revenue Enablement… SDR" [01]: the icims host names no employer |
| `stale_or_evergreen` | Posted >365 d ago but still open, or seen across runs longer than max age (from run 2) | InnerScale, posted 2022-06-24, still "open" [05] |
| `signal_expired` | Every signal older than its max age | ShadeRack SDR posted 2026-07-02 = 137 d > 90 [05] |
| `below_fit_threshold` | Fit < 15, or a leader-only account with fit < 20 | Alpine Merino "Head of Sales: North America" (apparel brand) [11]; QRT Group, "Head of Sales… (MICE)" (hospitality) [11]. Both are fit by my reading of the titles; real runs need a snapshot. |
| `funding_only_watch` | Funding is the only live signal and fit < 30 | Mosaiq, seed 2026-11-12 [07, 10]: shown on Watch, not ranked |
| `probable_existing_customer` | Post names lemlist as THE tool in use or required | **No positive example in the sample.** Counter-example: Kuvio lists "(Apollo, Lemlist, Instantly o similar)" as nice-to-have [13]. That is one option in a list, so it does **not** trigger the rule. |
| `duplicate_merged` | Same role family at one company, several postings | Citadel "Regional Head of Sales, Threat Prevention (East)" × 4 cities [11]; Qlyx/"Indeed" same URL [03] |

There are also skeptic codes: `skeptic_not_in_snapshot`, `skeptic_wrong_company`, `skeptic_repost`, `skeptic_stale`, `skeptic_competitor_or_vendor`, `skeptic_existing_customer`, `skeptic_staffing_on_behalf`, `skeptic_not_a_sales_role`.

## 5. Three real accounts scored by hand (run date 2026-11-16)

### 5.1 Strong: Kuvio (`kuvio.example`, domain_source = `board`, country AR, LatAm market)

| Part | Evidence (verbatim, [13]) | Points |
|---|---|---|
| `b2b_seller` | "Investigar y mapear cuentas target (fintechs, SOFIPOs, bancos, BPOs)…" | 10 |
| `outbound_motion` | "Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)" | 10 |
| size | Only "En early stage"; no headcount | 0 (unknown) |
| `multichannel_need` | Same quote: email + LinkedIn + WhatsApp | 6 |
| `uses_outbound_tooling` | "Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)" | 6 |
| **fit** | | **32** |
| `hiring_outbound` | SDR, posted 2026-11-14 → age 2 d, board `open` [01]: 30 × 0.5^(2/30) = 30 × 0.9548 | 28.6 |
| `tool_named` | Apollo, Instantly named on the same post: 8 × 0.9548 | 7.6 |
| **signal** | 28.6 + 7.6 (under the caps) | **36.2** |
| **score** | | **68.2**: ranked, above the 50 line, sent to the skeptic (top 15) |

- Angle (draft): `execution-layer-not-database`. *If* multichannel sequences are what wins switchers, a team running email + LinkedIn + WhatsApp at 40–60 touches a day is the case for it.
- `probable_existing_customer` does not fire: lemlist appears only as one "o similar" option.

### 5.2 Borderline: ClearLedger (`clearledger.example`, domain_source = `board`, country GB)

| Part | Evidence (verbatim, [14]) | Points |
|---|---|---|
| `b2b_seller` | "ClearLedger helps companies manage their software and AI spend." | 10 |
| `outbound_motion` | "Our sales team runs a proven outbound motion that delivers a steady, reliable pipeline." | 10 |
| size | "nine full-cycle Account Executives", but no headcount | 0 (unknown) |
| multichannel / tooling | Not stated | 0 |
| **fit** | | **20**: exactly at the leader gate |
| `sales_leader_hiring` | Head of Sales, posted 2026-11-04 → age 12 d [11]: 18 × 0.5^(12/45) = 18 × 0.8312 | 15.0 |
| **signal** | | **15.0** |
| **score** | | **35.0**: ranked, below the 50 line, outside the 40–55 skeptic band |

Why it's borderline: one fit point less and the leader signal wouldn't count at all. The company already has 9 AEs and RevOps, so it probably runs a sequencing tool already. The real hook is the line "Develop and test the sales motion for a forthcoming product…". Angle (draft): `human-support-is-the-wedge` or `no_angle`. I lean `no_angle`, because nothing on the page links to a lemlist finding.

### 5.3 Dropped: InnerScale (`innerscale.example`, domain_source = `inferred_slug` from greenhouse slug `innerscale`)

| Step | Result |
|---|---|
| Company-level exclusions | **None.** It is an outsourced-SDR agency hiring for itself, so `outbound_agency` applies (+4 fit) and it is *not* excluded. |
| `hiring_outbound` + `tool_named` | Posted 2022-06-24 → age 1,606 d > 90, so both expired (0). Older than 365 d yet board says "open" [05], so it gets `stale_or_evergreen`. |
| signal | 0. The `inferred_slug` cap of 30 is moot. |
| **Outcome** | **Dropped: `stale_or_evergreen`** (shown in "Dropped and why" with the 2022 date and evidence link) |

### 5.4 Other edge cases the maths must handle (also from the raw files)

| Account | What happens | Numbers |
|---|---|---|
| Ember Labs [05] | SDR + Apollo/Instantly named, 60 d old | hiring 30 × 0.25 = 7.5; tool 2.0; fit not yet evidenced → probably below 15 until a snapshot is read |
| ShadeRack [05, 06] | 137 d > 90 | `signal_expired`, even though its fit evidence is strong ("around 15 people", multichannel, Apollo) |
| Pervado [01] | Undated index row, not confirmed on board, domain from slug | 30 × 0.5 × 0.8 = 12.0; inferred-slug cap 30 (not binding); fit unknown → `below_fit_threshold` until read |
| Glassdoor "13 days ago" rows [01] | Approximate: age = 14 d | 30 × 0.5^(14/30) = 21.7 × 0.8 unverified = 17.4 |
| Mosaiq [07, 10] | Funding only, 4 d old | 12 × 0.5^(4/60) = 11.5 would count only with fit ≥ 30; otherwise Watch |

## 6. Ledger schema (SQLite, `journal_mode=TRUNCATE`, all writes via `desk.py`)

- `accounts(domain PK, name, domain_source, country, segment, first_seen_run)` and `aliases(alias, domain)` for merged spellings
- `signals(id, domain, type, title, source_url, fetch_tool, fetched_at, posted_at, date_precision[exact|date|approximate|unknown], board_status, fields_json, quote, snapshot_path, snapshot_sha256, run_id, dup_of)`. **`fields_json` is checked against an allowlist; keys like name/email/phone/linkedin are rejected, and quotes containing an email address or phone number are rejected.**
- `fit_evidence(domain, rule_id, quote, snapshot_path, run_id)`
- `runs(id, run_date, rule_version, credits_by_step_json, firecrawl_calls, model_calls, stopped_at_guard)`
- `scores(run_id, domain, fit, signal, total, breakdown_json, rank, status[ranked|watch|dropped|existing_customer], reason_code)`
- `skeptic(run_id, domain, verdict[keep|downgrade|drop], signal_ids, reason_code, note)`
- `labels(domain, label[keep|reject], reason_code, note, synthetic, created_at)`
- `rule_versions(version, sha256, applied_at, reason, override_reason)`
- `crm_companies(domain PK, name, signal_desk_score, signal_desk_top_signal, signal_desk_signal_date, signal_desk_angle_id, signal_desk_evidence_url, signal_desk_rule_version, signal_desk_run_id)`, which mirrors HubSpot's companies object
- `crm_proposals(run_id, diff_hash, diff_json, status)`, `crm_writes(diff_hash, domain, before_json, after_json, applied_at)`, `audit(ts, actor, action, detail)`. The audit log is append-only.

## 7. What I'm unsure about

1. **Size is almost always unknown.** Neither job page states a headcount, so `size_small` and `size_mid` will rarely fire, and the effective fit ceiling is ~36. Options: leave it (honest), or add a cheap headcount lookup later. I'd leave it for v1.
2. **The negation check is English-centred.** Project 1's negator list includes "no", which happens to cover Spanish, but not "nunca", "sin", "pas", "ne". Kuvio's post is Spanish. I'd add a few ES/FR/DE negators to the copied gate and note the change.
3. **Fit thresholds (15 / 20 / 30) and weights are my judgement.** They are not calibrated against outcomes and the README will say so. The learning loop at CP4 is where they get corrected.
4. **Known-customer domains** (voicelab.example, spendwise.example, ledgerlane.example) are inferred from names on lemlist's homepage.
5. `outbound_agency` can push an agency's fit to 40 easily. That is intended, but agencies with many SDR posts could dominate the list. The per-type cap (35) limits this.

## 8. Reviewer: please check

1. Recompute Kuvio (68.2) and ClearLedger (35.0) from the quotes and the formula. Do the numbers follow?
2. Is the `probable_existing_customer` line right? Kuvio's "Apollo, Lemlist, Instantly o similar" does **not** count as a customer signal.
3. Should ClearLedger-type accounts (strong team, new leader, no outbound hiring) rank at 35, or should leader-only accounts sit on the Watch list like funding-only ones?
4. Are the weights and half-lives sensible relative to each other (hiring 30/30 d, leader 18/45 d, funding 12/60 d), and is max age 90 d for hiring too strict? ShadeRack still has the role open after 137 d.
5. Is the blocked-host list complete enough for v1, and is `company_unresolved` the right outcome for icims/workday rows with no employer?

**For Aryaman:** please confirm or edit the ICP (fit rules, thresholds, weights, the agency +4, the known-customer list). On confirmation it becomes `rules/v1.json`.
