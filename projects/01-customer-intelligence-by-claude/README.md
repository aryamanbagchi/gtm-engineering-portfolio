# Customer Intelligence — by Claude

**Give it a B2B company's website. It returns a one-page brief for that company's founder: what their buyers actually say, where the website says something different, what competitors' customers are unhappy about, and 2–3 tests worth running next week. Every claim is backed by a checked quote and a link to the original.**

Built by Aryaman Bagchi with Claude Code. A Codex-built version of the same idea lives next door in `../01-customer-intelligence-by-codex/`.

## Why a founder would care

Founders hear about their customers through a few loud sales calls and their own pitch. Hundreds of honest opinions sit in reviews, Reddit threads and competitor forums, and nobody has time to read them against the homepage. This agent does that reading, and it is built not to bluff:

- **Every quote is checked by code** against the saved original. A quote has to be at least 5 words and verbatim, and it can't drop a "not" (so "*not* worth it" can't become "worth it").
- **Strength is counted, not claimed.** The tool counts *independent* sources per finding: single signal, emerging (2), or repeated (3+). Sources that look promotional or coordinated are shown but not counted, and the brief warns when one post is carrying several findings.
- **A separate skeptic reviews every finding** in a fresh context and can keep, narrow or drop it. When it narrows a finding, the quotes that no longer fit must come out, so the count shrinks with the claim. Dropped findings are shown, not hidden.
- **A one-page cover for the founder.** `COVER.md` and the top of `brief.html` show the three best-supported findings, one test and the internal data that would settle them. The full brief is there when they want the detail.
- **It remembers.** Founder decisions are saved, and every later run must re-check each decision against new evidence.

## Run it

Open this folder in Claude Code, then:

```
/customer-intelligence https://company.com
/customer-intelligence https://company.com "Why do trials stall before the team invites colleagues?"
```

It works through these steps (about 10–20 minutes, mostly research):

1. Reads the company's homepage, pricing and product pages, and picks one audience and one founder question.
2. Three **researcher** subagents work in parallel: the company's own claims, its customers' voice, and its competitors' customers' voice.
3. `tools/ci.py` saves the evidence, removes duplicates, and builds an evidence packet that puts customer voice first.
4. The **analyst** subagent drafts findings and tests until the quality gate passes.
5. The **skeptic** subagent reviews each finding.
6. The tool saves the cycle and renders `workspace/<company>/brief.html` (a shareable page) and `BRIEF.md`.

Follow-ups, in plain English:
- *"We'll test the pricing message — owner Priya, review 15 Dec"* → records the decision.
- *"Here are 20 new reviews / our lost-deal notes, rerun"* → new cycle that re-checks old findings and decisions.

## What's inside

| Path | What it is |
|---|---|
| `.claude/skills/customer-intelligence/SKILL.md` | The workflow |
| `.claude/agents/` | `evidence-researcher`, `positioning-analyst`, `skeptic-reviewer` |
| `tools/ci.py` | Evidence ledger and quality gates. Standard-library Python, no API keys, no network calls |
| `tests/test_ci.py` | 24 tests: quote gate, negation trap, duplicate speed, customer-first packets, stale packets, decision memory |
| `examples/lemlist/MEMORY.md` | The memory file from one real run on lemlist (15 Nov 2026, public sources only): finding IDs, open questions and data requests. Project 3's demo reads it. Its links to `BRIEF.md` and `brief.html` point to files that aren't published |
| `workspace/<company>/` | Per-company memory: COMPANY.md, BRIEF.md, brief.html, MEMORY.md, DECISIONS.md, evidence/, reports/ (git-ignored) |

```
python3 -m unittest discover -s tests -v
```

## Better results with a scraping connection

Plain web fetching is often blocked by G2, Capterra and Reddit. The researchers read pages with **Firecrawl first**. If Firecrawl fails or doesn't support a page (Reddit, often), they fall back to **Apify** for that page, and then to plain WebFetch. Each source records which tool fetched it, and anything every tool failed on is listed in the brief's coverage notes. Connect either one in Claude Code with `claude mcp add`; the agent skips whichever isn't connected.

## Honest limits

- Public reviews skew toward very happy and very unhappy users. Strength means "independent sources in this collection", not "share of all customers".
- Quote checks prove a quote is real and in context; they don't prove the interpretation is right. The skeptic review helps but is still a model.
- Proposed tests are hypotheses. No conversion, revenue or retention effect is claimed.
- Internal data (CRM, call recordings, support tickets) would make the brief much sharper. The format supports it (`visibility: internal`, connector record IDs, versions), but no CRM connector is wired up yet.
