# File formats for tools/ci.py

## Sources: `work/sources-<lane>.json` (a JSON list)

```json
[
  {
    "title": "G2 review — 'Great CRM, painful data import' (mid-market, 2026-08)",
    "text": "Full verbatim text of the review/post/page section. Never paraphrase here.",
    "url": "https://original-page-url",
    "role": "customer",
    "source_type": "review",
    "about": "target",
    "published_at": "2026-08",
    "provenance": "Fetched via WebFetch on 2026-11-15; review body only, reviewer name removed",
    "synthetic": false,
    "group": "g2-review-12345",
    "segment": "Mid-market (51-1000 emp.)",
    "author_label": "Sales ops manager, software, 51-200",
    "flags": []
  }
]
```

- `role`:
  - `customer`, `prospect`, `ex_customer`: about the target;
  - `competitor_customer`: about a competitor;
  - `company`: the target's own pages;
  - `competitor`: a competitor's own pages;
  - `third_party`: journalists, analysts or consultants.
- `source_type`: review, forum, social, community, video_comment, interview, sales_call, support_ticket, crm_note, survey, article, homepage, pricing_page, product_page, docs, company_post, case_study, job_post. Company-written types must use role company or competitor.
- `about`: `target`, or `competitor:<slug>` (e.g. `competitor:pipedrive`).
- `group`: everything from one person or one thread shares a group. A Reddit thread where three people agree is one group per distinct commenter if they're clearly different people. Use the thread ID plus the commenter label. Use one group for a single account posted on several sites.
- `published_at`: YYYY, YYYY-MM or YYYY-MM-DD. Use null if unknown; never guess.
- Public sources need `url`. Leave out personal names; use `author_label` for role, industry and company size when the source shows them.
- `flags` (optional): `possibly_promotional` (shown, not counted toward strength), `partner_or_vendor`, `reconstructed_text`.
- Internal records add `"visibility": "internal"`, plus `connector` and `external_id` (and optionally `deal_id` / `account_id`).

## Draft: `work/draft.json`

```json
{
  "packet_id": "p_...",
  "headline": "One or two sentences a founder would act on.",
  "audience": "The segment analysed",
  "execution": "Claude Code: positioning-analyst draft + skeptic-reviewer subagent, YYYY-MM-DD",
  "evidence_cutoff": {"date": "2026-10", "reason": "October 2026 product release (optional)"},
  "findings": [
    {
      "id": "data-import-pain",
      "type": "message_gap",
      "title": "Buyers expect a 10-minute setup; reviewers report days of data cleanup",
      "customers_say": "Plain-language summary of what the quotes show.",
      "company_says": "What the website promises (required for message_gap).",
      "why_it_matters": "The business consequence: lost trials, longer sales cycles, churn risk, a wedge against a competitor.",
      "evidence": [{"source_id": "s_...", "quote": "exact words, at least 5"}],
      "company_evidence": [{"source_id": "s_...", "quote": "exact words from the company page"}],
      "counterevidence": [{"source_id": "s_...", "quote": "exact words that cut the other way"}],
      "test": {
        "hypothesis": "If we X, then Y, because customers say Z",
        "change": "The concrete change: new headline, onboarding email, pricing FAQ, sales talk track",
        "audience": "Who sees it",
        "measure": "What to observe (e.g. trial-to-activation, demo-request rate, reply rate)",
        "review_after": "e.g. 3 weeks or 400 visitors per variant",
        "stop_if": "What result would kill the idea"
      },
      "review": {"verdict": "keep", "note": "...", "reviewer": "skeptic-reviewer", "not_supporting": [], "suspect_sources": []}
    }
  ],
  "retired": [{"id": "old-finding-id", "reason": "Why it no longer applies"}],
  "reassessments": [{"decision_id": "d_...", "verdict": "retain", "reason": "...", "evidence": [{"source_id": "s_...", "quote": "..."}]}],
  "open_questions": ["Ideas the evidence can't support yet"],
  "data_that_would_sharpen": ["e.g. Last 90 days of lost-deal reasons from the CRM, tagged by segment"],
  "limitations": ["e.g. Public reviews skew toward very happy and very unhappy users"]
}
```

`type` is one of:
- `message_gap`: the site says X, buyers care about or experience Y;
- `objection`: what stops or slows purchase;
- `desired_outcome`: the job buyers hire the product for, in their words;
- `switching_trigger`: why people leave a tool or adopt one;
- `competitor_weakness`: needs competitor_customer quotes;
- `customer_language`: phrases worth using in copy;
- `risk`: something that could hurt retention or reputation.

Gate rules enforced by the tool:
- quotes are at least 5 words and verbatim;
- no dropped "not / never / no";
- `evidence` must be customer voice;
- `company_evidence` must be company or competitor pages;
- at most 7 findings; the brief orders them by countable support (3+, 2, 1 groups), keeping the draft's order within each level, and the first 3 form the one-page cover (COVER.md);
- strength is computed by the tool from independent groups in `evidence` only (1 = single signal, 2 = emerging, 3+ = repeated); groups whose only cited sources are flagged `possibly_promotional` or listed in any review's `suspect_sources` are shown but not counted;
- sources a review lists in `not_supporting` must be removed from that finding's `evidence`;
- a finding with no countable support can't be saved;
- `warnings` flag findings resting on one source, one source supporting most findings, and evidence that mostly predates `evidence_cutoff`;
- a `review` is required before `commit`.

## Review: `work/review.json`

```json
{"reviews": [{"finding_id": "data-import-pain", "verdict": "narrow", "note": "Two of three quotes are about CSV import only; narrow from 'setup' to 'data import'.", "reviewer": "skeptic-reviewer", "not_supporting": ["s_..."], "suspect_sources": []}]}
```

## Decision

```json
{"run_id": "r_...", "finding_id": "data-import-pain", "status": "accepted", "actor": "Name of the person who decided", "owner": "Who will run it", "reason": "Their stated reason", "review_date": "2026-12-15", "synthetic": false, "previous_id": null}
```

`status` is accepted, rejected or postponed. To change a decision, set `previous_id` to the current decision's ID.

## Outcome

Import the observation (e.g. "Test results note" as a `crm_note` or `survey` source) first, then:

```json
{"decision_id": "d_...", "observation": "What happened", "caveat": "Other explanations; this is not proof of cause", "evidence": [{"source_id": "s_...", "quote": "..."}]}
```
