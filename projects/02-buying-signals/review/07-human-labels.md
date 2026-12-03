# CP7: learning from the first human review

**Date:** 20 Nov 2026 · **Status:** waiting for review.

**Nothing applied.** Rules are still v5, the CRM holds 0 records, and **`p_a051cff8` was not applied**: it is now marked superseded and can't be. No new run and no credits.

**Tests: 83 passing.** 7 are new, in `tests/test_human_labels.py`, and two existing tests in `test_desk.py` and `test_fetch.py` were adjusted for the new proposal lists.

## 1. "not sure" notes: not lost, but not shown

Correction to the CP6 review: **the four notes were stored all along**, in the ledger's `review_skips` table. Each row has the domain, run, reviewer, note, posting URL and page sha256. Only the audit row lacked the note, and that is where the review looked. So **there's nothing to restore from chat**, and I haven't added any `restored_from_chat` rows. The column exists if you ever want it.

The four notes, as you typed them:

| Account | Note |
|---|---|
| fleetcheck.example | Phone-first, not sequences: cold calling is the main channel, email secondary |
| flourishit.example | phone + social, no email sequences |
| flowy.example | Size unknown |
| lexflow.example | SDR team supporting AEs; outbound |

What was actually missing, now fixed:
- **FEEDBACK.md** has a "Not sure (skips, not labels)" section with every note and its source (quick review, or restored from chat).
- **DESK.md** for run 2026-11-20 now says: "Human review: 8 labels by Aryaman on 2026-11-20; 4 not sure, with notes."
- **The `review-skip` audit row** now includes the note.
- **`propose-rules` reads the notes as hints.** A theme that appears in at least 2 notes is listed for you to consider. It is never a proposal and never applied.

**Hints from this review:**

| Theme | Accounts | Candidate rule (for you to decide) |
|---|---|---|
| phone_first | flourishit.example, fleetcheck.example | Outbound is phone-led. Consider a fit penalty for phone-first teams (lemlist's strength is multichannel sequences). |
| no_email_sequences | flourishit.example, fleetcheck.example | Consider requiring email or sequence evidence for `outbound_motion`. |

"Size unknown" and "SDR team supporting AEs" each appear once, so they produce no hint.

Tests: `test_not_sure_note_is_kept_and_shown_in_feedback_and_desk`, `test_repeated_note_themes_are_hints_never_proposals`.

## 2. Proposer fixes

1. **Keep check before proposing.** Every candidate proposal gets a preview replay on the latest run.
   - If it would drop a labelled keep, it is **withheld**: not saved and not offered.
   - If it would lift a labelled reject over the attention line, it is offered **with a warning**. `apply-rule` then refuses it unless you pass `--override "<reason>"`.
   - The `apply-rule` guard stays as the second line of defence.
   - Test: `test_threshold_that_would_drop_a_keep_is_never_proposed`.
2. **Human labels outrank synthetic ones.**
   - Learning already used the latest human label over any synthetic one.
   - Every proposal now carries `labels_basis` ("based on n human / m synthetic labels"). Proposals resting mostly on synthetic labels are `low_confidence` and listed separately.
   - Test: `test_human_label_outranks_synthetic_and_basis_is_shown`.
3. **Superseded proposals.** A new `desk.py supersede <ids> --reason` command marks proposals superseded, and `apply-rule` refuses them. Files are kept.
   - Marked: `p_9323e657`, `p_9b31a397`, `p_48e8359f`, `p_0c5de62c`, `p_e7a912d4` (stale, 16 Nov), plus **`p_a051cff8`**. I included that last one so it can't be approved by mistake; the keep check would now withhold it anyway.
   - Test: `test_superseded_proposals_cannot_be_applied`.
4. **Keep-driven attention-line proposal.** When at least 3 human keeps sit below the line in the latest run, the proposer suggests lowering the line to just below the lowest kept score.
   - Each replay row now also shows which side of the old and new line an account is on.
   - Tests: `test_three_human_keeps_below_the_line_propose_lowering_it`, `test_reject_lifted_over_the_new_line_is_a_warning_and_apply_needs_override`.

Small changes:
- The card's tool line now says in plain words "company uses these tools (full bonus)" or "candidate requirement, not proof of company use (half bonus)".
- An account with no signal on record now drops cleanly instead of crashing the scorer.

## 3. `propose-rules` on the real ledger (rules v5, run 2026-11-20)

| | Result |
|---|---|
| **Offered** | **`p_15712c09`: attention line 50 → 45**, based on 5 human / 0 synthetic labels |
| Low confidence | none |
| **Withheld** | the weak_fit threshold (`min_fit_to_rank` → 27), based on 1 human / 2 synthetic labels. It would drop 6 human keeps: Pagecraft, Hexagram, QFX, Kuvio, Rotorline, Ferrum. |
| Hints | phone_first, no_email_sequences (§1) |
| Signal confirmation | hiring_outbound: 7 labelled, 7 kept. No weight proposal. |

### Replay of `p_15712c09`

The full preview is in `runs/2026-11-20/replay-preview-p_15712c09.md`. Scores don't change; only the line moves.

| Account | Label | Score | Old line (50) | New line (45) |
|---|---|---|---|---|
| kuvio.example | **keep** | 49.7 | below | **above** |
| ferrum.example | **keep** | 49.5 | below | **above** |
| fleetcheck.example | not sure: "Phone-first, not sequences" | 48.9 | below | **above** |
| flourishit.example | not sure: "phone + social, no email sequences" | 48.6 | below | **above** |
| pagecraftinc.example | **keep** | 47.5 | below | **above** |
| **halogroup.example** | **reject (weak_fit)** | 46.4 | below | **above ⚠** |
| rotorline.example | **keep** | 46.4 | below | **above** |
| hexagram.example | **keep** | 45.9 | below | **above** |
| vanwise.example | — | 45.9 | below | **above** |
| fundfacts.example | — | 45.8 | below | **above** |
| rxnorth.example | — | 45.0 | below | **above** |
| siteledger.example | — | 45.0 | below | **above** |

**Effect:** "worth attention" for run 2026-11-20 would go from **4 to 16 accounts**. The 4 already above are Tinkerframe, FlowY.AI, QFX and Lexflow. The 12 new ones:
- the 5 human keeps;
- 2 "not sure" accounts with phone-first notes;
- your one weak_fit reject, Halo;
- 4 unlabelled accounts.

**Guard result:** "halogroup.example (human label): a reject would be lifted above the line". So `apply-rule p_15712c09` **refuses without `--override "<reason>"`**. If applied with an override, Halo would show above the line on the desk but stay out of the CRM diff (reject labels already keep accounts out). The unlabelled and "not sure" accounts that cross would enter the CRM diff only if their domains are verified.

## 4. What I'm unsure about / your decisions

1. **Line at 45 or somewhere between?** 45 is the rule the review asked for ("just below the lowest keep"). Two in-between options:
   - **46** would keep 4 of your 5 keeps, losing Hexagram (45.9).
   - **47** would avoid lifting Halo (46.4) and Rotorline (46.4), but would lose Rotorline and Hexagram.

   Or keep 50 and add the reviewer's "worth a look" tier (CP5 sign-off, item 2) instead of moving the line. Your call; any of these is a `propose --file` change with replay.
2. **The phone-first hint is real but small.** It comes from 2 notes, both on accounts the new line would lift. If you agree with it, a rule for it would partly offset lowering the line. That would be a separate proposal with its own replay.
3. **"not sure" accounts aren't labels**, so the guard ignores them. Fleetcheck and Flourish IT would cross the new line despite your notes.
4. **The keep-driven rule only looks at the latest run.** That's right for now (one human review), but it's worth revisiting when keeps exist across several runs.
5. **About my CP6 claim.** I wrote then that the notes were stored, and they were; the review missed it. I've added the note to the audit row so the two records match.

## 5. Files

- `tools/desk.py`: proposer, `supersede`, replay line sides, skip notes in FEEDBACK/DESK/audit, note hints.
- `tests/test_human_labels.py` (new); `test_desk.py` and `test_fetch.py` adjusted.
- `README.md` (learning loop) and `.claude/skills/signal-desk/SKILL.md` (summary step).
- In the git-ignored workspace:
  - proposal `p_15712c09.json` (proposed, not applied);
  - 6 proposals marked superseded;
  - `runs/2026-11-20/replay-preview-p_15712c09.md`;
  - re-rendered `DESK.md` and `FEEDBACK.md`.
- Ledger backup taken first: `workspace/lemlist/backups/ledger-before-cp7.sqlite3`.

**Stopping here.** Nothing is applied until you approve after the reviewer has checked.
