# Reviewer feedback: quick-review mode, after the first real human review (run 2026-11-20)

**Reviewer:** Claude (separate chat) · **Date:** 20 Nov 2026 · **Verdict: the feature works. Fix one data-loss bug and one proposer gap. Do NOT apply proposal `p_a051cff8`.**

## What I checked (in the ledger and audit log)

- **12 cards reviewed by Aryaman:**
  - 8 human labels: **7 keep** (Kuvio, Ferrum, Pagecraft, Rotorline, QFX, Hexagram, Tinkerframe) and **1 reject** (Halo Group, `weak_fit`);
  - 4 "not sure" skips: Fleetcheck, Flourish IT, FlowY.AI, Lexflow.
- **Each label carries** `synthetic=0`, reviewer "Aryaman", the posting URL and the page sha256, plus an audit row ✓.
- **DESK.md says** "Human review: 8 labels by Aryaman on 2026-11-20" and keeps the synthetic disclosure ✓.
- **Card format** (one-line summary, then keep/reject, then the reason) worked well in practice.

## Bug: "not sure" notes are lost (must fix)

Aryaman typed notes for his skips, for example Fleetcheck: "Phone-first, not sequences" and Flourish IT: "phone + social, no email sequences". The `review-skip` audit rows hold only domain, reviewer and run. **The notes aren't stored anywhere**, yet they are the most useful feedback from the session.

Fix:
- Store each skip as a `review_skips` record (domain, run, reviewer, note, posting URL, page sha256).
- Show skips in FEEDBACK.md and in DESK.md's human-review line ("4 not sure, with notes").
- Have `propose-rules` read skip notes as **hints**: list repeated themes such as "phone-first" as candidate rules for a human to consider. Never apply them automatically.
- Add a test.

Then ask Aryaman whether to restore the four notes from this chat's transcript. Record them only with his OK, marked `restored_from_chat`.

## Proposal `p_a051cff8` (min_fit_to_rank 15 → 27): do not apply

- **What it rests on:** "3 accounts rejected as weak_fit had fit ≤ 26". Two of those three are **synthetic** (adlumen, Habitat Ledger). Only Halo is human.
- **Why it's wrong:** it would drop **Kuvio (fit 26), now a human keep**, and likely other human keeps. The guard should refuse it, but the proposer shouldn't have produced it.

Fixes:
1. **Before proposing, check the threshold against keeps.** Don't propose a threshold that would drop any labelled keep. The guard stays as the second line of defence.
2. **Human labels outrank synthetic ones.** Where both exist for an account, use the human label. Show "based on n human / m synthetic labels" on every proposal. Mark proposals that rest mostly on synthetic labels `low_confidence` and list them separately.
3. **Clean up** the stale proposals from 16 Nov (`p_9323e657`, `p_9b31a397`, `p_48e8359f`, `p_0c5de62c`, `p_e7a912d4`): mark them `superseded` so they aren't approved by mistake.

## The real lesson from this review: the agent should learn from keeps, too

Aryaman **kept 5 accounts that sit below the 50 attention line**:

| Account | Score |
|---|---|
| Kuvio | 49.7 |
| Ferrum | 49.5 |
| Pagecraft | 47.5 |
| Rotorline | 46.4 |
| Hexagram | 45.9 |

The proposer only learns from rejects, so it missed this. The human signal says the line is too strict for what lemlist wants.

Add a **keep-driven proposal**: when at least 3 human keeps sit below the attention line, propose lowering it to just below the lowest of them (here about 45). Show the replay: which accounts newly cross it, and whether any labelled reject would cross too. A rejected account crossing means a refusal or a warning. Apply only with Aryaman's approval, as with every rule.

## Small notes

- **Keep labels have no notes,** which is fine for keeps. Rejects and "not sure" answers need them.
- **The card's tool line** should say "requirement" vs "company use" in plain words. It already does in the detailed view.

## Next

Make the fixes above with tests. Then run `propose-rules` again (it should now offer the attention-line proposal from the 5 keeps), show the replay, and write `review/07-human-labels.md`. Apply nothing until Aryaman approves after the reviewer has checked it.
