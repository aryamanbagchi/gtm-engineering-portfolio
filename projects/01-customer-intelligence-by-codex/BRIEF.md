# Customer Intelligence & Positioning Engine

**Status:** Codex-native skill and persistent company memory implemented 12 November 2026. Local behavior and current-session analysis verified; fresh-chat discovery and real CRM reads remain unverified. Earlier browser app preserved. See docs/NATIVE_VERIFICATION.md.  
**Greg connection:** Customer Truth Engine, with company-context elements of Growth OS.

## Business problem and proposed capability

Companies often have scattered customer feedback and messaging that does not reflect what buyers care about. The system takes a company website plus accessible reviews, discussions, feedback, or documented sample conversations and turns the evidence into supported positioning decisions.

Example: a website emphasizes advanced features while the available customer evidence repeatedly emphasizes difficult onboarding. The system surfaces the discrepancy, links the evidence, and proposes a messaging experiment.

## Observable outputs

- Themes: customer problems, desired outcomes, buying objections and customer language.
- Original supporting passages, source links, dates where available, and evidence counts with clearly defined units.
- Comparison with the company's current positioning.
- Proposed homepage messages, FAQs and campaign hypotheses.
- Contradictory evidence, missing information and limitations of the source sample.

Potential value includes better positioning, conversion hypotheses, sales enablement and reduced research effort. None is proven until actually measured.

## Demonstration concept

Start with the website and a bounded evidence collection. Open an important finding, reveal supporting passages, compare it with the homepage, and inspect a proposed change. Show the system rejecting or qualifying an unsupported recommendation. A reviewer should be able to trace a proposed message back to the evidence that motivated it.

## Reuse opportunities

- [LangExtract](https://github.com/google/langextract), Apache-2.0: extraction and source alignment. This is a component, not a finished customer intelligence product.
- [Vantage](https://github.com/macmenes/vantage), MIT: research rubrics and report patterns.
- [Growth OS](https://github.com/nocodework/growth-os), MIT: company context and memory conventions; selected integrations are incomplete.
- [BERTopic](https://github.com/MaartenGr/BERTopic), MIT: optional clustering if corpus size justifies the dependencies.

Meaningful reuse: extraction, traceability, and research structure. Aryaman's contribution: evidence quality, deduplication, categories, contradictions, and the business reasoning connecting findings to actions.

## Feasibility and limitations

A bounded prototype in 1–2 focused days is plausible using a supplied set of accessible sources and a small number of outputs. Reliable collection across many review sites is a separate challenge. Model calls may incur usage charges. No private customer data is required for the prototype.

Repeated quotes, syndicated reviews and a biased public sample can distort results. Quote alignment helps verification but does not establish that the interpretation is correct. The product should not call its sample representative of all customers.

## Hiring signal

Customer research, unstructured-data processing, structured extraction, source traceability, evaluation, and marketing judgment. Useful to product marketing, growth and AI engineering teams.

A skeptic will ask whether the conclusions are useful, whether sources support them, and what Aryaman engineered beyond summarization. The demonstration must make those contributions visible.

The start command was received on 12 November 2026. Architecture and implementation decisions are recorded in the project documentation. Campaign Studio may reuse this project's outputs, but integration is not yet designed.


## Authorised research-agent direction

After plan-only discussion, Aryaman explicitly gave the start command. The product now focuses on a business question, bounded public research, original evidence, skeptical review and a challenge/revision interaction. Public evidence demonstrates exploratory capability; relevant authorised internal evidence can improve company fit but is not guaranteed to improve correctness. No real internal dataset or commercial outcome has been tested. Existing Python/SQLite/UI components are reused. Projects 2 and 3 remain deferred.


## Company memory extension

Authorised by the user's implementation command after planning. Implemented a two-cycle fictional B2B service example with company/customer knowledge, human decision ledger, linked outcomes and later reassessment. Behavior verified with 27 tests and two live model calls; semantic errors and untested baseline comparison are recorded in docs/LEARNING_VERIFICATION.md. Learning means updated evidence/context, not retraining or guaranteed improvement.


## Codex-native company workflow

Authorized after the user approved the eight-file memory plan. The primary new workflow runs in Codex with project-local instructions and a discoverable customer-intelligence skill. Company knowledge, current memory, findings, human decisions and observed outcomes persist on disk. Standard-library Python handles evidence import, quote gates, duplicate/version tracking, bounded packets and saved reports. Codex performs reasoning using its selected hosted model without a separate API call from the helper.

CRM access will be supplied later. Source contracts preserve connector/record IDs, deal/account references, URLs and dates; changed versions remain inspectable. No live CRM integration or scheduled sync is claimed before access and bounded-read verification. Eight core Markdown files comprise three shared files and five per company, with evidence and dated reports stored separately. Verification: 35 project tests pass, skill validator passes, two authored fixture replays and one fresh current-session Codex analysis saved. Other projects and public deployment remain deferred.
