# 15: "keep but" in the quick review

**Date:** 26 Nov 2026 · **Credits:** 0 · **Paid calls:** none · **CRM writes:** none · **Rule or ledger edits to lemlist:** none.

## What it does
1. **Recording.**
   - "keep but" asks for a one-line **concern**. It records a **keep** label plus the concern (in `note`) and a **concern theme** (new `labels.concern_theme` column, added on open).
   - **Theme:** given with `--theme`, or the first `quick_review.note_themes` pattern the concern matches (lemlist: its built-in note themes), else `other`. An unknown theme is refused, and so is a missing or multi-line concern.
   - **Replies:** in a custom profile, every keep reply gets a "<reply> but" twin automatically (e.g. "keep star but" → keep, excited, with a concern). lemlist gets "keep but" (alias `kb`). The interactive review asks for the concern and offers the themes with the matched one pre-selected.
2. **A keep everywhere.**
   - **Tiers:** a kept worth-a-look account moves into the CRM diff.
   - **Learning:** `latest_labels` sees a keep.
   - **Where the concern shows:**
     - inline in DESK.md: "**kept, but** (reviewer, theme): “note”"
     - as a last `Concern:` line on later review cards for the account
     - in `desk.py brief-context --domain <d>`: label, reason, concern, score, angle; read-only. A brief reads this and addresses the concern as an open question.
   - FEEDBACK.md and the review summary ("Kept: n (k with a concern)") mention it too.
3. **Softening proposal.**
   - **When it's offered:** `propose-rules` offers `soften_penalty` (the penalty halved, e.g. −12 → −6) when all of these hold:
     - 2 or more accounts kept by a person share a concern theme
     - that theme is tied to a penalty: `note_themes.<theme>.penalties` (validated against `fit.penalties`), or a penalty whose id or group equals the theme name
     - the penalty fired on at least one of those accounts. A penalty that never fired would make a no-op proposal, so none is offered.
   - **Checks:** it goes through the usual checks (labels basis, replay preview, withheld if it would drop a keep, a warning if it would lift a reject).
   - **Never applied automatically:** only `apply-rule <id>` applies it. `apply_change` checks the new value is negative and smaller in size than the current one.

## Tests (written first): `tests/test_keep_but.py`, 13 tests, synthetic `acme-hiring` on `.example` domains
- **Recording:** a theme matched from the note; keep star but → excited; no match → `other`; a missing concern, unknown theme or multi-line concern is refused; a plain keep has no theme.
- **Counts as a keep:** the kept worth-a-look account appears in the CRM diff; `latest_labels` returns keep.
- **Shown:** the DESK.md row, the later card's last line, and `brief-context`, which shows the concern for a keep-but account and none for an account without one.
- **Softening:** two kept "too_senior" concerns → one `soften_penalty` (seniority_senior −12 → −6) with a replay; rules stay at v1 until `apply-rule`, which then sets −6. One concern, or a theme with no penalty link → no proposal. A theme naming an unknown penalty is refused at `init`.
- **Classic:** lemlist's replies include "keep but".

## Results
| Check | Result |
|---|---|
| `python3 -m unittest discover -s tests` | **168 tests, OK** |
| `tests/test_golden.py` (lemlist evaluate / render / replay, fixture DESK.md) | **OK, byte-identical** |
| `tests/fixture_demo.py` in a fresh folder | identical across two builds: **True** |
| Leak check on this project | **0 problems**, 3 warnings (two ordinary English words, allow-listed as common words), 4 allow-listed |

## Changed files
- `tools/desk.py`:
  - `review_config` (but replies and theme penalties), `concern_theme_for`, `kept_concern`, `concern_text`
  - `record_label`/`record_review` (concern theme), the review card and DESK.md row, `feedback_md`, `review_summary`
  - `softening_proposals`, `penalty_points`, the `soften_penalty` change
  - `brief-context` command, `review-answer --theme`
  - Backup: taken outside the project before editing.
- README (steps 9 and 10, quick_review row) and SKILL.md (step 4b: the replies, asking for the concern, `--theme`, showing a `soften_penalty`; new step 4c: `brief-context` before a brief).

## Visible change for lemlist
The review prompt now lists "keep · keep but · …", and a card can have a 6th `Concern:` line. Scores, rules, renders and replays are unchanged.

## Not done
- The lemlist built-in note themes have no penalty links, so a lemlist "keep but" never produces a softening proposal until a theme is linked to a penalty.
- P1 itself was not changed: `brief-context` is the hand-off, and SKILL.md tells the brief step to use it.
