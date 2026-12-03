---
name: growth-bet-desk
description: Run the weekly Growth Bet Desk for a company (first: lemlist). Draft decidable bets from Project 1 findings, gate them through tools/betdesk.py (decidability, lock by hash, fair split, integrity, code judge), propose belief changes, and render the Monday memo. Use when asked to run, continue or explain a week of the growth desk.
argument-hint: <target slug> <memo date YYYY-MM-DD>
---

# Weekly growth desk

Read `CLAUDE.md` first. Everything goes through `python3 tools/betdesk.py --target <slug> …`. Create a task list for the steps below. Log every model call with `cost` (tokens as the subagent reports them).

## 1. Results first (if a bet is running)
- `import --bet <id> <results.csv>` for each new export, using per-contact rows (`contact_id, arm_sent, sent_at, metrics…`). Refuse anything with personal data. Fix the export rather than the check.
- `judge --bet <id>`. Between checkpoints this gives **"interim, no verdict"**, with counts only. Report it that way, and never name a leader.
- After a final verdict, run `belief-propose --from-verdict <id>`. **Don't apply it.** Aryaman approves by hash.

## 2. Draft this week's bets (only when there is room for a new bet)
- Launch the `bet-drafter` subagent with:
  - the active P1 finding lines;
  - the beliefs;
  - `claims.json` and `banned.json`;
  - the rule that every variant, control included, declares `claims_used`.
- Ask for at most 3 bets: hypothesis + A/B copy, with finding IDs and a belief ID. Save its output verbatim.
- Build each `bet.json` yourself. The test parameters (metric, baseline with `assumed`/`history`, MDE, weekly volume, max weeks, guardrails, lag, seed) are a human-side decision; ask Aryaman if they aren't obvious.
- Run `bet-new`, then **read back the "tests_belief" pairing**.
- Run `decidability --bet <id>`. Refused bets go to the memo with their fixes. Never `--override` on Aryaman's behalf.

## 3. The memo
- `memo --date <date> --context`. If it offers a `market_summary` slot (new market evidence this week only), launch the `memo-writer` subagent with exactly that evidence and the allowed fact keys, and save its JSON.
- Then `memo --date <date> [--prose <file>]`. If the guard rejects the prose, report the rejection. Don't edit the model's text to sneak it through. Re-ask once, or render without prose.
- **Read the rendered memo before sending it to Aryaman.** The guard proves where numbers came from, not that the right fact was used.

## 4. Wait for decisions
Approvals (`approve --hash`, `belief-apply --approve`), overrides and rejections (`reject --reason`) are Aryaman's. Repeated rejection reasons become **proposed** rules (`propose-rules`), which apply only via `apply-rule --approve <hash>`.

## 5. Finish
Run `beliefs-replay` (expect no differences). Report the memo path, the cost line (the API-equivalent total and the $4 stop), and anything refused or blocked, with the reason.
