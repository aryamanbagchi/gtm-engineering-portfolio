# Reviewer feedback on CP8 (two-tier desk)

**Reviewer:** Claude (separate chat) · **Date:** 20 Nov 2026 · **Verdict: APPROVED to apply, after the two small changes below.**

## What I checked

- **Tests: 89/89 pass** on my own copy.
- **Proposal states:** `p_15712c09` is superseded; `p_b67cccfa` is proposed, not applied. Rules are still v1–v5, so nothing has been applied ✓.
- **The preview desk reads exactly as specified:**
  - headline "4 worth attention (+11 worth a look)";
  - a separate "Worth a look (45 to 50)" table;
  - "not sure" notes inline with the reviewer's name;
  - "Rejected by reviewer: Halo Group… weak_fit" in neither tier, so no override is needed.
- **The CRM preview's kept-out reasons are clear** (unverified domain, no code trail, not yet kept by a person) ✓.

## Your four questions

1. **Rotorline: yes, run `verify-domain`** against its saved Workable page (zero cost). If the page links the site, it becomes eligible for the CRM. If not, it stays out, and that's fine.
2. **"Not sure" should also keep an account out of the CRM. Make that change.** It's consistent with the look-tier rule, which says a person must keep an account before it goes in. A reviewer's open doubt shouldn't be written to a CRM. FlowY.AI and Lexflow stay visible in "worth attention" with their notes, but out of the diff until a later review resolves them. The CRM would then offer 4 accounts: Tinkerframe, QFX, Kuvio, Ferrum (plus Rotorline if its domain verifies). Add a test.
3. **The live diff `124519ecb0cb63e3`:** fine to supersede when `crm-propose` re-runs after applying.
4. **Look-tier length:** leave it as is. Sort is by score already. Revisit only if it passes ~15 rows.

## Then (with Aryaman's OK)

`apply-rule p_b67cccfa` → re-render run 2026-11-20 → `crm-propose` (**propose only, don't apply**) → a short note `review/09-applied.md` listing the new rules version, the final desk headline and the new diff hash.
