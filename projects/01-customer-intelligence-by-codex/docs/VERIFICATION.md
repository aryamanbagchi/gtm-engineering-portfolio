# Verification — 12 November 2026 (IST)

Status: working local prototype verified; semantic limitations remain. No commercial validation or public deployment.

## Executed checks

` .venv/bin/python -m unittest discover -s tests -v `: **11 tests passed**, using isolated temporary SQLite databases and mocked provider failures, with no paid calls in the test suite. `node --check static/app.js`: passed.

| Behavior | Observed result |
|---|---|
| Structured output contract | Pydantic accepts expected shapes, rejects unknown fields; provider payload uses strict JSON schema. Live Responses calls completed. |
| Quote attribution | Whitespace normalization resolves original offsets. Invented/altered quotes and incorrect source roles are rejected. Full original supplied context remains available. |
| Duplicate support | Exact, punctuation/case-normalized and obvious near-identical inputs do not add retained records or inflate support; attempts remain in audit. Shared-page grouping tested. |
| Unsupported recommendation | Missing finding, bad quote, wrong website role and absent homepage comparison reject dependent recommendations. Single-source and synthetic recommendations are qualified. |
| Failure visibility | Invalid imports remain failed in audit. Mocked HTTP 403 source and HTTP 429 model failures remain visible. Restarted in-progress runs become failed, with no partial result accepted. |
| Persistence | Completed snapshots reopen unchanged after new imports and database initialization; saved public study reopened in the browser after server restart. |
| Report | Escapes source HTML; completed run exported to standalone HTML. Browser download completed at `Downloads/customer-intelligence-report.html`. Portable project copy is `outputs/n8n-report.html`. |
| Local controls | Cross-origin writes and unexpected Host headers rejected. Basic local/private URL cases blocked. |
| Live URL ingestion | `https://example.com` read successfully: 171 extracted text characters. Result and response hash in `outputs/url-check.json`. One static page is not evidence of compatibility with every website. |
| Browser flow | Observed company/evidence area, real model run progress and completion, saved history selection, insights, original source inspector with highlight, opportunity and homepage comparison, qualification notes, and report download. |
| Visual inspection | Interface and source dialog reviewed at the in-app browser's available sizes. Narrow layout readable and stacked correctly; initial wider desktop layout also inspected. Screenshot in `outputs/interface.jpg`. No exhaustive device, keyboard-accessibility or cross-browser audit. |

## Live model runs and discovered errors

Two bounded requests used `gpt-4.1-mini` with the real public sample and configured local key. These are actual executions, not fixture responses. Usage metadata is recorded, but billed cost was not checked.

1. **Version 1** (`run_fcc7156346bd4f8e`): 4,574 input / 1,559 output tokens. The model shortened three findings' quotations with ellipses and changed some wording. Those findings and dependent recommendations were rejected. Two findings remained; zero opportunities passed. An assessment also mistook deployment options for support of maintenance complexity. This failed-quality run is retained in history.
2. **Version 2** (`run_fe81733004674654`): 6,205 input / 1,642 output tokens. Model selected enum-constrained passage IDs; original text restored server-side. Five findings and one opportunity accepted, with 13 distinct supporting spans and six of seven discussion records cited. Two proposed opportunities were rejected for the wrong source type. No quote mismatch in the accepted result. This is one successful sample execution, not an accuracy benchmark.

The second run did **not** eliminate semantic problems. Manual review found:

- f1 generalizes one historical contributor's experience into a plural/current claim. Treat it as one 2021 account only.
- f2 infers a broader regional affordability issue from one historical statement. That inference is unsupported.
- f3 and the first-workflow opportunity have relevant passages, including a positive view of existing courses. The excerpted homepage cannot establish that the whole website lacks resources.
- The ease claim check is logically incorrect: the product excerpt lists deployment methods and neither proves nor contradicts ease. The UI labels the check unverified; explicit engineering review notes explain the error.
- The proposed test plan emphasizes engagement too narrowly. Review notes require confirming resource suitability, task-based interviews, then a pre-specified controlled test with completion metrics, guardrails and a sample-size plan.

These qualifications are stored as `review_notes` on the saved example and included in the portable report. Raw model output is preserved. They are engineering review, not a product-owner approval. New runs do not inherit human review and may still need correction. The generic engine does not contain n8n-specific interpretation rules.

## Unverified or deliberately limited

- No conversion/revenue effect, representative sampling, unique customer count, source independence or production reliability established.
- No automatic semantic entailment guarantee, complete contradiction detection, paraphrase/syndication deduplication, or defense against every prompt injection. Sources are data and the model has no execution tools; adversarial live-model evaluation was not performed.
- Whole-page URL extraction may include boilerplate, fail on blocked/dynamic sites, or lose HTML layout. Original extracted text and a response hash are retained, not the entire raw page.
- URL DNS checks are not a hardened SSRF sandbox. Do not publish this local server as-is.
- English local rules can miss themes and misread negation. They are a dependable processing path, not a semantic substitute for a model or analyst.
- No upstream repository runtime tests performed. External code references were inspected remotely; current sample reuse rights require reassessment before wider publication.
- The requirements lock records the tested environment, not a dependency vulnerability audit.


## Research-agent upgrade

See [AGENT_VERIFICATION.md](AGENT_VERIFICATION.md) for the later multi-stage workflows, 22 passing offline checks, actual public research and challenges, repeated 3/5 semantic evaluation, and residual errors. The original results above remain a historical record rather than being overwritten.
