# Signal-to-Pipeline Desk (Project 2)

**Every week it answers one question for a founder: which companies are showing public signs they might buy our product right now, why, and what should we say?**

The output is one page, `DESK.md`, that a founder can forward to their head of sales:

> **This week: 2 accounts worth attention for lemlist** (run 2, 16 Nov)
> 69 companies found · 42 checked · 31 ranked · 2 worth attention · 23 not checked (budget)

Each account gets a score with its full breakdown, a verbatim quote from the company's own page that explains why this team matters, the freshest signal and its date, one talking angle taken from the target's Project 1 brief, and a link to the evidence. Accounts that were dropped are listed with a reason code. Accounts that were not checked because the budget ran out are counted, not hidden.

**Status (26 Nov 2026):** built through CP15, 3 live runs for lemlist, 8 human labels plus 4 "not sure" from one reviewer, rules v6 (two tiers). Nothing has been sent, published or written to a CRM. The latest run (20 Nov) found 102 companies, checked 59 and put 4 in "worth attention" and 11 in "worth a look" (`review/09-applied.md`). CP10–CP15 added the company line on the review card, "keep but" and custom target profiles; lemlist's scores did not change (all 3 runs re-checked). In this public copy every run company is replaced with a consistent fictional name.

## What it does, step by step

1. **Collect public signals** through Firecrawl: SDR/BDR job posts (`hiring_outbound`), sales-leader hires, posts naming sales tools, and seed/Series A funding. Every raw response is saved with its sha256 (run 1's rows were transcribed before `tools/fetch.py` existed).
2. **Gate the rows in code** (`tools/desk.py ingest`). Personal-data fields are refused. Domains are normalised. Job boards, press hosts and payroll/ATS vendor hosts are blocked. Job-title false positives such as radio "SDR" or retail roles are dropped with a reason code.
3. **Pre-rank by signal only, then scrape within budget.** Only the top N accounts get a page read. The rest are reported as "not checked (budget)" and carry over to next week.
4. **Extract evidence (model role 1).** A model reads each saved full page and returns verbatim quotes. The code gate checks every quote character by character against the saved page. A quote needs at least 5 words, passes a negation trap in EN/ES/FR/DE/PT, may not come from a "similar jobs" block, and supports only one rule.
5. **Score deterministically.** `score = fit (0–40) + signal (0–60)`, with Decimal ROUND_HALF_UP rounding to 0.1.
   - **Signal:** each signal is worth `weight × 0.5^(age ÷ half-life)` and 0 after its max age. SDR hiring is 30 points (30-day half-life). A sales-tool bonus adds 8 (full only when the company uses the tool, half when it's a candidate requirement, 0 when the list names Outreach/Salesloft). A sales-leader hire is 18, gated by fit. Funding is 12, as a bonus only.
   - **Fit:** points need a quote. B2B seller 10, outbound motion 10, size 8 or 5, multichannel 6, tooling 6, agency 4. A page stating more than 200 staff or Fortune-style customers costs 10 points. One stating 1,000+ staff is dropped as `too_large`.
6. **Skeptic (model role 2).** A fresh-context agent re-reads the top 15 and the 40–55 band against the saved pages. It returns keep, downgrade (×0.5) or drop, and its verdict is binding. A verdict carries forward while the same posting is read from the same page (same sha256).
7. **Angles.** Each ranked account gets one angle ID that already exists in the target's brief, or `no_angle`. Nothing new is invented.
8. **CRM diff, approval-gated.** Accounts above the 50 line are written to a hashed diff for a local SQLite CRM. These are kept out, and the diff lists why: unverified domains, domains with no code trail, and accounts labelled reject. `crm-apply` writes only with the matching hash.
9. **Quick review (human labels, about 2 minutes).** After the desk is rendered, Claude asks: "Quick review? About 2 minutes, up to 12 accounts. (yes / later / skip)". The run is already finished, so the question never holds it up.
   - **What gets queued:** every account above the line, the band up to 5 points below it, and any account the skeptic downgraded. Accounts above the line always get a slot; the rest are shown closest to the line first.
   - **The card** has 5 lines: score and rank; the hook quote; the tools named, with tier and strength; the signal, its age and the evidence link; and a **company line**: `Company: <what they sell> · Size: … · Stage: … · Domain: verified | unverified`.
     - **Where values come from:** the company's own pages (homepage, then about or careers page). Size can fall back to the job post (labelled "job post"), and size or stage to a company-data provider record (labelled "provider data": weaker evidence, used only where the company's own words say nothing).
     - **Quoting rule:** every value is a verbatim quote that passes the quote gate (provider values must match an exact line of the saved record), or `unknown`. Nothing is inferred.
     - **What they sell** must name the product or category, so a vague line shows `unknown`.
     - **Cost:** about 1 credit per page, at most 15 accounts per run; a provider record is about 9–11 credits and only paid when found. The reads are never a scoring input, and they also check guessed domains. Each saved page records Firecrawl's cache time next to the scrape time.
   - **Replies:** keep · keep but · reject too_large · reject weak_fit · reject no_outbound_motion · reject other · not sure · stop. "reject other" and "not sure" need a one-line note, and "not sure" is a skip, not a label.
   - **"keep but"** (and, for a custom profile, a "<reply> but" twin of every keep reply, e.g. "keep star but") is a keep with a doubt.
     - It asks for a one-line **concern** and records a keep label plus the concern note and a **concern theme**: one of the target's note themes (`quick_review.note_themes`, or lemlist's built-in themes), given with `--theme` or matched from the note, else `other`.
     - It is a keep everywhere: tiers, the CRM diff (a kept worth-a-look account goes in) and learning.
     - The concern is shown inline in DESK.md ("**kept, but** (reviewer, theme): “note”"), as an extra `Concern:` line on later review cards for the account, and by `desk.py brief-context --domain <d>`, which a brief reads so it can address the concern as an open question.
   - **What a label stores:** the reviewer's name (nothing else about them), plus the posting URL and the page sha256 it was given on. An account isn't asked again until its posting or page changes. A human label overrides a synthetic one for learning; the synthetic one stays in the history.
   - **"later"** writes `runs/<run>/REVIEW-QUEUE.md`, to finish any time with `desk.py review --run <run>`.
   - **At the end:** a 3-line summary, then `propose-rules` with each proposal's replay. Nothing is applied without approval.
   - DESK.md's method section says "Human review: n labels by <reviewer> on <date>" or "No human review yet".
10. **Learning loop.** Labels go to `propose-rules`, then to `apply-rule`. Every rule change is replayed on the latest run and shows which accounts flip. Rule files are append-only and hash-checked.
   - **Human labels outrank synthetic ones.** Each proposal says what it rests on ("based on n human / m synthetic labels"), and mostly-synthetic proposals are listed separately as `low_confidence`.
   - **Withheld before it's offered:** a proposal that would drop a labelled keep never reaches you. `apply-rule` refuses it too, as a second check.
   - **Offered with a warning:** a proposal that would lift a labelled reject over the attention line. `apply-rule` then needs `--override "<reason>"`.
   - **Learning from keeps:** 3 or more human keeps below the attention line produce a proposal to lower the line to just below them.
   - **Notes as hints:** repeated themes in "not sure" and reject notes are listed for a person to consider. They never become rules on their own.
   - **Learning from "keep but":** when 2 or more accounts a person kept share a concern theme that is tied to a penalty (`note_themes.<theme>.penalties`, or a penalty whose id or group is the theme name), and that penalty fired on at least one of them, `propose-rules` offers a `soften_penalty` proposal (the penalty halved), with its replay. Like every proposal, it is applied only with `apply-rule <id>`.
   - **Stale proposals** can be marked `supersede`d, and `apply-rule` refuses them.

## How the rules have changed so far (lemlist)

| Version | Change | Why | Effect on the latest run |
|---|---|---|---|
| v1 | ICP and scoring confirmed | Aryaman, CP1 | — |
| v2 | `size_large` −10 (stated >200 staff or Fortune/top-100 customers) | from synthetic `too_large` labels | two large companies fall below the line |
| v3 | Tool tiers: Outreach and Salesloft give 0 | reviewer | the first replay exposed a code bug; fixed, with a re-check |
| v4 | Tool-evidence strength; a list naming an enterprise suite gives no SMB bonus; Amplemarket added | reviewer (CP4) | two accounts fall below the line |
| v5 | ≥1,000 stated staff is excluded as `too_large` | reviewer (CP4) | a 2,300-staff company is dropped |
| v6 | Two tiers: worth attention ≥ 50, worth a look 45–50; human rejects in neither tier; "not sure" notes shown inline and kept out of the CRM | Aryaman's first human review (CP7–CP9) | scores unchanged; 4 worth attention and 11 worth a look on the 20 Nov run |

Refused or not applied:
- Raising the ranking threshold to 27 was refused because it would drop an account labelled keep.
- Cutting the hiring weight 30→7 was not applied. The rejects were about company size, and the counter now ignores size and fit rejects.

## Run it

```
python3 -m unittest discover -s tests -v          # 168 tests, standard library only (4 golden tests skip in the public copy)
python3 tests/fixture_demo.py                     # builds the fixture desk twice and checks the bytes match
```

A weekly run follows `.claude/skills/signal-desk/SKILL.md`. Every command is in `CLAUDE.md`. In short:

```
desk.py --target lemlist run-start --run <id> --date <UTC date>
ingest → prerank → evidence → score → skeptic → score → angles → crm-propose → render
```

Steps that need a person:
- **Paid runs:** a request to review, show or explain uses the latest run and spends nothing. A new run starts only after the user approves an estimate: `run-start --approved-credits N` (refused without it; the guard is the lower of N and 300).
- **CRM writes:** `crm-apply --approve <hash>` runs only after Aryaman has read that diff.
- **Labels:** quick review at the end of a run, or `desk.py review --run <run>` in a terminal. `label <domain> keep|reject --reason … --reviewer <name>` also works. Use `--synthetic` for anything role-played.
- **Rule changes:** `apply-rule` refuses to drop a labelled keep unless you pass `--override "<reason>"`.

## Cost per run (lemlist)

| | Firecrawl credits | Model tokens (agents) | Est. model cost |
|---|---|---|---|
| Run 1 (16 Nov) | 147 | not recorded | unknown |
| Run 2 (16 Nov UTC) | 141 | ≈ 943k (Opus 5.5) | ≈ $5.29 |
| Run 3 (20 Nov) | 141 | partly recorded: skeptic ≈ 112k; extraction ran in the main session and wasn't metered | not estimated |

- **About the estimate:** model cost uses list prices with a 90% input / 10% output blend and no cache discount. The orchestrating session's own tokens are not counted.
- **Guard:** 300 credits per run.
- **Cheaper extractor trial:** on 5 saved pages, Sonnet 5.5 passed the quote gate with identical scores. Haiku 5.5 also passed but scored one account 1.5 points lower. The default model is unchanged (see `review/05-final.md`).

## Running it for another target

A target's `rules/vN.json` decides what the desk looks for. There are two kinds of rules file.

- **Classic profile (lemlist):** no `signals.scored_types`.
  - The desk runs exactly the lemlist v6 logic. `tests/test_golden.py` checks this byte for byte against outputs recorded before the generalisation. Those recorded outputs hold real run data, so they aren't in this public copy and the 4 golden tests skip here.
  - In a classic file the keys `titles` and `classes`, and `stage_weight` on any signal type, are **refused** by `validate_rules` (at `init` and `apply-rule`). The code ignores them as well.
- **Custom profile:** set `signals.scored_types`. The target's own rules then define:

| Key | What it does |
|---|---|
| `signals.scored_types` | the signal types this target scores (they replace hiring_outbound / sales_leader_hiring / funding) |
| `signals.types.<t>` | `kind` (`primary` \| `leader` \| `funding`), `weight`, `half_life_days`, `max_age_days`, `type_cap`. Optional `stage_weight` (funding weight by stage). Optional `upgrade_to` + `upgrade_class`: an adjacent type counts as `upgrade_to` only when a quote-gated class from the **same posting** says so. |
| `titles` | `types` (one title regex per scored type), `false_positives` (`[code, regex]` pairs), `inbound_only_rule` |
| `classes` | `codes` (extra quote-gated classes) and `drop` (`code: reason`; a quoted class drops the account) |
| `fit.rules` | the target's own fit rules (`points` > 0), with optional `exclusive_with` (only the higher one counts) |
| `fit.penalties` | negative whole points, quote-backed; with the same `group`, only the larger penalty counts |
| `skeptic_reason_codes` | extra codes the skeptic may use |
| `score.tiers` | `look_threshold` for the worth-a-look tier (see v6) |
| `fit.thresholds` | `min_fit_to_rank`, `min_fit_for_funding_without_other_signal`, and `min_fit_for_leader_signal` (required when a type has kind `leader`; the classic name `min_fit_for_sales_leader_hiring` is also accepted) |
| `quick_review` | `replies` (reply → `[label, reason]`, or `null` for a skip; every keep reply also gets a "<reply> but" twin automatically), `label_reasons` (`keep`/`reject` lists), `card_lines` (up to 5 of `why`, `tools`, `signal`, `company`, `fit`; the header is always first, and a kept-with-concern account adds a `Concern:` line), `note_themes` (`theme: {pattern, hint, penalties?}`; `penalties` ties a concern theme to fit penalties for softening proposals; `other` is built in), optional `aliases` and `note_required`. Absent: the lemlist replies and reasons. |
| `collection_plan` | `steps` (each `id`, `tool`, `queries`, optional `params`, `signal_type`, and a required `max_credits`) and optional `posting_checks` (`tool`, `max_credits`). `desk.py collection-plan` prints it with `max_credits_total`; it fetches nothing. |

**Validation:** unknown keys, bad regexes, non-negative penalties, an `upgrade_to` that isn't a scored type, or an `upgrade_class` missing from `classes.codes` are all refused. Nothing is silently ignored.

Invented example (companies on reserved `.example` domains; not a real target):

```json
{
  "target": "acme-hiring",
  "signals": {
    "scored_types": ["role_match", "role_adjacent", "funding"],
    "types": {
      "role_match":    {"kind": "primary", "weight": 35, "half_life_days": 21, "max_age_days": 60, "type_cap": 40},
      "role_adjacent": {"kind": "primary", "weight": 12, "half_life_days": 21, "max_age_days": 60, "type_cap": 15,
                        "upgrade_to": "role_match", "upgrade_class": "gtm_engineering_work"},
      "funding":       {"kind": "funding", "weight": 10, "half_life_days": 90, "max_age_days": 365, "type_cap": 15,
                        "stage_weight": {"seed": 10, "series_a": 15}}
    }
  },
  "titles": {"types": {"role_match": "\\bgtm engineer\\b", "role_adjacent": "\\brevops\\b"},
             "false_positives": [["global_trade_management", "global trade management"]]},
  "classes": {"codes": ["gtm_engineering_work"], "drop": {"visa_blocked": "needs local work authorisation"}},
  "fit": {"rules": [{"id": "b2b_seller", "points": 6}],
          "penalties": [{"id": "seniority_senior", "points": -12, "group": "seniority"}]}
}
```

(A full file also needs the usual `fit.max_points`/`thresholds`, `score`, `angles`, `exclusions_before_scoring`, `domains` and `run_limits`; `tests/test_generalise.py` holds a complete synthetic one.)

**Custom profiles, what is covered (CP1c):**
- The quick-review card, replies, label reasons and note themes come from the target's `quick_review`.
- Collection comes from the target's `collection_plan` (`desk.py collection-plan`), not from the lemlist table in SKILL.md.
- `tests/test_custom_e2e.py` runs one synthetic custom target end to end: ingest, prerank, evidence, score, skeptic packet and skeptic, angles, render with tiers, company-plan/snapshot, crm-propose (proposal only) and the review queue.
- Still lemlist-only: the `mentions_lemlist` class checks for "lemlist" (a custom target doesn't use it).

## Honest limits

- **Labels are thin:** 8 human labels from one reviewer. The v2 rule change rests on synthetic (role-played) labels. The loop mechanics are tested; whether the rules match lemlist's own judgement is not.
- **Signals are not intent.** A job post suggests a team might buy outbound tooling; it predicts nothing. There is no reply-rate, pipeline or accuracy figure because none exists yet.
- **Coverage** is what public job boards and one funding feed show, within a 30-page budget. Most accounts' size is unknown because job posts rarely state it.
- **Domains** from aggregator rows are often guesses. They are flagged, capped and kept out of the CRM until a page links them. Three guesses were wrong and have been corrected from the employer's own job-page header.
- **Provenance:** pages are `agent_saved` (fetched through the Firecrawl connector and saved by an agent), because no `FIRECRAWL_API_KEY` is available here. A reviewer re-scraped five pages and found them word-for-word identical. The REST path is written but untested live.
- Weights, half-lives and thresholds are judgement calls, not calibrated on outcomes.

## Layout

```
tools/desk.py            gate, scorer, memory, learning loop, renderer (standard-library Python)
tools/fetch.py           raw responses saved by code; full-page snapshots cleaned by code (rules clean-v3)
tools/crm.py             CRM adapter: LocalCRM only (HubSpot disabled in v1)
tools/compare_extraction.py   cheaper-model extractor check against the gate and stored evidence
tools/model_prices.json  list prices used for the cost estimate (source and date inside)
tests/                   168 tests; fixtures are anonymised versions of real public rows (see below)
workspace/<target>/      rules/vN.json, ledger, evidence/, runs/<run>/DESK.md (git-ignored)
review/                  checkpoint notes CP0–CP15 and the reviewer's feedback (run companies anonymised; CP13's review is summarised)
```

`workspace/` holds real company-level data and is git-ignored. For the public repo, `tests/fixtures/` and `review/` were anonymised with one fixed map: every company from the runs has a consistent fictional name and a `.example` domain (the fixtures' page wording is paraphrased too), while the structure, dates, scores and counts are unchanged. lemlist, its competitors and the tool vendors keep their real names.
