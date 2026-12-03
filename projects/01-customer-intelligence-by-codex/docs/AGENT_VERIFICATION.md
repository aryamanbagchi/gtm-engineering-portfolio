# Agent upgrade verification — 12 November 2026 (IST)

Status: working local research workflow, live challenges and evidence inspection verified. Reasoning quality remains mixed. No founder/commercial validation, internal customer dataset or production adoption established.

## Automated checks

22 offline tests pass (`.venv/bin/python -m unittest discover -s tests -q`). Both JavaScript files pass `node --check`.

The original 11 behavior tests remain. Added checks cover: public-search boundary excluding internal evidence and private context; metadata-only discovered URLs; community-vs-product classification; complete reviewer decisions and prohibition on new advice IDs; automatic withdrawal of unsupported or unchanged overstated claims; conservative test-candidate downgrade; invalid challenge quotations; persisted supplied-only draft/review; visible agent failure and invalid parent; public/internal provenance separation; actual execution of three planned query requests with failed reads retained; long-paragraph catalog coverage; and homepage-only generation citations.

These tests exercise contracts and failure handling, not general semantic correctness.

## Actual live workflows

All used the configured local key, with provider bodies/credentials excluded from logs. One initial sandbox network failure was saved visibly and then rerun with network permission. No automatic retries.

| Saved run | Model requests | Recorded total tokens | Result |
|---|---:|---:|---|
| run_f7aa99738ed64c05 | 4 | 42,005 | 5 findings / 1 opportunity; 3 pages read, 3 failed; small reviewer retained all drafts |
| run_499c439155754ecc | 4 | 73,960 | 5 findings / 1 opportunity; 6 new pages processed; separate gpt-4.1 reviewer retained all drafts |
| run_8c06137cd816436c | 6 | 100,778 | Live browser challenge: 3 executed searches, 4 newly processed pages, 2 failed reads; 3 findings / 0 opportunities passed final source-role gates; 5 draft items revised |
| run_e7555ca9b7b04b78 | 2 | 84,674 | Supplied-evidence-only refinement with stricter role-constrained citations: 4 findings / 1 investigate-first opportunity, no quote/reference rejections; 5 draft items revised |

The first run is in study_2115063c9f144d19; later runs are in study_36ad9230047d486c. Original single-call prototype runs remain separately saved and documented in VERIFICATION.md.

**Observed defects and corrections:** discovery originally passed serialized JSON into a non-reasoning search request, producing an unsuitable query. Planner tasks were not guaranteed to execute individually. The controller now executes three separate plain-text queries, with current date supplied to the planner. This was observed live in run_8c06137cd816436c. The reviewer also selected product-doc passages as homepage comparisons, so drafts were withheld. Separate source-role enums now constrain generation, followed by the existing deterministic role check; run_e7555ca9b7b04b78 verified that contract live.

Token usage was high, partly because long source hashes repeated in catalog/schema enums. The final code uses compact run-local passage labels while retaining stable source identifiers. That representation change passed contract tests but was not followed by another paid run; no measured savings or latency improvement is claimed. Billed dollar cost was not checked.

## Research actually collected

The sample starts with 9 attributed public excerpts / 5 source groups / 7 feedback items. Later study snapshots contain 19 retained records / 15 source groups. Whole new pages count as documents, not individual customers. Five already-saved URLs were skipped during the three-search challenge. New pages included official learning resources, academy/quickstart material, educational pages and community discussions. Some third-party review pages failed the 16,000-character bound; Trustpilot returned 403 in an earlier run. Every attempt remains visible.

Public pages can be promotional or irrelevant. Final source classification treats general third-party pages as research context, not automatic customer testimony; this classifier change was checked offline. Earlier immutable runs retain their earlier classifications. No verified customer identity or representative sample is claimed. The reports include original collected text for private inspection; access/reuse limitations must be reviewed before public redistribution.

## Semantic evaluation — expectations fixed before execution

Five synthetic scenarios in evals/cases.json: historical overgeneralization, falsely missing guides despite current docs, an opposite-meaning/negated statement, generalizing an external integration problem, and a valid narrow control. One review-model request per evaluation, no public research.

- First evaluation: **3/5** expected actions; 5,031 total tokens. Preserved in outputs/review-evaluation-v1.json.
- Revised review instructions, same expectations: **3/5**; 5,282 total tokens. Full result in outputs/review-evaluation.json.
- Both runs revised the negation case rather than withdrawing the asserted frustration, and unnecessarily revised the valid control. The first also withdrew the missing-guide claim; the second revised it to an attributed historical statement. Both actions were allowed for that case.

The evaluation measures five expected review actions, not factual accuracy, commercial usefulness or an independent human benchmark. The second run did not demonstrate an improvement on that metric. No further tuning calls were made after that result. The prompt revision and failures remain inspectable rather than hiding a poor run.

## Hand-checked final sample

The final example has explicit engineering review notes, displayed in the UI and report without altering raw model output:

- The 2021 self-hosting and affordability quotations support narrow historical opinions. The broader titles were materially narrowed.
- The 129-character homepage excerpt cannot establish a site-wide omission or navigation failure. Some brief/rationale wording still overstates that scope.
- The deployment-methods excerpt does not establish ease, persistent difficulty, guide quality or lower ongoing effort. The model continues to overread it in factual assessments, which remain labelled unverified.
- A qualification calls self-hosting free without current pricing verification; do not reuse it as a product promise.
- The proposed opportunity is a discoverability investigation. Its engagement-focused evaluation still needs task-outcome metrics, product checks, guardrails and a proper controlled-test plan before use.

Source spans were checked against stored original text. This establishes attribution, not entailment.

## Browser and persistence

In the running local interface: reopened saved study after process restart, triggered a real public challenge, observed progress and completion, inspected planned/actual searches and failed reads, opened final decision and revised interpretation, inspected original highlighted historical passage with date and provenance, and downloaded the final report. Download completed at Downloads/customer-intelligence-report (1).html. Portable copy: outputs/agent-report.html.

Narrow-layout screenshot inspection confirmed readable stacked cards, the decision brief, next move and uncertainty. Decision content was moved ahead of technical counts; no exhaustive device, keyboard or browser audit. Screenshots: outputs/agent-workspace.jpg and outputs/agent-evidence.jpg. The existing earlier interface screenshot is retained.

## Remaining validation

No authorised real internal customer material was available, so improved results from internal data are a hypothesis, not an observed outcome. The synthetic internal template verifies the input shape only. No actual analytics, support or CRM connector was added. No founder user test, controlled business experiment, production security audit, comprehensive adversarial evaluation or reliability guarantee. Hosted search may retrieve stale, irrelevant or inaccessible material. Model critique can share errors with the draft. Human review remains necessary.

Final artifact check: all 32 displayed citation references in the final run resolved to stored original source text. The configured credential was absent from 47 deliverable text files scanned (excluding local .env, database and environment).
