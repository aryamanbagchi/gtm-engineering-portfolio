# CP6: quick review mode

**Date:** 18 Nov 2026 · **Status:** waiting for review.

No new live run and no Firecrawl credits. **The real ledger has 0 human labels: nobody has reviewed yet.** I didn't answer anything on your behalf. The only session so far ran on a scratch copy as a mechanics demo (§4). No CRM writes and no rule changes.

**Tests: 76 passing.** 12 are new, in `tests/test_review.py`.

## 1. What was built

| Spec item | How it works |
|---|---|
| 1. Ask after render, never block | The `signal-desk` skill (step 4b) asks "Quick review? About 2 minutes, up to 12 accounts. (yes / later / skip)" after `render`, so the desk is already written. "later" runs `review --run <run> --write`, which writes `runs/<run>/REVIEW-QUEUE.md`. `desk.py review --run <run>` then runs the review interactively in a terminal; you can also ask Claude. |
| 2. Queue | Ranked accounts that are above the line, within 5 points below it, or skeptic-downgraded (verdicts carried forward count). An account is skipped if it has a human label on the **same posting URL and page sha256**; if the page changes, it is asked again. Shown closest to the line first, at most 12. **One deviation:** every above-line account always gets a slot (see §3). |
| 3. Card (≤6 lines; it is 5) | Company (domain, "domain unverified" if guessed) · score · rank / Why: hook quote / Size: stated-size quote or "unknown" / Tools: each tool with its tier (SMB, enterprise or other) and the line's strength (company use or requirement) / Signal: type, age · evidence link. |
| 4. Replies | keep · reject too_large · reject weak_fit · reject no_outbound_motion · reject other · not sure · stop. Numbers 1–7 work too. "reject other" and "not sure" require a one-line note. "not sure" goes to a new `review_skips` table, **not** to labels. |
| 5. Labels | Recorded through the same `record_label` path as `desk.py label`, never with `--synthetic`. Each label stores the reviewer (a short name; emails, phone numbers and URLs are refused), the run, the posting URL and the page sha256. The name is asked once per session. A human label now **requires** `--reviewer`. `latest_labels` (used by propose-rules and the replay guard) takes the latest human label over any synthetic one, and a later synthetic label never overrides a human one. All labels stay in the table, and `FEEDBACK.md` now has Reviewer and Run columns. |
| 6. Summary and proposals | The session ends with 3 lines (Kept, Rejected by reason, Skipped). It then runs `propose-rules` and shows each proposal with a **preview replay**: the flips and `would_drop_confirmed_keeps`, computed without writing rules, plus the `apply-rule <id>` command. Nothing is applied. |
| 7. DESK.md | The method section says "Human review: n labels by <reviewer> on <date>" (human labels in that run) or "No human review yet." Run 2026-11-17 now shows "No human review yet." |

New commands:
- `review --run R [--queue | --write] [--reviewer N]`
- `review-answer --run R --domain D --reply "<reply>" [--note] --reviewer N` (the skill records each chat answer this way)
- `review-summary --run R --reviewer N --since <ISO>`
- `label` gains `--reviewer` and `--run`.

## 2. Tests (spec → test)

| Spec | Test |
|---|---|
| Queue selection and ordering | `test_selection_and_ordering` (band, downgrade, distance order), `test_above_the_line_accounts_are_never_cut_by_the_cap` |
| Skip / "not sure" creates no label | `test_not_sure_creates_no_label_and_needs_a_note` |
| Human label overrides synthetic for learning | `test_human_label_overrides_synthetic_for_learning_and_history_stays` |
| Labels carry reviewer + posting/page hash | `test_label_carries_reviewer_posting_and_page_hash` (also: not asked again for the same page, asked again when it changes) |
| "later" writes REVIEW-QUEUE.md | `test_later_writes_review_queue` |
| Render never waits for review | `test_render_never_waits_for_review` (renders with no review; "No human review yet", then "Human review: 1 label by …") |
| Also | `test_card_is_compact_and_complete`, `test_reviewer_is_a_name_only_and_required_for_human_labels`, `test_interactive_session_asks_name_once_then_summary_and_proposals_applied_nothing`, `test_stop_ends_the_session_and_keeps_answers`, `test_session_shows_proposals_with_their_replay` |

## 3. Against run 2026-11-17's desk

`review --run 2026-11-17 --write` wrote `runs/2026-11-17/REVIEW-QUEUE.md` with 12 cards. In order:
- Pagecraft 49.7
- Halo Group 48.4
- Rotorline 48.4
- **Kuvio 52.0** (above the line)
- Hexagram 47.9
- Vanwise 47.9
- FundFacts 47.7
- RxNorth 46.9
- Siteledger 46.9
- adlumen 46.1
- N-Docs 46.0
- **Tinkerframe 62.0** (above the line)

Not shown because of the cap:
- **Mentor Robotics (45.3, in the band but cut by the cap; flagged in §5 item 1)**
- Habitat Ledger, PropNews, Entropy3D, Aether, Carewell, imagix, Remotia, MiniVault (skeptic-downgraded but far from the line)

**The deviation:** with closest-first ordering and a cap of 12, the band below the line crowded out Tinkerframe, the #1 account at 62.0. Above-line accounts are the ones the founder sees and the CRM diff carries, so they now always get a slot. The remaining slots go to the closest accounts below the line. Tell me if you'd rather keep strict closest-first.

Example card (real data):

```
**Halo Group** (halogroup.example) · 48.4 · #4
Why: "Our best opportunities are rarely inbound."
Size: "We have offices on three continents and 100+ colleagues worldwide"
Tools: none named
Signal: hiring_outbound, 3 d old · https://www.indeed.com/viewjob?jk=(posting id withheld)
```

## 4. Mechanics demo (scratch copy only)

I ran the interactive session on a copy of the ledger in a scratch folder outside the project. The reviewer name was "DEMO not a person", and I typed arbitrary answers to exercise every path: 2 × reject weak_fit, not sure + note, keep, stop.

**Result:**
- Summary: "Kept: 1 / Rejected: 2 (weak_fit 2) / Skipped (not sure): 1".
- `propose-rules` offered a `min_fit_to_rank` threshold change. The proposal used the demo labels together with the remaining synthetic ones.
- Its preview replay showed the flips and **"would drop keeps: kuvio.example"**, so `apply-rule` would refuse it.
- Nothing was applied.

**None of this is in the real ledger or FEEDBACK.md.**

## 5. What I'm unsure about

1. **The cap vs. the band.** Run 2 has 10 accounts within 5 points below the line, so 12 slots fill fast. Mentor Robotics (45.3) is cut even though it's in the band. Options: lower the band to 3 points, or raise the cap. Both are one-line constants (`REVIEW_BAND`, `REVIEW_MAX`).
2. **The "keep" reason is always `good_fit`.** The spec's replies have no keep reason, so `right_timing` and `agency_fit` aren't reachable from quick review. `desk.py label` still offers them.
3. **Reviewer identity is self-declared.** Anyone at the keyboard can type a name. That's fine for a single user, but it isn't authentication.
4. **A skip isn't remembered across sessions.** A "not sure" account comes back next time. That's deliberate, since it's unresolved, but it could be annoying.
5. **Preview replays use the latest live run.** That matches `apply-rule`. Reviewing an older run still previews against the latest one.
6. **The re-ask rule is per posting and page.** If the account's top posting changes (e.g. a new SDR post), it is asked again even if the company was already judged. That is what the spec says; flagging it in case you meant "per company".

## 6. Files

- `tools/desk.py`: quick review section, label columns, `review_skips` table, DESK method line.
- `tests/test_review.py` (new); one test in `tests/test_desk.py` now passes `--reviewer`.
- `README.md` (step 9 and how to label), `.claude/skills/signal-desk/SKILL.md` (step 4b), `CLAUDE.md` (commands and the human-label rule).
- `workspace/lemlist/runs/2026-11-17/REVIEW-QUEUE.md` and a re-rendered `DESK.md` (git-ignored).

**Stopping here.** Next step is yours: the first real quick review.
