---
name: customer-intelligence
description: Research a B2B company's customers and competitors' customers, find where its messaging misses what buyers say, and produce a quote-verified founder brief with tests to run. Also records founder decisions and re-checks them when new evidence arrives. Use when the user gives a company website or asks to run, update or follow up on a customer-intelligence brief.
argument-hint: <company website or slug> [business question]
---

# Customer intelligence cycle

Input: `$ARGUMENTS`, a company website (or an existing workspace slug), optionally followed by a business question.

Your job is to give the founder of that company something they would forward to their team: what their buyers actually say, where the website says something different, what competitors' customers are unhappy about, and 2–3 tests worth running. Read `CLAUDE.md` first. All saving goes through `python3 tools/ci.py`, run from the project root.

Create a task list for the phases below and tick items off as you go.

## Phase 0 — Set up or resume

1. Derive a slug from the domain (`acme.com` → `acme`). If `workspace/<slug>/` exists, run `status`, then read COMPANY.md, MEMORY.md and DECISIONS.md. This is a follow-up cycle (see "Follow-up cycles" below).
2. Otherwise run `init --name "<Company>" --url <url>`.

## Phase 1 — Understand the company (you, not a subagent)

Fetch the homepage, the pricing page and 1–2 main product or solution pages. In COMPANY.md, fill in:
- what they sell and to whom, in two sentences;
- their top 3–5 claims, in their own words;
- 2–3 real competitors (from their comparison pages, "alternatives" listings or review-site categories);
- **one** audience segment to focus on (e.g. "sales teams of 5–50 at B2B SaaS companies");
- **one** founder question.

If the user gave no question, use: *"Where does our messaging miss what [segment] buyers actually care about, and what should we test first?"* Tell the user the segment and question you chose in one line, then carry on. Don't wait unless they asked to approve the framing.

## Phase 2 — Research (three evidence-researcher subagents, in parallel)

Launch three `evidence-researcher` subagents in one message. Give each one the slug, company name and URL, the segment, the question, the competitor list, its lane, and its output file:

| Lane | Goal | Output file |
|---|---|---|
| `company` | Verbatim text from the target's homepage, pricing and key product pages, plus competitors' homepage headlines | `workspace/<slug>/work/sources-company.json` |
| `customers` | 25–40 pieces of the target's customer voice: reviews (G2, Capterra, TrustRadius, app marketplaces), Reddit, Hacker News, communities, YouTube comments, public interviews. Both praise and complaints. Prefer the last 18 months and the chosen segment. | `workspace/<slug>/work/sources-customers.json` |
| `competitors` | 15–25 pieces of competitors' customer voice, focused on complaints, switching reasons and unmet needs | `workspace/<slug>/work/sources-competitors.json` |

Check each researcher's note: if G2, Capterra, TrustRadius or Trustpilot failed without an Apify attempt, send that researcher back for that site before going on. When they return, run `add` on each file. Read the `rejected` list, fix those records (usually a missing URL or a wrong role), and re-add them. Then run `status`. **Quality bar before analysis:** at least 15 independent customer-voice groups, from at least 2 platforms. If you're below that, send one more targeted research round. If it's still thin, carry on but say so plainly in the limitations and the headline.

## Phase 3 — Evidence packet

```
python3 tools/ci.py --company <slug> packet --question "<question>"
```

The packet gives customer voice priority, includes excerpts of long company pages, and lists what was omitted.

## Phase 4 — Draft (positioning-analyst subagent)

Launch `positioning-analyst` with the packet path, the COMPANY.md path, and the output path `workspace/<slug>/work/draft.json`. The analyst runs `check` itself and fixes problems until it passes. If it can't make a claim pass, the claim goes to open_questions.

## Phase 5 — Skeptic review (skeptic-reviewer subagent, fresh context)

Launch `skeptic-reviewer` with only the packet path, the draft path and the output path `workspace/<slug>/work/review.json`. Do not pass it your own reasoning. When it returns:
- copy each `review` object (including `not_supporting` and `suspect_sources`) into the matching finding in draft.json;
- for `narrow` verdicts, rewrite the finding's wording as the note says (don't add claims), and move every `not_supporting` source out of `evidence` (into `counterevidence` if it cuts the other way). Then run `check` again: the strength numbers will drop to what really supports each claim, and `warnings` will flag any finding left on one source or one source carrying most of the brief. Fix the wording to match, or move a finding with no countable support to open_questions;
- `drop` verdicts stay in the draft; the tool moves them to the "dropped" appendix automatically.

## Phase 6 — Save

```
python3 tools/ci.py --company <slug> commit workspace/<slug>/work/draft.json
```

If the packet is stale (new sources were added after it was made), create a fresh packet, ask the analyst to update the draft against it, and review again.

## Phase 7 — Report to the user

Copy the headline and finding titles **word for word** from the `commit` output (or BRIEF.md). Don't rephrase them: your rewording can bring back claims the skeptic removed. Keep it short:
- the headline, and the top 3 findings in one line each, with their strength;
- the strongest counterpoint;
- the internal data that would sharpen the brief (this is the natural opening for a conversation with the founder);
- any `warnings` from the commit output, in plain words;
- the paths to `workspace/<slug>/COVER.md` (one page, for a first message to the founder), `brief.html` (the shareable page) and BRIEF.md;
- research coverage: sources by platform, what was blocked or failed, and which tools were used.

## Follow-up cycles

- **The user states a decision** ("we'll test the pricing message, owner Sam, review 1 Dec"): write a decision JSON in the format in `references/formats.md` and run `decide`. Ask only for missing required fields. Role-played choices get `"synthetic": true`.
- **New evidence or outcomes:** add sources (outcomes need their observation imported as a source first), then run a full Phase 3–6 cycle. The tool forces every earlier finding to be carried forward or retired, and every active decision to be re-assessed with quoted evidence. In your report, lead with what changed since last time.

## Formats

Exact JSON formats for sources, drafts, reviews, decisions and outcomes are in `references/formats.md`.
