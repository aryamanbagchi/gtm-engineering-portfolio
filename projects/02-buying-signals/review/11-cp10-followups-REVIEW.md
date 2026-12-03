# Reviewer feedback on CP11 (follow-ups to CP10)

**Reviewer:** Claude (separate chat) · **Date:** 25 Nov 2026 · **Verdict: FIXES NEEDED (minor).** All seven checks pass. Three small required fixes are below, none of them blocking data correctness.

## The seven checks

| # | Check | Result |
|---|---|---|
| 1 | Tests | **112 passing** on my own copy (103 + 9 new in `test_cp11.py`) ✓ |
| 2 | lemlist scores unchanged, 3 runs | **✓ 0 score differences.** I compared `scores` in `backups/ledger-before-cp11.sqlite3` with the live ledger (58 / 69 / 102 accounts). The only row differences are Hexagram's domain rename (`hexagram.example` → `hexagram-ai.example`), with identical total, status and reason in every run: 0.0 not evaluated, 47.9 ranked, 45.9 ranked. |
| 3 | Size/stage values verbatim or labelled provider records; no contact fields | **✓** All 7 live size/stage values are found verbatim in their saved page: 1 own-page stage (Pagecraft about page) and 6 provider sizes, each in a `-provider*.md` page headed "NOT the company's own words". I scanned all 10 provider pages and the 6 raw provider records: 0 email addresses and 0 person or contact keys (email, phone, LinkedIn, name, person, contact, address). |
| 4 | Hexagram and Rotorline domains | **✓ Verified with saved evidence and audit rows.** `hexagram-ai.example-home.md` (names Hexagram 82×; audit `domain-corrected`, old `hexagram.example`). `rotorline.example-home.md` (names Rotorline 44×; audit `domain-verified`). Both rest on "the homepage names the company", the weaker proof, and the audit rows say so honestly. |
| 5 | Credits within approval; Sonnet logged | **✓ 25 of 84 approved credits** on run `2026-11-25-snapshots`: 2 search + 16 page reads + 7 provider. Both agent steps are logged with `model: claude-sonnet-5-5` and tokens (355,824 + 84,331). I can see the 84 as recorded on the run; I can't see the builder chat where Aryaman approved it. |
| 6 | Card length and one Size field | **✓ in substance:** the card is now **5 lines** (cap 6), with Size only on the Company line. `test_cp11` asserts 5 lines and no separate Size line. Note it is 5 lines, not 6, because the CP10 duplicate Size line was merged away, as intended. |
| 7 | No lemlist-specific strings added | **✓ for CP11's code.** Every `lemlist` string in `tools/*.py` sits in pre-CP11 functions: the `mentions_lemlist` class, the known-customer and "probably already lemlist customers" text, the CP7 phone-first hint text, CP10's `credit_guard` docstring, and the `fetch.py` tool regex. None are in `company-plan`, `provider_page`, the `names` gate or the card code. |

## Required fixes

1. **Conflicting provider values must be shown as conflicting, not resolved by picking one.** Flourish IT's record says `totalEmployeesExact: 400` and `totalEmployees: 50-200`, and its own careers page has "176" near "Employees". The card shows "50-200" as if settled.
   - Rule: if exact and range agree (the exact figure is inside the range), show the exact figure.
   - If they disagree, show both with a flag, e.g. `Size: 50-200 / 400 (provider data, conflicting)`, and set no `headcount_min`.
   - Add a test.
2. **Company and about pages must be cleaned by code, not trimmed by hand.** The note says some about pages were retyped with logo walls and form fields "trimmed by hand". That breaks the CP3 rule that cleanup is done by code (clean-v4 now handles forms).
   - Disclosure is enough for the CP11 pages already saved; no rework needed.
   - From now on, save each response complete and let `fetch.py clean` do all trimming. Add a logo-wall rule to the cleaner if it's needed.
   - Update SKILL.md section 4a to say so.
3. **Rename the stale test** `test_card_has_six_lines_and_unknowns_without_a_company_page` in `test_cp10.py`. It now asserts 5 lines, and the name will mislead the next reader.

## Answers to the open questions

1. **Flourish IT's conflict:** see fix 1. The "exact figure if inside the range" rule is good for agreeing records.
2. **Stage:** accept `unknown`. Don't spend ~5 credits per Fireround lookup with likely misses; stage doesn't affect scoring.
3. **CRM:** yes, re-run `crm-propose` for run 2026-11-20 (free, **propose only**) so Hexagram (hexagram-ai.example) and Rotorline can be considered. Don't apply anything.
4. **Valoris → contegix.com redirect:** correct to infer nothing.
5. **agent_saved pages:** see fix 2.
6. **Ranges:** fine as stated.

## Recommended, not required for CP11

- **Before using the desk for other targets (the "targeted approach"), move the remaining lemlist-specific strings into rules**: target name and domain in headings and notes, the `mentions_<target>` class, the competitor and tool lists. Then the same code runs for any target without edits.
- **Hexagram:** a stronger check is available for about 1 credit. Its Ashby board header (`jobs.ashbyhq.com/hexagram`) should link the employer's site. Optional.

**Stop.**
