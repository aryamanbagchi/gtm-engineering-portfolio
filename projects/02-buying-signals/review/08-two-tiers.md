# CP8: two-tier desk, proposed (not applied)

**Date:** 20 Nov 2026 · **Status:** waiting for review. **Nothing applied.** Rules are still v5, the CRM holds 0 records, and the live DESK.md for run 2026-11-20 is unchanged. Tests: **89 passing** (6 new in `tests/test_tiers.py`).

## What was done

1. **`p_15712c09` (line 50 → 45) is marked superseded.** Reason: replaced by the two-tier proposal. `apply-rule` refuses it.
2. **Two-tier change filed:** `propose --file requests/cp8-two-tiers.json` → **`p_b67cccfa`** (`set_tiers`, base v5). If applied it adds `score.tiers`:
   - **worth attention:** ≥ 50, unchanged;
   - **worth a look:** 45 to 50, its own table under the first;
   - **human rejects in neither tier:** they go on a "Rejected by reviewer" line with the reviewer and reason;
   - **"not sure" notes shown inline** in the account's row, until a later human label resolves them;
   - **CRM:** worth-attention accounts plus look-tier accounts **kept by a person**. Verified domains only, any reject label excluded.

   Scores don't change; only tiers, the display and the CRM selection do.
3. **New commands, both writing nothing to the rules:**
   - `replay-proposal <id>`: replays a proposal with tier-aware flips and the guard result.
   - `render --run <run> --preview-proposal <id>`: renders `DESK-preview-<id>.md` under the proposed rules. Only for score-neutral changes (`set_tiers`, `set_attention`).
4. **The guard is now tier-aware.** A reject entering worth attention or worth a look is a warning, and `apply-rule` needs `--override`. Under this proposal human rejects can't enter either tier, so **Halo needs no override.**

## Replay (`runs/2026-11-20/replay-preview-p_b67cccfa.md`)

Guard: **nothing dropped or lifted; `apply-rule` would not refuse.**

| Account | Label | Score | Before (v5) | After (p_b67cccfa) |
|---|---|---|---|---|
| kuvio.example | keep | 49.7 | below the line | **worth a look** |
| ferrum.example | keep | 49.5 | below | **worth a look** |
| fleetcheck.example | not sure | 48.9 | below | **worth a look**, note inline |
| flourishit.example | not sure | 48.6 | below | **worth a look**, note inline |
| pagecraftinc.example | keep | 47.5 | below | **worth a look** |
| halogroup.example | **reject** | 46.4 | below | **rejected by reviewer** (in neither tier) |
| rotorline.example | keep | 46.4 | below | **worth a look** |
| hexagram.example | keep | 45.9 | below | **worth a look** |
| vanwise.example | — | 45.9 | below | worth a look |
| fundfacts.example | — | 45.8 | below | worth a look |
| rxnorth.example | — | 45.0 | below | worth a look |
| siteledger.example | — | 45.0 | below | worth a look |

## Run 2026-11-20 desk, before and after

| | Before (live DESK.md, v5) | After (`DESK-preview-p_b67cccfa.md`) |
|---|---|---|
| Headline | 4 worth attention | **4 worth attention (+11 worth a look)** |
| Worth attention | Tinkerframe 59.4, FlowY.AI 54.0, QFX 54.0, Lexflow 54.0 | same four. FlowY.AI ("Size unknown") and Lexflow ("SDR team supporting AEs; outbound") now show your "not sure" note inline |
| Worth a look | (none: all listed as "Also ranked, below the 50 line") | Kuvio, Ferrum, Fleetcheck*, Flourish IT*, Pagecraft, Rotorline, Hexagram, Vanwise, FundFacts, RxNorth, Siteledger (*note inline) |
| Rejected by reviewer | Halo Group listed at #10 like any other account | "Halo Group (halogroup.example, 46.4) Aryaman: weak_fit", in neither tier |
| CRM (LocalCRM) | live diff `124519ecb0cb63e3`, proposed, 4 creates: the worth-attention four | would offer **6**: the four + **Kuvio, Ferrum** (human-kept, verified domains) |
| Kept out of the CRM | — | Pagecraft and Hexagram (unverified domains). **Rotorline** (domain has no code trail: transcribed run-1 row). 6 unlabelled or not-sure look-tier accounts (not yet kept by a person) |

## Things to decide or check

1. **Rotorline is a human keep but stays out of the CRM** because its domain has no code trail. A zero-cost `verify-domain` against its saved Workable page may fix that, if the page links the site. I haven't run it; say if you want it.
2. **FlowY.AI and Lexflow are worth attention while your "not sure" notes are on them.** The note now shows inline, and they would still go to the CRM. If you'd rather "not sure" also hold an account out of the CRM, that's a one-line change in `crm_props`.
3. **The live CRM diff `124519ecb0cb63e3` stays proposed.** If the tiers are applied, re-running `crm-propose` would supersede it with the 6-record version.
4. **11 look-tier accounts is a long second table.** A cap or sort tweak is possible later; I left it as specified.

Files:
- `tools/desk.py`: tiers, preview render, `replay-proposal`, tier-aware replay and CRM.
- `tests/test_tiers.py` and `CLAUDE.md` (commands).
- In the workspace: `requests/cp8-two-tiers.json`, `proposals/p_b67cccfa.json` (proposed), `p_15712c09` (superseded), `runs/2026-11-20/replay-preview-p_b67cccfa.md` and `runs/2026-11-20/DESK-preview-p_b67cccfa.md`.

**Stopping here.** To apply, after the reviewer has checked it: `apply-rule p_b67cccfa`, then re-render and re-run `crm-propose`. Both need your explicit OK.
