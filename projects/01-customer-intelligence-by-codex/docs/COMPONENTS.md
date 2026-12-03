# Component evaluation — 12 November 2026

Remote README and selected file inspection; no upstream repositories cloned, installed or executed. Moving branch references describe what was inspected, not a reproducible vendored-code audit. Previous research remains preserved in the portfolio research folder.

| Resource | Specific interface / file inspected | License checked | Decision |
|---|---|---|---|
| [LangExtract](https://github.com/google/langextract) | README `lx.extract`, `lx.data.ExampleData`, `lx.data.Extraction`; `pyproject.toml` | [Apache-2.0](https://github.com/google/langextract/blob/main/LICENSE) | Leave out for this bounded corpus. Current package requires Python >=3.10 and brings Google provider, NumPy and pandas dependencies. It offers alignment/chunking/visualization, but source checks and marketing-specific gates remain necessary. Existing Python is 3.9.6. |
| [Vantage](https://github.com/macmenes/vantage) | `skills/vantage/references/html-report.md`; README evidence/scoring conventions | [MIT, macmenes 2026](https://github.com/macmenes/vantage/blob/main/LICENSE) | Reference for an executive decision flow, explicit evidence log and self-contained report. Original implementation and styling; no copied template or score system. Its instructions were read as research, not executed. |
| [Growth OS](https://github.com/nocodework/growth-os) | `core/skills/context/SKILL.md`; durable business/audience/value/positioning context | [MIT, NoCodeWork 2026](https://github.com/nocodework/growth-os/blob/main/LICENSE) | Reference for reusable company context. No adapters or agent orchestration adopted. Saved research already documents incomplete integrations; this build makes no claim to have verified those adapters. |
| [BERTopic](https://github.com/MaartenGr/BERTopic) | README `BERTopic`, `fit_transform`, modular embedding/reduction/clustering stack | [MIT, Maarten P. Grootendorst 2024](https://github.com/MaartenGr/BERTopic/blob/master/LICENSE) | Leave out. A handful of feedback records does not justify embeddings, clustering dependencies or local model downloads. Reconsider for a larger labeled corpus. |

Vantage and Growth OS notices are retained in `licenses/` as conservative attribution for conceptual adaptation. No substantial upstream code is included; no Apache code was copied. External text, brand names and provider services retain their separate rights and terms.

Runtime dependencies are FastAPI, Uvicorn, Pydantic, HTTPX and Beautiful Soup, installed from PyPI in an isolated environment. Their installed distribution metadata contains their license notices. Top-level versions are pinned in `requirements.txt`; `requirements-lock.txt` records the tested full environment. This is not a claim that all upstream test suites or dependency security histories were audited.

OpenAI integration was checked against [official Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses) and the [GPT-4.1 mini model page](https://developers.openai.com/api/docs/models/gpt-4.1-mini). The app uses direct HTTPS rather than an orchestration framework. Graphed, Grok, n8n runtime and Sites hosting are not dependencies.


## Research-agent revision (12 November 2026)

The runtime uses OpenAI Responses hosted `web_search` with the existing provider account, rather than adding a Firecrawl key. The planner generates three purpose-specific queries; the controller executes one search-enabled request per query with `max_tool_calls=1`. Actual search actions and source URLs are retained. Independent bounded HTTP reads establish the evidence ledger; generated search prose is not evidence.

Official sources inspected: [OpenAI web search](https://developers.openai.com/api/docs/guides/tools-web-search) and [Responses create / max_tool_calls](https://developers.openai.com/api/reference/resources/responses/methods/create). Account support was subsequently verified with actual gpt-4.1-mini search calls. Search is a paid API capability, not ChatGPT subscription access.

Firecrawl remains a possible extraction/discovery adapter; it was not installed or adopted. Langfuse was considered for tracing and experiments ([official experiment docs](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)); local persisted research events and authored evaluation JSON were sufficient for this scope. No new runtime dependencies, upstream clones, hosted telemetry or subscriptions were added.

Six original application skills cover planning, public research, customer analysis, positioning, critical review and experiment design. They contain procedures and counterexamples, are loaded per stage, and are not externally installed agent frameworks. The skeptical reviewer defaults to gpt-4.1; other model stages use gpt-4.1-mini. One provider, no parallel agent infrastructure.
