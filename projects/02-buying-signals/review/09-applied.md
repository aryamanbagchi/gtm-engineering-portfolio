# CP9: two tiers applied (rules v6); CRM diff proposed, not applied

**Date:** 20 Nov 2026 · Applied with Aryaman's OK, after the CP8 review approved it. Tests: **90 passing** (1 new). Ledger backup first: `workspace/lemlist/backups/ledger-before-cp9.sqlite3`.

## Two changes before applying (CP8 review)

1. **"Not sure" keeps an account out of the CRM until it's resolved.**
   - Under the tiers rule, an account with an open "not sure" note is listed in the diff's `excluded` list as "reviewer not sure (<reviewer>): <note>".
   - It still appears in its tier on the desk, with the note inline.
   - A later human label resolves the doubt.
   - Test: `test_not_sure_keeps_an_account_out_of_the_crm_until_resolved`.
2. **`verify-domain` for Rotorline: not verified.**
   - The saved Workable page links only Workable's own company page, not Rotorline's site.
   - Per the review, it stays out of the CRM ("domain has no code trail"). It's still a human keep and shows in worth a look.
   - No re-scrape: this was a zero-cost check.

## Applied

- **`apply-rule p_b67cccfa` → rules v6** (`set_tiers`: worth attention ≥ 50, worth a look 45–50, human rejects in neither tier, "not sure" notes inline, CRM rule as specified).
  - Replay: `runs/2026-11-20/replay-v5-v6.md`.
  - The guard found nothing dropped or lifted, so no override was used.
- **Run 2026-11-20 re-scored under v6** (scores unchanged; tiers only) and re-rendered.

## Final desk headline (run 2026-11-20, rules v6)

> **This week: 4 accounts worth attention (+11 worth a look) for lemlist**
> 102 companies found · 59 checked · 42 ranked · 4 worth attention · 11 worth a look · 30 not checked (budget)

- **Worth attention:** Tinkerframe, FlowY.AI\*, QFX, Lexflow\*.
- **Worth a look:** Kuvio, Ferrum, Fleetcheck\*, Flourish IT\*, Pagecraft, Rotorline, Hexagram, Vanwise, FundFacts, RxNorth, Siteledger.
- **Rejected by reviewer:** Halo Group (weak_fit), in neither tier.

\* the "not sure" note is shown inline.

## CRM diff: proposed, NOT applied

**`c2750edb8b2e5ef4`**: 4 creates in LocalCRM: **tinkerframe.example, goqfx.example, kuvio.example, ferrum.example**. The previous diff `124519ecb0cb63e3` is superseded. LocalCRM holds 0 records and 0 writes.

Kept out (listed in the diff's `excluded`):

| Reason | Accounts |
|---|---|
| reviewer not sure | flowy.example, lexflow.example, fleetcheck.example, flourishit.example |
| domain unverified | pagecraftinc.example, hexagram.example |
| no domain code trail | rotorline.example |
| worth a look, not yet kept by a person | rxnorth.example, siteledger.example, fundfacts.example, vanwise.example |

Applying needs `crm-apply --run 2026-11-20 --approve c2750edb8b2e5ef4` with Aryaman's explicit OK.

**Stopping here.**
