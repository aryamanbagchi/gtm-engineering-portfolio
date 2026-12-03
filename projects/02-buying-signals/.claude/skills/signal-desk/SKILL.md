---
name: signal-desk
description: Run the weekly Signal-to-Pipeline Desk for a target company (first: lemlist): collect public buying signals, gate them through tools/desk.py, run the fresh-context skeptic, match angles from the target's Project 1 brief, render DESK.md and propose (never apply) a CRM diff. Use when asked to run, rerun or continue the signal desk.
argument-hint: <target slug> [run date]
---

# Weekly signal desk

## Before anything: what was asked? (CP10 fix 3)
- **Review, show, explain or label** ("do the quick review", "show me this week's desk", "why is X ranked") → use the **latest existing run** (`status`) and **spend nothing**. Go straight to step 4b or to that run's `DESK.md`. Do not start a run, collect or scrape.
- **A new run** only when the user asks for one ("run the desk", "this week's run"). Even then, first state the estimate (last run: ~140–145 credits; guard 300) and **wait for a yes**. Pass the number they approved: `run-start ... --approved-credits <N>`. `run-start` refuses without it, and the credit guard becomes the lower of N and 300.
- **Anything paid inside an existing run** (e.g. a company-snapshot backfill) is the same: state the credits, wait for a yes.

Read `CLAUDE.md` first. Everything is stored through `python3 tools/desk.py --target <slug> ...`. Create a task list for the steps below.

## Which target, which profile?
- **lemlist (classic profile, no `signals.scored_types`):** follow this skill as written. Sections 1 and 2 (the SDR/BDR/Head of Sales/Fireround collection table, and classes such as `mentions_lemlist`) are lemlist's.
- **Any other target with `signals.scored_types` (custom profile):** collection, classes and labels come from **that target's rules and its own collection plan**. The lemlist collection table in section 1 and the class list in section 2 **apply to lemlist only**; don't use them for a custom target.
  - Signal types come from `signals.scored_types`, and titles from `titles`.
  - Classes come from `classes.codes`/`classes.drop`, fit from `fit.rules`/`fit.penalties`, and skeptic codes from `skeptic_reason_codes`.
  - Store company-level data only. A leadership change is a role plus a date plus a company-level quote, never a person.
- **Custom profile, collection:** don't use the section 1 table. Run `collection-plan` first: it prints the target's `collection_plan` (each step's tool, queries, params and `max_credits`, plus posting checks) and `max_credits_total` against the credit guard. It fetches nothing. Show that total when asking for approval, then run the steps **in the listed order**, never above a step's `max_credits`, logging `cost` after every call as in step 0. Save raw responses only (`fetch.py register`), build rows with `fetch.py rows`, and use each step's `signal_type` for its rows. Stop at the credit guard as usual.
- **Custom profile, quick review:** the card lines, replies, label reasons and note themes come from the target's `quick_review`. In step 4b show `card_text` as is and offer the `replies` string from `review --queue` (not the lemlist replies); ask for a note on the replies named in `note_line`.

## 0. Start
- `status`, then `run-start --run <YYYY-MM-DD> --date <YYYY-MM-DD> --approved-credits <N>` (the **UTC** date; `date -u`; N = what the user approved). Rules come from `workspace/<slug>/rules/` (latest version).
- After **every** collection call: `cost --run <run> --step "<what>" --credits <n> --calls <k> [--model-calls m]`. For every agent you launch, also log its reported tokens: `--tokens <n> --model claude-opus-5-5` (or the model it ran on). Exit code 3 / "stopped at credit guard" means stop collecting and go to step 3.

## 1. Collect search rows (Firecrawl first, Apify fallback, WebFetch last)
This table is **lemlist's**. A custom profile collects from its own plan (`collection-plan`, see "Which target, which profile?").

| Signal | Call | Notes |
|---|---|---|
| `hiring_outbound` | `jobs_search` for SDR / BDR / Business Development Representative, `posted_within_days` 14, 2–3 regions, `max_credits` ≤ 60 each | dates from the job record only |
| `tool_named` | `firecrawl_search` on job-board domains for posts naming Apollo/Instantly/Smartlead/Outreach/La Growth Machine/HeyReach, past month | search rows are undated |
| `sales_leader_hiring` | `jobs_search` "Head of Sales" / "VP Sales", 14 days | gated by fit at scoring |
| `funding` | Fireround `companies/search`, seed/Series A, `since` 30d, **one page of 50, last** | bonus only; cut first if tight |

Write rows to `workspace/<slug>/runs/<run>/candidates.json` (`{"rows": [...]}`): only the fields `desk.py` accepts, **no person names or contact details**, `domain_source` honest (`board`, `provider`, `company_page`, `inferred_slug`, `search`). Run `ingest`; read the `dropped` list.

## 2. Pre-rank, then scrape within budget
`prerank` lists the accounts to scrape (top N by signal-only score). Scrape each listed URL (1 credit). Save the **complete** page markdown (including the header: logo/wordmark link and "Back to … Job Listings" line, which verify the employer's domain) and turn it into the full-page snapshot with `tools/fetch.py clean` (code removes forms, sidebars, contact lines and team sections; the gate and skeptic read only these snapshots). Save raw search responses with `fetch.py register` and build rows with `fetch.py rows`. Excerpts are display-only.

Then you (the extractor) write `extraction.json`: per account, `fit` quotes per rule, `classes` (`staffing_on_behalf`, `competitor_or_adjacent_vendor`, `probable_existing_customer`, `mentions_lemlist`), `signals` (quote + tools + tools_quote) and one `hook` (5–12 verbatim words saying why this team). Quotes must be verbatim from the snapshot, ≥ 5 words. A quote supports one fit rule (except outbound_motion + multichannel_need). Run `evidence`; fix problems by fixing the extraction, never by weakening the gate. Count each account as one model extraction in `cost`.

## 3. Score and skeptic
`score` (it lists `skeptic_missing`; verdicts from earlier runs carry forward while the same posting is read from the same page), then `skeptic-packet`, then launch the `signal-skeptic` subagent with **only** the packet path and output path `runs/<run>/skeptic.json`. Run `skeptic --run <run> runs/<run>/skeptic.json`, then `score` again (verdicts are binding). If new accounts now need review, repeat once.

## 4. Angles, CRM, render
Write `angles.json`: one angle ID per ranked account from `rules.angles.allowed_ids` or `no_angle`, with a one-line conditional reason tied to its signal. No new claims. `angles`, then `crm-propose` (above-line accounts only; unverified domains and reject-labelled accounts are listed as excluded), then `render`. **Do not run `crm-apply`.** Aryaman approves each diff by hash.

## 4a. Company snapshot (before the quick review; ~1 credit per account, at most 15)
1. `company-plan --run <run>` lists who to read and why: the review queue, plus every worth-attention or worth-a-look account with an unverified domain. It skips accounts read in the last 90 days and gives `estimated_credits`.
2. For each target, scrape the company's homepage, 1 credit, and log it with `cost` (use Sonnet agents for reading and extraction, and log their model and tokens: `--model claude-sonnet-5-5 --tokens N`).
3. Save each page with `fetch.py clean --page company_home --name <domain>-home.md --cached-at <metadata.cachedAt>`.
   - **Save the complete response, exactly as returned. Do no trimming by hand**, not even logo walls, form fields or long repeats. `fetch.py clean` does all cleanup by code:
     - company pages skip the job-page form cut (clean-v4);
     - logo walls (4+ link/image-only lines) and hidden form-field names (utm_*, hs_*) are dropped (clean-v5);
     - contact lines (emails, phone numbers) are always removed.
   - **Lines naming individuals** (testimonial sign-offs, team members): put each name in a redact file, one per line, and pass `--redact-file <file>`. Code removes those lines and records only the names' sha256. Never edit the page text yourself.
   - Copy the response with a tool, never by retyping it.
4. Write `company.json`, one entry per saved page.
   - `sells`: a **verbatim quote of 5+ words** that names the product or category, plus `names` (2–8 words of the quote that name it). If no line names it, leave `sells` out.
   - `size`: a quote, plus `headcount_min`.
   - `stage`: a quote, plus one of pre_seed, seed, series_a, series_b, series_c, series_d_plus, public, bootstrapped.
   - Leave out anything the page doesn't state; it shows as `unknown`. **Never infer or fill from memory.** A stage counts only if the page, or a saved funding page (give its `snapshot`), states it.
   - For a page that can't be read: `{"domain", "url", "result": "unreadable"}`.
   - Second pass, only with approved credits: `company-plan --run <run> --about` lists accounts whose size or stage is still unknown, with about/careers links from their saved homepage (or a `/about` guess). Read them as `<domain>-about.md` / `-careers.md`.
   - Last resort, only with approved credits: a provider record (`people_company_enrich`, companies only, firmographics, no contact fields, `max_credits` set). Save the raw JSON with `fetch.py provider-page --run <run> --file raw.json --domain <d> --provider <name> --fetched-at <ISO>`. Then give `{"domain", "snapshot": "evidence/<d>-provider.md", "size": {"line": "<exact line>", "headcount_min": N}, "stage": {"line": "...", "stage": "..."}}`. These values fill only fields the company's own words leave unknown, and the card labels them "provider data". Size rule (code): if every headcount line on the record agrees (the exact figure is inside the range), the card shows the exact one; if not, it shows all of them as "(provider data, conflicting)" with no headcount_min.
5. Run `company-snapshot --run <run> company.json`. The quote gate checks every value.
   - A homepage on the account's own guessed domain that names the company **verifies** the domain.
   - Anything reported back as `still_unverified`: find the real site, save its homepage the same way, then run `verify-domain --domain <guess> --snapshot evidence/<real>-home.md --correct-to <real>`.
6. The snapshot is display and evidence only. Scoring never reads it.

## 4b. Quick review (after render; never blocks the run)
Ask exactly: **"Quick review? About 2 minutes, up to 12 accounts. (yes / later / skip)"**
- **skip:** carry on to the report.
- **later:** `review --run <run> --write` writes `runs/<run>/REVIEW-QUEUE.md`. Tell them it can be done any time with `desk.py review --run <run>` or by asking you.
- **yes:**
  1. Ask once for the reviewer's name (a short name only; nothing else is stored).
  2. Run `review --run <run> --queue`. Note the time as the session start.
  3. Show **one card at a time**, exactly its `card_text` (5 lines; 6 when the account was kept earlier with a concern), followed by: keep · keep but · reject too_large · reject weak_fit · reject no_outbound_motion · reject other · not sure · stop (lemlist). For a custom profile, offer the `replies` string from the queue output instead. Use tappable choices if available.
  4. For "reject other" or "not sure", ask for a one-line note. For **"keep but"** (or any "<keep reply> but", e.g. "keep star but"), ask for the one-line **concern**, then offer the concern themes (the target's note themes + `other`) with the one matched from the note pre-selected. It records a keep; never treat it as a reject or a skip.
  5. Record each answer straight away: `review-answer --run <run> --domain <d> --reply "<reply>" [--note "..."] [--theme <theme>] --reviewer "<name>"` (`--theme` only with a "but" reply). Never add `--synthetic` here, and never answer on the reviewer's behalf.
  6. On "stop" or the end of the queue: `review-summary --run <run> --reviewer "<name>" --since <session start>`. Show the 3 summary lines. Then show each proposal with its `labels_basis` (human vs synthetic), its replay flips and any `warnings`. List `low_confidence` proposals separately, report `withheld` ones as "not offered: would drop a keep", and show `hints_from_notes` as ideas for the reviewer, not rules. A `soften_penalty` proposal comes from shared "keep but" concerns: show its theme, the penalty (from → to), the kept accounts and its replay.
  7. **Apply nothing** unless the reviewer explicitly approves a named proposal (`apply-rule <id>`).
  8. Re-run `render`, so the method section shows the human review.

## 4c. Briefs for kept accounts
Before writing a brief (P1) about an account, run `brief-context --domain <d>`. If `concern` is set, the brief must address it as an open question (the reviewer's doubt, not a fact).

## 5. Report
Lead with DESK.md's headline and the ranked table as written. Then: counts raw → deduped → evaluated → ranked; agencies among ranked; `not_evaluated_budget`; every skeptic drop with its reason; credits used vs. the guard; and the CRM diff hash (proposed, not applied).
