# Customer Intelligence & Positioning Engine

> Secondary build of Project 1 with Codex. The main version is [`../01-customer-intelligence-by-claude/`](../01-customer-intelligence-by-claude/).

## Start here: Codex agent with company memory

**Current direction:** run customer intelligence inside Codex, with local evidence and durable company memory. The earlier browser application is preserved below. The Codex workflow does not start the web server or use the project's OpenAI API key. Codex performs reasoning with the model selected in your chat; model inference is hosted, not offline on the Mac.

Open this folder as a Codex project:

```text
projects/01-customer-intelligence-by-codex   (this folder, in your clone of the repo)
```

Invoke the skill by typing:

```text
$customer-intelligence Review the northstar-demo company workspace. Explain what changed, inspect original evidence, and identify the next useful experiment.
```

Look for **Customer Intelligence** in the skill/slash selector. Exact selector presentation depends on the installed Codex version; `$customer-intelligence` is the explicit skill invocation. If the new skill is absent, reopen/restart Codex. Its appearance in a fresh app chat remains unverified.

### The eight core Markdown files

Three shared files: [AGENTS.md](AGENTS.md), [SKILL.md](.agents/skills/customer-intelligence/SKILL.md), and this README. Five per company: COMPANY.md, MEMORY.md, FINDINGS.md, DECISIONS.md and OUTCOMES.md. Existing research/legacy documentation and dated reports remain additional files.

```text
workspace/companies/<company>/
  COMPANY.md       # editable approved context with source references
  MEMORY.md        # current synthesis, source IDs, status, review date, open questions
  FINDINGS.md      # findings and revision history
  DECISIONS.md     # append-only human choices
  OUTCOMES.md      # observations linked to choices and original evidence
  evidence/        # original text, metadata and import results
  reports/         # immutable completed cycles, Markdown + JSON
  work/            # evidence packets and drafts
  memory.sqlite3   # durable source/event store; generated Markdown can be rebuilt
```

Real company workspaces are ignored by Git. Store credentials through the connector's authentication flow, never in these Markdown files. The public outputs are the synthetic example reports plus the n8n public-evidence runs; in those, third-party page text is trimmed to the cited spans and forum handles are replaced with placeholders. Data read through Codex is processed by the hosted model; local storage is not offline processing or encryption.

### Start a real company

Python 3.9+ is sufficient; no package installation is needed for the native helper.

```sh
python3 tools/memory.py --company workspace/companies/my-company init --name "My company"
```

Then tell Codex:

```text
$customer-intelligence Work with workspace/companies/my-company. Use the company context and supplied documents to investigate our main sales objections. CRM access will arrive later; state what is missing and do not infer deal outcomes.
```

The agent reads relevant originals, evaluates alternative explanations, proposes experiments, validates citations and saves the cycle. When you choose an action, it records that human decision with owner and review date. Later evidence prompts explicit reassessment; it does not automatically approve changes or retrain the model.

Helper contracts: [.agents/skills/customer-intelligence/references/contracts.json](.agents/skills/customer-intelligence/references/contracts.json). Commands: `init`, `import`, `packet`, `commit`, `decision`, `outcome`, `status`, `render`. Run `python3 tools/memory.py --help` for syntax. `status` exposes import/model-output validation failures; `render` rebuilds Markdown from durable records.

### Demonstrate and verify

The local `workspace/companies/northstar-demo` has a completed two-cycle example. On a fresh checkout, create it with:

```sh
python3 -m scripts.native_demo --company workspace/companies/northstar-demo
python3 -m unittest discover -s tests -p 'test_native_memory.py' -v
```

The demo script **replays authored analysis and simulated decisions**. It makes no live model calls. To perform fresh reasoning, invoke the Codex skill against the evidence and ask it to investigate a new question. The script refuses to overwrite an existing company folder.

See [native example memory](outputs/native-example/MEMORY.md), [native verification](docs/NATIVE_VERIFICATION.md) and the original [synthetic source provenance](samples/b2b-learning.json). No real founder benefit or superiority to a strong prompt has been demonstrated.

### Later CRM access

CRM integration is **not connected or implemented as an automatic sync**. The import contract already supports connector namespace, original record ID, deal/account IDs, URL, publication/update date and collection date. Once access is granted, the skill inspects available connector tools and maps bounded reads into this contract. No provider-specific adapter is claimed before that read path is tested.

Changed versions preserve their predecessors; identical imports do not add source support. Near-duplicates are retained for meaning review and grouped conservatively. Source versions and deal IDs are not unique customer counts. Public research remains optional; no private evidence is needed in a public search query.

Native engineering contribution: portable Codex skill, deterministic evidence gates, bounded evidence packets, stale-packet rejection, versioned source provenance, durable decision/outcome history and readable memory that survives chats. Model reasoning and connected-source access are supplied by Codex and authorized providers. The native helper is original Python standard-library code; it adds no framework or upstream repository dependency. Existing reuse attribution is retained below.

## Preserved browser application

**Investigate the customer concern. Challenge the conclusion. Choose the next experiment.**

A local customer-research agent by Aryaman Bagchi. It investigates public sources, combines them with supplied evidence, compares customer concerns with homepage messaging, and subjects the draft to a separate skeptical review. Findings, revisions, failures and original passages remain inspectable.

![Research decision workspace](outputs/agent-workspace.jpg)

**Public evidence** reveals possible positioning opportunities. **Relevant, authorised internal feedback** can improve company and audience fit and help resolve questions public sources cannot answer. More data does not automatically mean a better answer.

This is a portfolio prototype with observed model errors. It has no claimed customers, production adoption, revenue or conversion uplift.

## What makes it useful

- A focused business question directs the investigation.
- Three planned searches cover customer experience, existing resources and counterevidence.
- Search URLs are independently fetched; search summaries never become customer quotations.
- A decision brief explains the next move, unanswered questions, and internal evidence that could clarify them.
- **Challenge this finding** starts a saved investigation against an earlier interpretation.
- A review ledger shows the original draft, revisions, withdrawals and remaining gaps.
- Exact quotations, source roles, duplicate handling and saved snapshots have deterministic checks.
- Internal source text and private context are excluded from search-enabled requests. All evidence still goes to OpenAI in model analysis modes.

## See actual work

- [Saved research report](outputs/agent-report.html): public investigation, source provenance and review qualifications (third-party text trimmed to the cited spans).
- [Challenge report](outputs/challenge-report.html): a live challenge narrowed a broad 2021 self-hosting claim to one historical contributor's account.
- [Semantic evaluation](outputs/review-evaluation.json): five authored synthetic traps, with expected decisions fixed before execution.
- [Verification and remaining errors](docs/AGENT_VERIFICATION.md).
- [90-second demonstration](docs/DEMO.md).

**Evaluation is mixed:** 22 offline behavior checks pass. Both five-case live semantic evaluations matched 3/5 strict expected review actions. The reviewer corrected some overgeneralizations but also rewrote an opposite-meaning finding instead of withdrawing it and unnecessarily revised a valid control. This is not a real-world accuracy benchmark. The source, evaluation outputs and failure history are included so the limitations can be assessed.

## Launch

```sh
cd projects/01-customer-intelligence-by-codex
.venv/bin/python run.py
```

Open http://127.0.0.1:8765. Stop with Control-C. Restart after Python changes.

Fresh setup: Python 3.9+, `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt`. The tested Mac uses Python 3.9.6. No frontend build, local model, Docker or extra services are required.

Copy `.env.example` to `.env` on a new machine. Set `OPENAI_API_KEY`; keep it out of version control and chat. Defaults are `gpt-4.1-mini` for planning/search/analysis and `gpt-4.1` for skeptical review, using one provider. `OPENAI_REVIEW_MODEL` can override the reviewer. Account/model/tool access is checked by actual requests, not assumed from key presence.

## Try it

1. Import the attributed n8n public sample or create a company study with a decision question and intended audience.
2. Add a homepage and customer evidence as text, JSON, or bounded public HTTPS URLs. Mark authorised internal imports explicitly; anonymise them before sharing with the analysis provider.
3. Select **Research agent**, leave public research enabled for discovery, or disable it to analyse supplied evidence only.
4. Open the decision brief and a finding; inspect the actual source text.
5. Challenge a finding, inspect the revised conclusion and research notebook, and download the report.

Saved results reopen without model calls. Replaying a saved result is different from starting a fresh investigation. Fresh installations import inputs and run the live pipeline; portable example reports are available separately.

Public discovery receives only the labelled company name, audience, decision question and public homepage URL. Keep secrets out of those fields. Context and source text are used in analysis without search tools. Internal data is local and unencrypted at rest; do not import material you cannot share with OpenAI. Reports include original supplied records. CLI exports containing internal inputs go under ignored `outputs/private/`.

## Bounded by design

A public investigation makes at most **6 model requests, 3 search-tool calls and 6 direct page reads**. Supplied-only mode makes 2 model requests. No automatic retries or recursive agent loops. Model stages have explicit output-token limits; these are processing limits, not a dollar spending cap. Search has additional provider charges. Usage is recorded; billed cost is not estimated.

The local keyword mode and original single-call AI mode remain available for comparison. The keyword mode is a processing fallback, not a semantic analyst.

30 retained records / 80,000 text characters per study / 16,000 per record. Page reads are HTTPS only, at most 1 MB each, without sign-in or JavaScript. Failures, duplicate imports and already-saved URLs remain visible. Source groups, feedback items, documents and mentions are different units; unique customers are unknown.

## Architecture

```mermaid
flowchart LR
    B[Public research brief] --> P[Research planner]
    P --> S[Three bounded searches]
    S --> F[Fetch and record sources]
    I[Supplied public or internal evidence] --> L[SQLite evidence ledger]
    F --> L
    L --> A[Customer and positioning analysis]
    A --> D[Saved draft]
    D --> R[Skeptical review]
    R --> V[Schema, role and quote gates]
    V --> O[Decision brief and experiment hypotheses]
    O --> C[Challenge a finding]
    C --> P
```

A challenge is a new explicitly started investigation, not an automatic unlimited loop. Tool routing and limits are ordinary Python. [Six readable research skills](skills/) contain procedures, counterexamples and acceptance criteria; skill hashes are recorded in new runs. [Architecture](docs/ARCHITECTURE.md) documents the contracts and trust boundaries.

## Verify

```sh
.venv/bin/python -m unittest discover -s tests -v
node --check static/app.js
node --check static/agent-ui.js
```

Optional paid runs: `.venv/bin/python -m scripts.run_agent` for one public sample investigation; `.venv/bin/python -m scripts.evaluate_review --live` for the five-case review evaluation. Evaluation without `--live` makes no request. Do not run the CLI investigator concurrently with a UI investigation: startup recovery marks interrupted jobs failed.

## Engineering contribution and reuse

Original work: bounded research orchestration, privacy-aware tool routing, evidence ledger, passage and source-role constraints, draft/review contracts, challenge history, evaluation fixtures, inspectable decision interface and report export. OpenAI supplies model inference and hosted web search; Python libraries supply HTTP, validation and web serving. Six application skills are original project instructions, not installed third-party agents.

Vantage and Growth OS informed report and company-context conventions; attribution notices are retained. LangExtract and BERTopic were evaluated but not added. Firecrawl and Langfuse remain alternatives, not runtime dependencies. See [component decisions](docs/COMPONENTS.md).

## Honest limits

Quote alignment establishes attribution, not semantic truth. Model review shares model biases and can retain unsupported conclusions. Public pages may be biased, historical, promotional, inaccessible or incomplete. Automatically collected dates remain unknown when not verified. Third-party articles are research context, not automatically customer testimony. Existing runs retain the classifications used when they ran.

This is a single-user localhost app with no authentication, encryption at rest, production queue or hardened network sandbox. Do not deploy it publicly as-is. Public access does not grant unrestricted republication rights; review excerpt permissions before publishing demo source text. Founder interviews, comparative user testing and commercial outcomes remain unverified.


## Company learning and decision memory — new

Choose **Company learning cycle** and open **Decisions & learning**. The new B2B demo is Fictional · Northstar Automation. All offering details, six deals, transcripts, reviews and outcomes are synthetic. Model analyses were executed live; simulated founder choices are explicitly labelled.

1. Start the B2B learning demo from the welcome screen (or reopen the saved fictional study).
2. Run a cycle on the first evidence batch.
3. Record accept/reject/postpone, action, reason, owner, intended outcome and review date.
4. Import round-two feedback/outcomes. Outcome events link a previous decision and supporting source records.
5. Run a second cycle and inspect the explicit reassessment and newly cited evidence.

The executed example **retains** the ownership-clarity decision; it does not force a revision for presentation. New feedback exposes a service-fit issue for buyers lacking technical owners. Old and new evidence, alternative explanations and service limits are available for inspection.

Sources now support service_brief, sales_call, proposal, client_review and deal_outcome types, plus deal_id/segment metadata. Company proposals describe the offering; they are not customer testimony. Decisions are append-only events and remain separate from source evidence. Recorded outcomes are observations, not proof of causation.

Learning mode retrieves whole records by lexical relevance, pins company/decision-linked material, and exposes records omitted by its 14,000-character budget. It sends the selected evidence, latest decisions and previous recommendations to one configured review-model request without search tools. No model retraining, automatic ingestion, scheduled execution or CRM connector is implied. Keep public discovery off for this fictional example; its company has no real public website.

[Learning report](outputs/learning-report.html) · [Two-cycle execution](outputs/learning-demo.json) · [Learning verification](docs/LEARNING_VERIFICATION.md).

Optional paid demo execution: `.venv/bin/python -m scripts.run_learning_demo` makes two fresh model calls, creates a new fictional study and exports the scenario. Decision choices are scripted and labelled, not model-selected human approvals. Do not run concurrently with a UI investigation. Existing public research modes remain available.
