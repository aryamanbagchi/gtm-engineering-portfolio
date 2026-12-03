# CP2: core tools and tests on labelled fixtures

**Date:** 16 Nov 2026 · **Status:** waiting for review · **No live collection run.** No CRM writes outside test databases, no HubSpot calls.

## What was built

| File | What it is |
|---|---|
| `tools/desk.py` | The gate, scorer, memory and renderer: standard-library Python, no network, no model calls. Commands: `init`, `run-start`, `cost`, `ingest`, `prerank`, `evidence`, `score`, `skeptic`, `angles`, `render`, `crm-propose`, `crm-apply`, `label`, `propose-rules`, `apply-rule`, `status`. |
| `tools/crm.py` | CRM adapter. `LocalCRM` (SQLite table mirroring HubSpot's companies object; only `name` + `signal_desk_*` properties). `HubSpotCRM` refuses to construct (v1 decision). Hashed diffs; idempotent apply with drift check. |
| `tests/test_desk.py` | 33 tests. |
| `tests/fixture_build.py`, `tests/fixture_demo.py` | Build the fixture run through the same CLI path a live run uses. The demo builds it twice and checks the bytes match. |
| `tests/fixtures/` | **Labelled fixtures:** 18 real candidate rows from `_feasibility/` (each row names its source file), 4 real page excerpts, a hand-written extraction, skeptic verdicts and angles (all marked as fixtures), and the real credits spent fetching them. |
| `CLAUDE.md` | Hard rules and the weekly command flow. |
| `workspace/lemlist/ICP.json` → `rules/v1.json` | The confirmed ICP with the CP1 must-fixes, recorded through `desk.py init` (git-ignored). |
| `review/02-fixture-DESK.md` | The rendered fixture desk (copy of `workspace/_fixture_demo/a/lemlist/runs/fixture-2026-11-16/DESK.md`). |

Size: ~2,200 lines in total across desk.py, crm.py and the tests.

**Not built yet (CP3):** `.claude/skills/signal-desk/SKILL.md`, `.claude/agents/signal-skeptic.md`, and the live collection steps. `BRIEF.md`'s status line was updated at this checkpoint, as the CP0 review asked.

## CP1 review points applied

| Item | Where | Test |
|---|---|---|
| **Must-fix 1: one line counts once.** `uses_outbound_tooling` is not counted when its evidence is from a post that already earns `tool_named`. Fit rules can't share a quote except `outbound_motion` + `multichannel_need` (stated in the rule text). | `fit_score()`, `cmd_evidence()` | `test_kuvio_double_count_fixed_and_clearledger_borderline`: **Kuvio fit 26, signal 36.2, total 62.2**; `test_one_quote_supports_one_fit_rule_except_the_stated_pair` |
| **Must-fix 2: pre-rank + `not_evaluated_budget`.** Signal-only score from search rows, scrape the top N, the rest shown as a count, never as dropped. Funding-only candidates go straight to Watch without a scrape. | `cmd_prerank()`, `score_account()` step 5 | `test_not_evaluated_budget_and_costs_are_visible`: "2 candidates not evaluated this run: budget" |
| **Must-fix 3: deterministic rounding.** `Decimal` + `ROUND_HALF_UP` per contribution, then summed. | `r1()`, `contribution()` | `test_rounding_is_half_up_not_bankers`: 2.25 → 2.3 (Python's `round` gives 2.2), incl. a scoring case landing exactly on .x5 |
| **Must-fix 4: blocked hosts extended**, matched on the registrable domain (`jobs.ashbyhq.com` → `ashbyhq.com`). 38 hosts. | `registrable()`, `blocked_hosts()` | `test_blocked_hosts_match_registrable_domain` |
| `mentions_lemlist` neutral flag; lemlist removed from `tool_named` tools | `CLASS_CODES`, rules v1 | Kuvio row shows "mentions lemlist"; `test_lemlist_in_an_or_similar_list_is_not_an_existing_customer` |
| Leader-only accounts stay ranked | `score_account()` | ClearLedger ranked #2 at 35.0, below the 50 line |
| Negators ES/FR/DE/PT (copied gate, change noted in the code) | `NEGATORS`, `words()` now Unicode | `test_quote_gate_and_negation_trap_per_language`: one case per language, plus a real Kuvio line |
| Sidebar attribution | `quotable()` + `SIDEBAR_RE` | `test_sidebar_quote_is_never_attributed_to_the_page_owner`: Referral Co (ClearLedger page) and BrightArc (Hustlr page) are refused |
| Known-customer domains marked `inferred` | rules v1 | `test_self_competitor_and_known_customer_exclusions`; DESK.md limits line |
| Title false-positive list tested on real titles; Citadel ×4 merge; relative dates anchored | `TITLE_FALSE_POSITIVES`, dedupe, `parse_posted()` | three tests |
| Evergreen reposts from run memory | `signal_rows()` (`first_fetch`) | `test_repost_seen_longer_than_max_age_is_evergreen` |
| Credit guard, per-step credits in DESK.md | `cmd_cost()`, render | `test_credit_guard_stops_collection` (exit code 3, later cost refused) |

## Fixture run (real rows, `review/02-fixture-DESK.md`)

**Headline:** "This week: 1 account worth attention for lemlist (15 found, 10 dropped)".

| Account | Result | Why |
|---|---|---|
| Kuvio | **#1, 62.2** = fit 26 + signal 36.2 | SDR post 2 d old naming Apollo and Instantly; tooling fit not double-counted; flag "mentions lemlist" |
| ClearLedger | **#2, 35.0** = fit 20 + signal 15.0 | Head of Sales 12 d old; below the 50 line; `no_angle` |
| Citadel | dropped `below_fit_threshold` | fit 10 < 15 (B2B, but no outbound motion on the page); leader signal gated; 4 city postings merged into 1 |
| Hustlr | dropped `staffing_on_behalf` | quote: "Unlike traditional outsourcing, you'll be placed directly with a client…" |
| InnerScale | dropped `stale_or_evergreen` | posted 2022-06-24, still open. Not dropped for being an agency. |
| ShadeRack, Pavilo | dropped `signal_expired` | 137 d and 183 d > 90 |
| Mosaiq | Watch `funding_only_watch` | seed 2026-11-12, no hiring signal |
| Pervado, Ember Labs | `not_evaluated_budget` | below the pre-rank cut (budget 4) |
| 5 rows | dropped at ingest | radio "SDR", Hilton Head, enablement, inbound-only, `pr.report` |

The CRM diff proposes 1 LocalCRM company record (Kuvio, the only account ≥ 50), diff hash `718558fe2a34d09a`, not applied. Cost table: 8 Firecrawl calls / 97 credits. These are the real credits spent fetching these rows on 16 Nov.

## Test output

```
$ python3 -m unittest discover -s tests -v
test_angle_must_exist_in_the_brief (test_desk.TestFixtureRun) ... ok
test_check_point_four_cities_merge_into_one_signal (test_desk.TestFixtureRun) ... ok
test_credit_guard_stops_collection (test_desk.TestFixtureRun) ... ok
test_crm_adapter_is_company_only_and_local_only (test_desk.TestFixtureRun) ... ok
test_crm_apply_needs_matching_hash_and_is_idempotent (test_desk.TestFixtureRun) ... ok
test_determinism_same_inputs_same_bytes (test_desk.TestFixtureRun) ... ok
test_exclusions_and_outcomes_with_real_rows (test_desk.TestFixtureRun) ... ok
test_innerscale_is_an_agency_but_drops_for_age_not_for_being_an_agency (test_desk.TestFixtureRun) ... ok
test_kuvio_double_count_fixed_and_clearledger_borderline (test_desk.TestFixtureRun) ... ok
test_lemlist_in_an_or_similar_list_is_not_an_existing_customer (test_desk.TestFixtureRun) ... ok
test_not_evaluated_budget_and_costs_are_visible (test_desk.TestFixtureRun) ... ok
test_one_quote_supports_one_fit_rule_except_the_stated_pair (test_desk.TestFixtureRun) ... ok
test_render_refuses_without_skeptic_and_angles (test_desk.TestFixtureRun) ... ok
test_same_company_under_two_names_and_same_url_twice_are_merged (test_desk.TestFixtureRun) ... ok
test_self_competitor_and_known_customer_exclusions (test_desk.TestFixtureRun) ... ok
test_sidebar_quote_is_never_attributed_to_the_page_owner (test_desk.TestFixtureRun) ... ok
test_skeptic_drop_is_binding (test_desk.TestFixtureRun) ... ok
test_sqlite_uses_truncate_journal (test_desk.TestFixtureRun) ... ok
test_blocked_hosts_match_registrable_domain (test_desk.TestHygiene) ... ok
test_domain_normalisation (test_desk.TestHygiene) ... ok
test_no_personal_data_fields_or_values_accepted (test_desk.TestHygiene) ... ok
test_quote_gate_and_negation_trap_per_language (test_desk.TestHygiene) ... ok
test_title_false_positives_from_real_rows (test_desk.TestHygiene) ... ok
test_decay_matches_hand_calculation (test_desk.TestMaths) ... ok
test_inferred_slug_domain_caps_signal_score (test_desk.TestMaths) ... ok
test_relative_dates_are_anchored_and_marked_approximate (test_desk.TestMaths) ... ok
test_rounding_is_half_up_not_bankers (test_desk.TestMaths) ... ok
test_undated_signal_counts_half_weight_without_decay (test_desk.TestMaths) ... ok
test_labels_proposals_and_replay_with_refusal (test_desk.TestMemoryAndLearning) ... ok
test_repost_seen_longer_than_max_age_is_evergreen (test_desk.TestMemoryAndLearning) ... ok
test_rule_files_are_append_only (test_desk.TestMemoryAndLearning) ... ok
test_second_run_reports_only_what_changed (test_desk.TestMemoryAndLearning) ... ok
test_weight_proposal_from_confirmation_rates (test_desk.TestMemoryAndLearning) ... ok
----------------------------------------------------------------------
Ran 33 tests in 3.1s
OK
```

**Determinism, run twice:**
- The full suite was run twice; the outputs are identical apart from timing (`diff` reports nothing).
- `python3 tests/fixture_demo.py` built the fixture desk into two independent folders. The outputs are byte-identical:
  - `DESK.md` sha256 `96f6f86f…b084f4` in both
  - `desk.html` `ec1316e4…26cf35` in both
  - `crm_diff.json` `9bc9062b…37e4` in both

Coverage of the build prompt's required tests:
- decay and expiry ✓
- undated cap ✓
- determinism ✓
- dedup and merge ✓
- each exclusion reason ✓ (self, competitor, known customer, staffing, title false positive, blocked host, stale, expired, below fit)
- quote gate and negation ✓
- skeptic drop binding ✓
- angle must exist ✓
- crm-apply hash and idempotency ✓
- replay flips and refusal ✓
- only-new diffing ✓
- no personal fields ✓
- TRUNCATE ✓

## What I'm unsure about

1. **Synthetic rows in three tests.** The run-2 tests (new account, funding bonus, learning loop) use one invented company, "Acme Outbound Test Co" on the reserved `.example` TLD. Its snapshot text starts with "SYNTHETIC TEST TEXT". No real row could produce a new, evaluated account in a later run without another scrape. Everything else is real.
2. **Real company data inside `tests/fixtures/`.** It's public, company-level job-post text with no personal data, but unlike `workspace/` it isn't git-ignored. Aryaman should decide whether fixtures with real names may be committed, or whether I should git-ignore them and ship anonymised copies.
3. **The negation check looks one word past the quote, across line breaks.** On Kuvio's page, the line after the tools sentence starts "No somos…", and that tripped the check during the build. The fixture keeps the real next line ("Considera postularte si…"), so the fixture is faithful. Live pages could still trip on a list boundary. Limiting the after-word to the same line is a one-line change; I've left it unchanged so the reviewer can decide.
4. **Hustlr's domain** is `hustlr.example` with `domain_source: inferred_slug`. The page doesn't state it. Since the account is excluded, the guess doesn't affect any score.
5. **The learning loop needs at least 2 rejects with the same reason and at least 3 labelled accounts per signal type before it proposes anything.** Those minimums are deliberately conservative. A test checks that it refuses to learn a weight from 2 labels.
6. **Known-customer domains** (voicelab.example, spendwise.example, ledgerlane.example) are still `inferred`, and DESK.md says so. A check costs 3 page reads at CP3 if wanted.

## Reviewer: please check

1. Recompute Kuvio (62.2) from `review/02-fixture-DESK.md`'s breakdown and confirm `uses_outbound_tooling` shows as "not counted".
2. Open `tests/fixtures/run1_candidates.json` and spot-check 3 rows against the named `_feasibility/` files.
3. Does the fixture DESK.md pass the founder test? Look at the order of sections, the one-line "why", and how much of the page is the ranked list vs. drops and method.
4. `test_labels_proposals_and_replay_with_refusal`: is refusing a rule change that drops a human-confirmed keep (unless `--override "<reason>"`) the right behaviour, and is the replay report (`replay-v1-v2.md`) clear enough?
5. Questions 1–3 in "unsure": synthetic run-2 rows, real names in committed fixtures, and the negation look-ahead across lines.

**Credits so far:** 154 confirmed + 5 pending, plus 2 calls of unknown cost. CP2 added 2 scrapes (Citadel, Hustlr) to give the fixtures real text.
