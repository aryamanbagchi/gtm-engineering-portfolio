# Research architecture and trust boundaries

The local FastAPI/SQLite application has three modes: keyword candidates, a single-call AI baseline, and the research agent. Buildless JavaScript displays the same immutable records and run snapshots.

## Agent execution

1. The planner reads the public brief only: company name, intended audience, decision question and public homepage URL. It also receives the current date. Its strict plan must cover customer experiences, existing resources and counterevidence exactly once.
2. The controller executes each planned plain-language query through OpenAI hosted web search. Each request permits one search-tool call. Source URLs are accepted only from response annotations/tool metadata. Actual actions are saved.
3. The fetcher selects up to six new pages, alternating company and other sources. Already-saved normalized URLs are not refetched. Each read has HTTPS/public-address checks, redirect limits, 12-second timeout, 1 MB / 16,000-text-character bounds. Failures and duplicates enter the audit. General third-party articles are context, not customer testimony; forum/review host classification is conservative but incomplete.
4. The refreshed evidence collection is saved in a run snapshot. Analysis receives source metadata and an exact deterministic passage catalog. It uses customer and positioning skills with no execution/search tools. The draft and its quote-gate results persist before review.
5. A separate review-model request reads the catalog, draft, source metadata, scope diagnostics and critical-review/experiment skills. It must explicitly retain, revise or withdraw every draft finding and opportunity. It cannot add unknown IDs. Unsupported items are withdrawn; overstated unchanged items are withdrawn. Generated passages are enum-constrained by role (customer, homepage, product) and checked again against stored text.
6. The validated result contains a decision brief, findings, any surviving opportunities, review ledger, limitations and counts. A test-candidate decision is downgraded when no eligible opportunity survives. Citation validity cannot establish semantic correctness.

Public mode: at most six model requests (planner + three searches + analyst + reviewer), three search-tool calls, six direct page reads. Supplied-only mode: analyst + reviewer. No automatic retries or automatic follow-up loops. A user-started challenge is another bounded run referencing a prior saved finding; original runs remain unchanged.

## Privacy and source handling

SourceInput.visibility is public or internal. Internal source text, private company context and prior findings never enter planner/search payloads. Public brief fields must themselves be suitable for search. All supplied evidence is sent to OpenAI in model analysis/review modes. No tools are available in those stages. Provider requests use store:false; this is not a guarantee about all provider retention.

Original supplied/extracted text, SHA-256 hashes, provenance, URL, dates, import attempts and stable IDs persist in SQLite. Publication dates are not guessed. Retrieved HTML is converted to text; the response hash is retained, not the full HTML response. Quotes allow whitespace normalization only. Long paragraphs are catalogued in contiguous bounded chunks; full records remain available for source inspection.

Exact/near duplicate checks operate within role, synthetic status and visibility. Public/internal copies retain separate access provenance. Source groups are based on explicit groups or normalized URLs, not assumed customer identity. Topic counts cannot establish prevalence.

CLI public examples export to outputs/. Any retained or attempted internal import routes CLI exports to ignored outputs/private/. User-requested report downloads include original evidence and need appropriate handling. Synthetic fixtures remain labelled and cannot establish real-world recommendations.

## Persistence and failure

SQLite stores studies, sources, import attempts and JSON run snapshots. Stage events, plan, actual search actions, provider usage, draft, final review and skill hashes are retained. Completed runs reopen without model calls. On process startup, previously running jobs become failed/interrupted. This is not a resumable production queue. One investigation at a time is permitted through the UI. Avoid CLI/UI concurrency because startup recovery is process-local.

## Known reasoning limits

Strict output and evidence gates constrain identity and attribution. They do not prove entailment, freshness, customer status, causal effect, source independence, full-site coverage or commercial usefulness. Reviewer self-criticism can fail. The separate five-case live evaluation matched three of five strict expected actions in both observed runs. Human sample review and qualifications are part of the deliverable.
