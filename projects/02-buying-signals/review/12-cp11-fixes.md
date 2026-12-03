# CP12: fixes from the CP11 review

**Date:** 25 Nov 2026 · **Status:** waiting for review.

- **No paid calls:** 0 credits, 0 model calls.
- No rule-version change: still **v6**.
- No CRM writes: LocalCRM has 0 records.
- **lemlist's scores are unchanged** across all 3 runs (0 differences; Hexagram is compared under its corrected domain).
- Ledger backup: `workspace/lemlist/backups/ledger-before-cp12.sqlite3`. No files deleted.

**Tests: 117 passing.**
- The 112 existing tests pass. One assertion changed: CP11's test pinned the cleaner to "clean-v4", and now checks "v4 or later" because of the intended bump to v5.
- 5 new tests, in `tests/test_cp12.py`.

## Required fixes

1. **Conflicting provider sizes are shown as conflicting.** The code, not the extractor, now reads every headcount line on a provider record (`totalEmployees`, `totalEmployeesExact`, `employees`, `estimated_num_employees`, …):
   - **If they agree** (each exact figure falls inside every range), the card shows the most exact one, with `headcount_min`.
   - **If they disagree**, it shows all of them, e.g. `Size: 50-200 / 400 (provider data, conflicting)`, with no `headcount_min`.
   - Tests: `test_agreeing_exact_and_range_show_the_exact_figure`, `test_conflicting_values_are_both_shown_flagged_without_headcount_min`, `test_single_headcount_line_is_unchanged`.
   - Re-applied to the six stored provider sizes (free).
     - **Flourish IT** now reads `Size: 50-200 / 400 (provider data, conflicting)`.
     - Fleetcheck stays 91: inside 50-200, so they agree.
     - Pagecraft 73, Rotorline 310, FlowY.AI 50-200 and Lexflow 10-50 are unchanged; each has only one headcount line.
2. **Company and about pages are cleaned by code only.**
   - **clean-v5:** for `--page company_home`, the cleaner drops logo walls (runs of 4+ lines that hold only images or links, blank lines allowed between) and hidden form-field names (`utm_*`, `hs_*`, `gclid`…). Job pages are unaffected, so their ATS header link still verifies domains.
   - Tests: `test_logo_walls_and_hidden_fields_are_removed_by_code_on_company_pages`, `test_job_pages_keep_their_header_links`.
   - **SKILL.md section 4a** now says to save the complete response exactly as returned, with no trimming by hand. Lines naming individuals go through `--redact-file`: code removes them and stores only a sha256 of each name. Copy the response with a tool, never by retyping it.
   - The CP11 pages already saved are not reworked, as the review said; their disclosure stands.
3. **Stale test name: already correct.** I renamed it in CP11 to `test_card_has_five_lines_and_unknowns_without_a_company_page` (test_cp10.py, line 63), and no `six_lines` name remains. The review probably read an older copy.

## CRM proposal (propose only, NOT applied)

`crm-propose --run 2026-11-20` → **new diff `e605c28f05b14f8e`: 7 creates.**
- **The 7:** pagecraft.example, **hexagram-ai.example**, goqfx.example, kuvio.example, **rotorline.example**, tinkerframe.example, ferrum.example. Hexagram and Rotorline are new; both are human keeps with domains verified since CP10.
- Diff `04e304b694f01752` is superseded.
- **Kept out:**
  - 4 accounts with a "not sure" note: flowy.example, lexflow.example, flourishit.example, fleetcheck.example;
  - 4 worth-a-look accounts not yet kept by a person: rxnorth.example, siteledger.example, fundfacts.example, vanwise.example.

Applying needs `crm-apply --run 2026-11-20 --approve e605c28f05b14f8e`, with Aryaman's explicit OK.

**Stopping here.**
