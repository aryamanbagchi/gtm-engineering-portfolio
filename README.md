# GTM Engineering Portfolio: Aryaman Bagchi

Contact: [github.com/aryamanbagchi](https://github.com/aryamanbagchi)

**Agentic GTM tools that use a model only where it helps and use code everywhere else. Code checks every quote, rule and verdict, and nothing reaches a CRM or an inbox without a human approving it first.**

**The loop:**
1. **P1, customer evidence:** what buyers actually say, compared with what the website claims.
2. **P2, accounts to work:** which companies show public buying signals this week, and which P1 angle fits each one.
3. **P3, bets to test:** one decidable experiment a week built from P1's findings, judged by a pre-registered rule.

| Project | What it does | Real evidence behind it | Simulated or synthetic | Tests | Run the tests |
|---|---|---|---|---|---|
| [P1 Customer Intelligence (Claude Code)](projects/01-customer-intelligence-by-claude/) | Website → one-page founder brief. Every quote is checked by code and a separate skeptic reviews every finding | Public reviews, forums and pages for lemlist. Its findings feed P2 and P3. The per-company briefs are not published | Nothing in a run. The skeptic is a model, not a person | 24 | `cd projects/01-customer-intelligence-by-claude && python3 -m unittest discover -s tests` |
| [P1, second toolchain, same idea (Codex)](projects/01-customer-intelligence-by-codex/) | Same capability built with Codex: a browser app plus a Codex skill with company memory | Public n8n excerpts (forum handles replaced with placeholders) | The Northstar learning demo and the 5-case review evaluation are synthetic | 35 (8 stdlib; 27 need `pip install -r requirements.txt`) | `cd projects/01-customer-intelligence-by-codex && python3 -m unittest discover -s tests -p 'test_native_memory.py'` |
| [P2 Signal-to-Pipeline Desk](projects/02-buying-signals/) | Public job posts and funding → ranked accounts with score breakdowns, verbatim hooks and an approval-gated CRM diff | 3 live runs for lemlist (16–20 Nov 2026); latest run (20 Nov): 102 companies found, 59 checked. 8 human labels from one reviewer | Earlier rule changes rest on role-played labels. Run companies in the fixtures and review notes are anonymised | 168 (4 golden tests need private run data and skip on a clone) | `cd projects/02-buying-signals && python3 -m unittest discover -s tests` |
| [P3 Growth Bet Desk](projects/03-growth-bet-desk/) | Refuses bets that can't give an answer, splits contacts fairly and judges at locked checkpoints | One frozen, pre-registered validation on the Upworthy archive (real A/B tests of consumer news headlines, not B2B email; CC BY 4.0) | **SIMULATED:** the 3-week lemlist demo's outcomes, scripted approvals and calendar (memos dated 23 Nov to 15 Dec 2026) | 70 | `cd projects/03-growth-bet-desk && python3 -m unittest discover -s tests` |

## Honest limits

- No live campaign, sent message or CRM write has happened. There are no revenue, pipeline, reply-rate or lift figures, because none exist.
- P2's labels are thin: one reviewer, one target company. Its weights and thresholds are judgement calls, not fitted to outcomes.
- P3 was validated on 2013–15 consumer headline clicks, not B2B email replies. Its lemlist demo outcomes are **SIMULATED**.
- Quote checks prove a quote is real and in context. They don't prove the interpretation is right, and the model reviewers share model biases.
- P2's and P3's checkpoints were reviewed by a separate Claude chat (trail in their `review/` folders; P1's checks are in its tests and `docs/`). No independent human expert has reviewed the work.

## Run all tests

Python 3.10+, standard library only (P1 Codex's 27 app tests also need its `requirements.txt`):

```sh
for p in projects/01-customer-intelligence-by-claude projects/02-buying-signals projects/03-growth-bet-desk; do (cd "$p" && python3 -m unittest discover -s tests); done
(cd projects/01-customer-intelligence-by-codex && python3 -m unittest discover -s tests -p 'test_native_memory.py')
```

**No affiliation:** this is independent work. lemlist, n8n and every other company named here are used only as public demo targets; none of them is affiliated with this work or has sponsored or endorsed it.

MIT licence for my code; third-party data and credits are in [NOTICE.md](NOTICE.md).
