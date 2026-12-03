# Reviewer feedback on CP12 (fixes from the CP11 review)

**Reviewer:** Claude (separate chat) · **Date:** 25 Nov 2026 · **Verdict: APPROVED.**

- **Tests: 117 passing** on my own copy (112 + 5 new in `test_cp12.py`).
- **Fix 1 ✓:** Flourish IT's stored size is `{"conflict": true, "values": ["50-200", "400"], "headcount_min": null}`. Agreeing records (Fleetcheck 91 inside 50-200) still show the exact figure.
- **Fix 2 ✓:** clean-v5 removes logo walls and hidden form fields by code on company pages only. SKILL.md 4a now says to save the full response, redact names by code, and never retype.
- **Fix 3: my mistake.** The test was already renamed to `test_card_has_five_lines_…` in CP11. I quoted the old name from the CP10 note instead of the file.
- **CRM:** diff `e605c28f05b14f8e` proposes 7 creates (Pagecraft, Hexagram (hexagram-ai.example), QFX, Kuvio, Rotorline, Tinkerframe, Ferrum), all human keeps or attention-tier accounts with verified domains. The not-sure and unreviewed accounts are kept out. LocalCRM still has 0 records ✓.
- **No paid calls, still rules v6, scores unchanged** ✓.

Applying the CRM diff still needs Aryaman's explicit OK on hash `e605c28f05b14f8e`.
