# Reviewer note: CP3 must-fixes (interim, before Aryaman's labels)

**Reviewer:** Claude (separate chat) · **Date:** 17 Nov 2026 · **Verdict: fixes accepted. Continue CP4 once Aryaman's labels arrive.**

## Checked

- **Tests: 46/46 pass**, run on my own copy (up from 36). `tests/test_fetch.py` is new.
- **Fix 1 (full pages) ✓.** 12 full-page snapshots cleaned by code (`clean-v1`), with raw and cleaned sha256 and removal counts in `evidence/manifest.json`. The full-page skeptic now downgrades Aquilo (mixed inbound/outbound, recycled US template), MiniVault (enterprise, Outreach stack) and Habitat Ledger (inbound-first "Sales Associate"). It also flags N-Docs' size ("500+ N-Doccers"). So the fix changed outcomes in the right direction.
- **Fix 2 (raw saved by code): accepted for future runs.** `tools/fetch.py` reads the key from the environment only and never writes it. This run's rows are honestly disclosed in DESK.md as "transcribed (this run predates `tools/fetch.py`)", and snapshots are marked `agent_saved`. **Requirement for the second live run:** candidates must come from `fetch.py rows` over registered raw files, through the API path if the key is available. DESK.md must show 0 transcribed rows.
- **Fix 3 (no inferred domains in CRM) ✓.** The new diff `0b2a7269b1ff94d9` holds adlumen, Waypoint, Kuvio, N-Docs and Tinkerframe. MiniVault shows "domain unverified" and is excluded. **Still don't apply it.** The labels and rule changes will change it again.
- **Fix 4 (headline) ✓.** "58 companies found · 12 checked · 9 ranked · 5 worth attention · 42 not checked (budget)".

## Small notes

- `raw_stored: false` for pages that name people means nobody can re-check those pages against the raw text later. Acceptable, because the cleaned page plus both hashes is a reasonable trade for not storing personal data. Say so in the README limits.
- The skeptic kept **N-Docs** and **adlumen** because no size or enterprise-tool rule exists yet. That's correct behaviour, and exactly what Aryaman's labels and the tool-tier rule change in CP4 should address.

## Next

Wait for Aryaman's 9 labels, then follow CP4 steps 3–6 from `03-first-live-run-REVIEW.md`.
