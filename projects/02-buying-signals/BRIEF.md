# Buying-Signal & Account Research Desk

**Status:** Built through CP5 (17 Nov 2026): two live lemlist runs, rules v1–v5 through apply-rule + replay, 64 tests. Labels so far are synthetic (role-played), not a human review. Nothing sent, published or written to a CRM. The build prompt (`BUILD_PROMPT.md`) and `review/` supersede this concept brief where they differ.  
**Greg connection:** Outbound Signal Engine.

## Business problem and proposed capability

Sales teams cannot research every account equally. Given an offering and a supplied list of companies, the system gathers public evidence and explains which accounts deserve attention now.

Example: a seller of onboarding software researches companies announcing expansion, hiring customer-success staff, or publicly discussing onboarding difficulties. These are possible opportunity indicators, not proof of purchase intent.

## Observable outputs

- Ranked accounts using explicit fit and signal criteria.
- Dated source evidence with freshness and uncertainty.
- Reasons to prioritize, exclude or investigate each company.
- Missing information and unsupported assumptions.
- An account research brief and a suggested conversation angle.

Potential business value: improved research efficiency and targeting of qualified opportunities. Pipeline, meetings and revenue must not be invented or implied as measured results.

## Demonstration concept

Compare several accounts. Open the evidence behind a strong fit, inspect an excluded account, and show a stale signal losing relevance. Change a qualification criterion and show a justified change in prioritization. The reviewer should understand both the ranking and its limitations.

## Reuse opportunities

- [OpenOutbound](https://github.com/xyluxx/openoutbound), Apache-2.0: actual public job-board and website-change collectors, evidence handling and account-research infrastructure. Early release; fixture tests do not prove live provider behavior.
- [Graphed Enrichment Tables](https://github.com/graphed-inc/marketing-skills/tree/main/skills/enrichment-tables), MIT: research-table interface, dependent columns and queued enrichment. Paid services and gateway/auth coupling need consideration.
- [n8n](https://n8n.io/workflows/categories/marketing/): optional scheduling and connectors; separate platform license.
- [Grok Bot](https://x.ai/bot) or [X Search](https://docs.x.ai/developers/tools/x-search): optional relevant public signals; neither is a required dependency.

These may be alternative foundations. Adopting both complete application stacks is not an agreed design.

Aryaman's contribution: fit rules, source verification, deduplication, freshness, false-positive handling, and business-specific prioritization.

## Feasibility and limitations

A small supplied account list and a few accessible signal types can support a 1–2 day prototype. A complete autonomous SDR platform, broad person/contact enrichment, deliverability, CRM synchronization and live sending are outside that estimate.

Public company sources may be enough; contact data is not essential for the core demo. Some enrichment providers require keys and paid credits. Signals vary across industries. This project is most directly relevant to B2B sales motions.

## Hiring signal

Public data integration, APIs, account research, qualification, explainable decision rules, and GTM workflow judgment. Useful to GTM Engineering, RevOps, sales operations and growth teams.

A skeptic will ask whether the ranking predicts anything useful. The prototype can demonstrate defensible research and qualification, not validated purchase propensity without outcome data.

Architecture, selected components and exact scope await the start command. No outreach is authorized or sent.
