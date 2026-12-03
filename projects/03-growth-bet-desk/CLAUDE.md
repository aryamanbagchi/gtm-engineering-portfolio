# Growth Bet Desk

Every week the desk turns real market evidence (Project 1 finding IDs) into one decidable marketing bet. It refuses bets that can't give an answer, splits contacts fairly by hash, judges results only at locked checkpoints with a pre-registered rule in code, changes scoped beliefs only through an approved verdict, and renders a one-screen Monday memo, `memos/<date>/MEMO.md` + `memo.html`.

## Who the output is for

A founder who should be able to forward the memo as the growth-meeting agenda: "what we learned, what we believe now, the one bet to approve". The statistics go behind the "How we know" fold.

## Hard rules

- **The tool is the gate.** Store, judge and render only through `python3 tools/betdesk.py --target <slug> …`. Never hand-edit the ledger, `beliefs/`, `rules/`, `bets/<id>/bet.json` after `bet-new`, `LOCK`, `verdicts/` or `memos/`. Belief and rule files are append-only and hash-checked.
- **Code judges; the model only drafts.** The model may:
  - (a) draft bets (hypothesis + A/B copy) from given P1 finding IDs. Every variant, control included, declares `claims_used` from `claims.json`;
  - (b) write the memo's `market_summary`, only in a week with new market evidence;
  - (c) be the measured subject of the hunch study.

  It never writes verdicts, statuses, headlines, belief statements or numbers. Memo numbers are `{{fact:key}}` placeholders resolved from `facts.json`, and the guard rejects digits, number words, win/lose words without a final SWITCH/STOP, unknown or disallowed keys, markers, and any slot other than `market_summary`.
- **No invented results.** Every outcome is either measured on the real Upworthy archive, produced by the simulator and stamped `SIMULATED (truth known)`, or unknown. No made-up reply rates, lifts or pipeline.
- **No personal data.** Contacts are opaque IDs. `assign` and `import` refuse email, name, phone and profile columns or values.
- **Locks and checkpoints:** approval is by spec hash, after `decidability`. A bet below a 60% chance of an answer needs `--override "<reason>"`, which is audited. Nothing is imported into an unlocked bet. Verdicts come only at locked checkpoints; between them, counts only, never "B is winning".
- **Beliefs:** they change only from a judged verdict (SWITCH → supported, STOP_B → contradicted, NO_RELIABLE_DIFFERENCE → unresolved), never wider than the bet's scope, and only via `belief-propose` → `belief-apply --approve <hash>`. Run `beliefs-replay` after any change.
- **Validation discipline:** `PROTOCOL.md` is hashed into `validation/SPLIT.lock`; changes are appended as dated amendments only. The confirmatory split ran **once** (`final/RUN.lock`), with frozen results. A bug found later is reported alongside the frozen result, never instead of it (`FREEZE_RULES.md`).
- **External actions:** no emails, posts, CRM writes or published pages. The desk only drafts. Approvals, overrides and rule changes are Aryaman's decisions. In the demo they're scripted and labelled.
- **Budget:** no API keys and no paid calls. Models run as Claude Code subagents on Aryaman's plan. Log every call with `cost --step --model --tokens [--overhead-tokens]`. The API-equivalent total covers the whole project; at $4, stop and tell Aryaman. Firecrawl: 0 credits by default.
- **Never delete files.** Superseded workspaces go to `workspace/_superseded/`. Projects 1 and 2 are read-only; reused helpers are marked in `betdesk.py`.

## Layout

```
tools/betdesk.py   the gate          tools/stats.py      pure math + the decision rule
tools/simulate.py  SIMULATED data    tools/upworthy.py   validation harness (PROTOCOL-hash gated)
seeds/<slug>/      beliefs.json, claims.json (with sources), banned.json
workspace/<slug>/  ledger.sqlite3, beliefs/vN.json, rules/vN.json, bets/<id>/, memos/<date>/, proposals/ (git-ignored)
validation/        PROTOCOL.md, SPLIT.lock, calibration.json, FREEZE_RULES.md, final/, hunch/, VALIDATION.md
demo/run_demo.sh   the reproducible SIMULATED lemlist demo
```

## Commands

```
betdesk.py --target lemlist init --p1-memory <P1 MEMORY.md> --beliefs seeds/lemlist/beliefs.json --claims … --banned …
betdesk.py --target lemlist bet-new <bet.json>            # prints the belief it tests: check the link before approving
betdesk.py --target lemlist decidability --bet <id>       # refused below 0.6, with re-simulated fixes
betdesk.py --target lemlist approve --bet <id> --hash <spec sha> [--override "<reason>"]
betdesk.py --target lemlist assign --bet <id> --contacts <csv>
betdesk.py --target lemlist import --bet <id> <results.csv> [--mapping generic] [--aggregate]
betdesk.py --target lemlist status --bet <id> | judge --bet <id>
betdesk.py --target lemlist belief-propose --from-verdict <id> | belief-apply <proposal.json> --approve <h> | beliefs-replay | beliefs
betdesk.py --target lemlist reject --bet <id> --reason <code> [--note] | propose-rules | apply-rule <p> --approve <h>
betdesk.py --target lemlist memo --date <YYYY-MM-DD> [--context] [--prose <file>]
betdesk.py --target lemlist cost --step "<what>" --model claude-<model> --tokens <n> [--overhead-tokens <o>]
python3 tools/upworthy.py check
python3 -m unittest discover -s tests -v
```

Every failure prints `problems`. Fix the cause; never weaken a check to pass it.
