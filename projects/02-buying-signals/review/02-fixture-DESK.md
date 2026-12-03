# This week: 1 account worth attention for lemlist (15 found, 10 dropped)

> **FIXTURE RUN.** Built from real rows saved during the 16 Nov 2026 feasibility check (`workspace/_feasibility/`) and real page excerpts. Skeptic verdicts and angles were written by hand for the test, not by a live skeptic run. Not a weekly result.

Run `fixture-2026-11-16` · 2026-11-16 · rules v1 · score = fit (0-40) + decayed signals (0-60)

| # | Account | Score | Why (one line) | Freshest signal | Angle | Evidence |
|---|---|---|---|---|---|---|
| 1 | **Kuvio** (kuvio.example) | 62.2 | Hiring: Sales Development Representative (SDR), posted 2 d ago; names Apollo, Instantly · mentions lemlist | 2026-11-14 | `execution-layer-not-database` | [post](https://jobs.workable.com/view/FIXTUREposting0000001/remote-sales-development-representative-(sdr)-in-buenos-aires-at-kuvio) |

## Also ranked, below the 50 line

| # | Account | Score | Why (one line) | Freshest signal | Angle | Evidence |
|---|---|---|---|---|---|---|
| 2 | **ClearLedger** (clearledger.example) | 35.0 | Hiring a sales leader: Head of Sales, posted 12 d ago | 2026-11-04 | `no_angle` | [post](https://jobs.workable.com/view/FIXTUREposting0000003/hybrid-head-of-sales-in-london-at-clearledger) |

## What to say (angle, one line each)

- **Kuvio** `execution-layer-not-database`: If multichannel sequences are what wins switchers, a team running email, LinkedIn and WhatsApp at 40-60 touches a day is the case to test.
- **ClearLedger** `no_angle`: Nothing on the page links to a lemlist finding; the new leader will build the sales motion for a new product.

## Score breakdown

<details><summary>Kuvio: 62.2 = fit 26 + signal 36.2</summary>

- fit 26 = b2b_seller 10 + outbound_motion 10 + multichannel_need 6
- uses_outbound_tooling: not counted: same post already scores tool_named (one line of evidence counts once)
- hiring_outbound 'Sales Development Representative (SDR)' · date 2026-11-14 (exact) · state live · points 28.6 · tool_named +7.6 (Apollo, Instantly)
- signal 36.2 · domain source: board

</details>

<details><summary>ClearLedger: 35.0 = fit 20 + signal 15.0</summary>

- fit 20 = b2b_seller 10 + outbound_motion 10
- sales_leader_hiring 'Head of Sales' · date 2026-11-04 (exact) · state live · points 15.0
- signal 15.0 · domain source: board

</details>

## Probably already lemlist customers (not scored)

- none this run

## Watch: funding only (not ranked)

- Mosaiq (mosaiq.example): Seed (seed funding) 2026-11-12 · funding counts only as a bonus on top of a hiring signal

## Dropped and why (10)

| Account / posting | Reason code | Detail |
|---|---|---|
| Citadel Security Systems (citadelsec.example) | `below_fit_threshold` | fit 10 < 15; sales-leader signal gated (fit < 20) |
| Pavilo (pavilo.example) | `signal_expired` | hiring_outbound 'Sales Development Representative': 183 days old > max age 90 |
| ShadeRack (shaderack.example) | `signal_expired` | hiring_outbound 'Sales Development Representative': 137 days old > max age 90 |
| Hustlr Ltd. (hustlr.example) | `staffing_on_behalf` | posts for an unnamed client; the real buyer is unknown |
| InnerScale (innerscale.example) | `stale_or_evergreen` | hiring_outbound 'Sr. Sales Development Representative': posted 1606 days ago yet still listed open (evergreen) |
| EdgeNorth Digital Infrastructure: Seed | `blocked_domain_host` | pr.report is a press/aggregator/job-board host |
| (no company): Revenue Enablement Readiness Manager - SDR | `title_false_positive` | enablement_or_trainer |
| (no company): Senior DSP/SDR Engineer - Myworkdayjobs.com | `title_false_positive` | radio_or_telecom_sdr |
| Fashion Retail Group: Fashion Sales Advisor - Harbour Town Hilton Head | `title_false_positive` | place_name |
| Snap Molar Labs: Sales Development Representative (SDR) - Inbound Sales | `title_false_positive` | inbound_only_role |

Merged, not dropped: 0 duplicate posting URL(s) and 3 same-role postings counted once.

## Not evaluated this run

**2 candidates not evaluated this run: budget** (scrape budget 4; pre-ranked by signal score from search rows, no fit). They are not dropped and carry over to next week: emberlabsinc.example, pervado.example.

## What changed since last run

First run: nothing to compare.

## Proposed CRM changes

1 company record change(s) proposed for LocalCRM · diff `718558fe2a34d09a` · status **proposed** · see `runs/fixture-2026-11-16/crm_diff.json`. Applied only with `crm-apply --approve <hash>` after review.

## Method, cost and honest limits

| Step | Firecrawl calls | Credits | Model calls | Note |
|---|---|---|---|---|
| hiring_outbound titles (feasibility 01) | 1 | 32 | 0 | 5 more pending |
| posting URL checks (feasibility 05) | 1 | 20 | 0 |  |
| sales_leader_hiring titles (feasibility 11) | 1 | 36 | 0 |  |
| funding, Fireround 1 page (feasibility 10) | 1 | 5 | 0 |  |
| page snapshots for pre-ranked accounts (13-16) | 4 | 4 | 0 | fixture: extraction written by hand, not by a model |
| **Total** | **8** | **97** | **0** | guard 300 credits |

- Scoring: each signal is worth weight × 0.5^(age ÷ half-life) and 0 after its max age; undated signals count 50%; aggregator rows not confirmed on the employer's board ×0.8; rounded half-up to 0.1. Fit needs a verbatim quote per rule.
- Signals suggest a company *might* buy; they do not predict a purchase. Coverage is limited to what public job boards and funding feeds show. Weights and thresholds are judgement calls, not calibrated on outcomes.
- Company size is usually not stated on job posts, so size points rarely apply. Labels from one reviewer are not an accuracy figure.
- Known-customer exclusions voicelab.example, ledgerlane.example, spendwise.example are inferred from lemlist's homepage case studies and not yet checked.
