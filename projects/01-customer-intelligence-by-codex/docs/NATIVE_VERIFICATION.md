# Codex-native memory verification · 12 November 2026

## Implemented

One repo-local `customer-intelligence` Codex skill, project instructions, five per-company Markdown views and a Python standard-library helper. Sources, import attempts, finding cycles, human choices, outcomes and failures persist in a separate per-company SQLite database. No new application runtime dependency, separate model API call or server is required. The previous browser app is preserved.

COMPANY.md is editable approved context. MEMORY.md is a current summary with finding status, source references, last review date, questions and limitations. FINDINGS.md retains cycle history; DECISIONS.md and OUTCOMES.md retain events. The helper regenerates these four views from SQLite; hand edits to generated views are not durable. Originals and full text remain inspectable in evidence/. Completed cycles retain source IDs and frozen decision/outcome snapshots. `render` repairs views after interruption; multi-file rendering is not a single atomic transaction.

## Observed checks

- Full project suite: **35 tests passed** (27 existing + 8 native memory tests). Final targeted rerun after CRM version-handling changes: **8/8 passed**.
- Native checks cover reopen across cycles, old report preservation, source references and whitespace-only quote matching, company-only recommendation rejection, import and CLI failures, duplicate imports, changed/reopened CRM record versions, near-duplicate grouping without dropping changed meaning, stale evidence/context packets, decision supersession and foreign references, missing decision reassessments and budget omissions.
- Codex's bundled `quick_validate.py`: **Skill is valid!** PyYAML was installed only into `/tmp/customer-intelligence-skill-validation` to run that validator; it is not an application dependency.
- `python3 -m scripts.native_demo --company workspace/companies/northstar-demo` completed two authored replay cycles. All sources, founder choices and outcomes are synthetic. This script makes no model request.
- A **fresh third analysis was authored by Codex in this implementation chat**, after reading saved COMPANY.md, MEMORY.md and all 13 source records from a new evidence packet. It was saved through `tools/memory.py ... commit` as `r_ac00d90c5c63bf5a86fb`. This was current-session reasoning, not the scripted replay or a fresh-chat skill-discovery test. The new question concerned what to establish before considering ongoing maintenance. No new evidence was added; the report explicitly states this.
- The third cycle retained the simulated clarity decision, distinguished scope comprehension from operational support needs, preserved contradictory preferences, and proposed task/capacity discovery before a new support promise. It did not record a new founder choice or infer commercial uplift.
- All **39 displayed citation references** across the three native cycles resolve to their attributed originals. All **83 local Markdown links** in the exported example resolve. A private comparison against the configured API key found no key in **48 deliverable files**; no key value was printed. A temporary Git repository confirmed that `.env` and company workspaces are ignored while the skill and synthetic examples remain shareable. The actual portfolio repository was not initialized or published.

Inspect the exported [current memory](../outputs/native-example/MEMORY.md) and [fresh Codex report](../outputs/native-example/reports/r_ac00d90c5c63bf5a86fb.md). These public example files contain only the labelled synthetic demonstration. The working database and drafts remain in ignored workspace/.

## Reviewed sample

Hand-checked the third report against the original passages: A explicitly says clarity helped understanding while support remains needed; B's stage is stalled, not withdrawn; F rejects mandatory recurring support; the company brief says capacity/pricing remain unvalidated. The report preserves those distinctions and alternative budget/timing explanations. Source roles for proposals and service briefs are company, not customer.

Quote alignment does not establish interpretation correctness. The third analysis and skeptical review were performed by the same Codex agent. Tests establish the mechanics described above, not general reasoning quality or real founder benefit.

## Still unverified

Discovery fix, 13 November 2026: the user's screenshot showed “No commands” for `/customer` in the parent portfolio project. The skill existed only in the nested Project 1 folder. Added a relative symlink at the portfolio root `.agents/skills/customer-intelligence` to the original skill and explicit instructions to run helper commands inside Project 1. Verified the linked SKILL.md resolves. Native UI verification was unavailable because Computer Use prohibits controlling the Codex app. A restart/new chat is still required to confirm selector appearance; no claim of successful UI discovery is made.

- Automatic skill discovery/selection in a new Codex desktop chat. Open Project 1 as the working folder and invoke `$customer-intelligence`; restart if the new skill does not appear.
- Real CRM access, provider-specific field mapping, permission scope, pagination and incremental synchronization. No connector has been called for this native example. The import contract and skill procedure prepare for access; they are not a tested CRM integration.
- Real-company evidence, commercial outcomes, cross-company usefulness and comparison with a strong ordinary prompt using the same evidence.
- Scheduling, unattended execution, external writes, hosted runtime and multi-user operation. GitHub publication would distribute the repository; it would not start an agent service.

## Known limits

Whole-record lexical retrieval can miss relevant material. Evidence is bounded to 40,000 characters by default (configurable 1,000–120,000); omitted IDs are explicit. Prior findings and decision history add context outside this evidence-only budget. The helper supports at most 1,000 source versions per company, 100 records per import and 50,000 characters per record.

Duplicate normalization is case-insensitive with collapsed whitespace. Near-duplicates at similarity >=0.96 are flagged and grouped conservatively; this heuristic can overgroup unrelated evidence or miss paraphrases. Changed CRM record versions are retained, including a return to an earlier state. Identity comes from the supplied connector namespace and record ID, so adapter correctness matters. These IDs do not imply unique customers.

The helper can verify attribution and source roles, but cannot prove a recommendation is entailed, an opinion is factual, or a human actor actually made a decision. Those depend on the skill workflow and review. An accepted decision is not training data or proof that a recommendation worked. Sources, reports and SQLite are local and unencrypted; Codex model processing is hosted. Keep private workspace data out of Git and public research queries.
