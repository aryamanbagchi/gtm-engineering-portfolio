# CP14: the four required fixes from the CP1b review

**Date:** 25 Nov 2026 · **Status:** waiting for review.

- **P2 only:** no lemlist rule or ledger edits, no paid calls, nothing applied to any CRM.
- The §7 readiness items are not started.
- **Evidence nothing lemlist changed:**
  - The lemlist ledger was last written at 12:03:57 on 25 Nov (its newest audit row is still CP12's `crm-propose`).
  - Rule files v1–v6 date from 16 and 20 Nov.
  - LocalCRM holds 0 records.
- Backups before editing: `desk.py.bak-cp14` and `test_generalise.py.bak-cp14` (outside the project). No files deleted.

## Results

| Check | Result |
|---|---|
| **P2 tests** | **146 passing.** That's 143 before, plus 3 new: 2 classic-isolation tests and 1 different-posting upgrade test. |
| **Golden (lemlist byte-identical)** | **4/4 OK:** `test_lemlist_every_run_every_rule_version_identical`, `test_lemlist_rendered_desks_identical`, `test_lemlist_v6_replay_identical`, `test_fixture_demo_desk_byte_identical`. |
| **`fixture_demo.py`, fresh folder** (a new `mktemp -d`) | "identical across two independent builds: True" |
| **Leak check**, run on `projects/02-buying-signals` | **3 problems, all in one file:** the reviewer's own CP1b review, which names the private target's paths (now kept outside this project, see `13-cp1b-REVIEW-SUMMARY.md`). No hits in `tools/`, `tests/`, the README, CLAUDE.md, SKILL.md or this note. |

## Fixes

1. **The classic profile is isolated.** Tests first: 2 tests failed before the change and pass after.
   - **Validation:** `validate_rules` refuses `titles`, `classes` and any `signals.types.<t>.stage_weight` in a rules file without `signals.scored_types`. The message names the key and says to set `signals.scored_types`. This applies at `init` and at `apply-rule`.
   - **Code, as a second line of defence:** with a classic profile, the title config falls back to the lemlist defaults, `class_codes` adds no extra codes, and `stage_weight` and `classes.drop` are ignored.
   - Tests: `test_classic_rules_with_custom_keys_are_refused` (all three keys) and `test_classic_rules_ignore_custom_keys_in_code`. **Golden is still 4/4 byte-identical.**
2. **Reserved domains:** all 27 uses of `example-ai.com` in `tests/test_generalise.py` are now `ai.example`. One display assertion changed with it: the derived company name is now "Ai" (`**Ai** (ai.example)`) instead of "Example-Ai". The leak check was re-run (above).
3. **Upgrade test:** `test_gtm_quote_from_a_different_posting_does_not_upgrade`.
   - Setup: a GTM-engineering class quote saved from a second posting (`/jobs/9`, a different snapshot) at the same company.
   - Result: the Founder's Office role at `/jobs/2` stays `role_adjacent` at 9.5, with no "upgraded" note.
   - It passed without code changes, because upgrades were already keyed by the posting URL. The test now pins that behaviour.
4. **Docs:**
   - **README:** a new section, "Running it for another target". It covers the classic vs custom profile, a table of every optional key, the validation rules, an invented example (`acme-hiring`, `.example` domains; I checked that it parses as JSON), and what isn't ready for custom profiles yet.
   - **CLAUDE.md:** a new "Target profiles" rule.
   - **SKILL.md:** a new section, "Which target, which profile?". For a custom profile, collection, classes and labels come from that target's rules and its own collection plan; the lemlist collection table (section 1) and class list (section 2) apply to lemlist only. It also says not to run the quick review on a custom profile until the card and labels are generalised (review §7 item 2).

## Open questions

1. **The CP1b review file names the private target.** Before any public copy of P2 it should move out of `review/`. (Done since: it is kept privately; `13-cp1b-REVIEW-SUMMARY.md` is the public summary.)
2. **The private target's leak check reads too few keys** to know that target's company domains. That's a fix in the private target's own tooling, not P2.

**Stopping here.**
