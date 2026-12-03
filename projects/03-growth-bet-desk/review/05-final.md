# CP5: Final (Project 3, Growth Bet Desk). STOP for the final review.

**Date:** 18 Nov 2026 · **Responds to:** `review/04b-demo-fixes-REVIEW.md` (the bet↔belief rendering fix and the CP5 checklist).

## The bet↔belief fix

- **Under every bet hypothesis**, in the verdict blocks and in "This week's bet", code prints "**Tests belief `B2-price-predictability`:** <canonical statement from beliefs/vN.json>".
- **`bet-new` returns** `tests_belief` (ID, statement, scope) plus `check_before_approving`, so the approver judges the link before the hash is approved.
- **Tests:** `test_bet_new_shows_the_belief_it_tests`, and the cross-week memo test now asserts the line. **70 tests pass.**
- **Memos regenerated with no new model calls.** I moved the CP4b workspace to `workspace/_superseded/lemlist-cp4b-run/` and reran `bash demo/run_demo.sh`, which replays the saved model outputs with the same seeds.
  - Both verdict files are **identical** to the CP4b run, apart from the `today` field: interim 45–34, final 93–80.
  - The cost total is unchanged at $1.7951.
  - `beliefs-replay`: no differences.
  - The memos are in `review/04-demo-memos/2026-*`. The CP4b copies are in `review/04-demo-memos/_cp4b/`.

## CP5 checklist

| Item | Where |
|---|---|
| README: founder pitch first (about 1 in 8 against about 1 in 100), then the trade, then the refusal | `README.md` top |
| README: the 3 memos linked, with memo 3's two-look line quoted | `README.md` "The Monday memo" |
| README: how to run (`run_demo.sh`, tests, `upworthy.py check`) | `README.md` "Run it" |
| README: method. The rule; calibration 0.95 → 0.97 with false switch and false stop side by side; with-guardrails A/A 4.5%/5.0%, plus the note that calibration excludes guardrails as registered; decidability; integrity; beliefs; the bet↔belief link as a human judgement | `README.md` "Method" |
| README: design decisions. Code judges and the model drafts; prose was cut as a liability; placeholders prove origin, not correctness; the hunch is a ranking hint | `README.md` "Design decisions" |
| README: the Clay hiring-criteria map, including cost-aware routing (Sonnet about 17× Haiku's cost per correct hunch pick, for +8.5 points; per-call overhead dominates) | `README.md` table |
| README: honest limits, cost ($1.80 API-equivalent, no charge) and attribution (Upworthy citation, CC BY 4.0, the 2024 correction, the P2 patterns reused) | `README.md` |
| `BRIEF.md` (one-page concept, listed in the build prompt's layout) | `BRIEF.md` |
| `CLAUDE.md`: hard rules in P2's style | `CLAUDE.md` |
| The skill: the weekly workflow | `.claude/skills/growth-bet-desk/SKILL.md` |
| Agent definitions | `.claude/agents/bet-drafter.md`, `memo-writer.md`, `hunch-haiku.md`, `hunch-sonnet.md` |
| `LOOM-OUTLINE.md` (2 minutes), opening with memo 3's two-look line and "B looked ahead twice. It wasn't better. The desk never crowned it." | `LOOM-OUTLINE.md` |
| Root status lines | `README.md` (status sentence, the Project 3 table row now pointing to the Growth Bet Desk, the resume line, an appended status paragraph), `CONTEXT.md` and `DECISIONS.md` (one appended section each) |
| The Campaign Studio superseded line | `projects/03-campaign-studio/BRIEF.md` (one appended status line; nothing else touched) |

## Definition of done (build prompt §8)

| Requirement | Status |
|---|---|
| All tests pass | ✓ 70 |
| One frozen confirmatory validation with its hash | ✓ `final/results.json` `661624fc…0de4`, plus the hunch outputs, in `SPLIT.lock` |
| The 3-week demo runs end to end from README commands, producing 3 memos | ✓ `bash demo/run_demo.sh` |
| The decidability refusal, the fake-winner catch and the approval-gated belief update are all shown | ✓ memos 1–3, plus the log |
| Every memo number traces to `facts.json`; every outcome is real-archive or `SIMULATED` | ✓ the template digit check plus the guard; demo outcomes stamped |
| The README states the honest limits | ✓ simulated outcomes; 2013–15 consumer media; possible training-data contamination; chosen and disclosed seed; scripted approvals; no live test; one reviewer |
| Reviewer sign-off on CP4 or CP5 | CP4b approved; **CP5 pending** |

**Boundaries kept throughout:**
- no API keys and no paid calls ($1.80 API-equivalent, 0 Firecrawl credits);
- nothing sent, posted or written to a CRM;
- no personal data (opaque IDs only);
- Projects 1 and 2 unmodified (read only);
- no files deleted: superseded runs were moved to `workspace/_superseded/` and `review/04-demo-memos/_cp4-run-1/` and `_cp4b/`;
- the downloaded data and the workspace are git-ignored.

## What I'm unsure about

1. **The Clay criteria map uses the reviewer's list of criteria.** I haven't checked Clay's own job posts. If you'll pitch Clay specifically, it's worth checking against a live posting.
2. **The README is long**, at about 210 lines. The founder pitch and memo sections come first, so a reader can stop after the first screen. Is that acceptable, or should the method and validation move into `docs/`?
3. **Mac Python is still unconfirmed.** Everything was run with Python 3.10.12 in the Linux VM that mounts this folder. The code avoids 3.12-only features, so any Python 3.10+ should work.

## For the reviewer to check

1. `README.md` (first screen): is the founder pitch accurate to `VALIDATION.md` (12%, 5 of 491, per 100 tests 88/12/0 against 36.5/0.4/63, the 32% refusal)?
2. `review/04-demo-memos/2026-12-15-MEMO.md`: is the "Tests belief" line under the hypothesis present, and is the rest unchanged from CP4b?
3. `CLAUDE.md` and `SKILL.md`: are the rules enforceable as written (every rule maps to a command or check)?
4. `LOOM-OUTLINE.md`: 2 minutes, opening on the two-look line, with the limits in one breath.
5. The root status lines and the Campaign Studio line: one line each, consistent with Projects 1 and 2.
