# Loom outline: Growth Bet Desk (2 minutes)

**0:00–0:20: open on memo 3** (`review/04-demo-memos/2026-12-15-memo.html`, scrolled to the verdict block)
- Show the line:
  > "Both looks (replies): Interim: B ahead 45–34 · Final: B ahead 93–80 · no reliable difference at either look." (SIMULATED; truth: no difference)
- Say: "B looked ahead twice. It wasn't better. The desk never crowned it. A team reading the raw counts would have been tempted to switch at week 2."

**0:20–0:45: why you should believe the desk** (`validation/VALIDATION.md`, the founder headline)
- "I measured the rule on the Upworthy archive's confirmatory split: 17,806 real A/B tests, 1,333 of which had a clear winner at startup-sized samples. It was pre-registered, run once and frozen."
- "At startup-sized samples, picking the leader was wrong about 1 time in 8. The desk's verdicts were wrong about 1 in 100, because it says 'not yet' instead of guessing."
- Show the per-100 picture: 88/12/0 against 36/0.4/63. "It trades decisions for reliability."

**0:45–1:10: the refusal** (memo 1)
- "Here's a bet the desk refused before any email went out: meetings booked is too rare at this volume. There was a 32% chance of ever getting an answer."
- Show the re-simulated fixes: measure replies (99%), make it bolder (+100% needed), or run for 27 weeks.

**1:10–1:35: beliefs change only when the evidence earns it** (memo 3 → terminal)
- "The verdict proposes moving 'predictable bill beats database size' to *unresolved*, within this test's scope. Nothing changes until I approve the hash."
- Run `belief-apply … --approve <hash>`, then `beliefs-replay` → no differences.

**1:35–1:50: where AI is, and isn't**
- "The model drafts bets from real customer research. Code judges. I measured AI hunches: Sonnet picked the winning headline 71% of the time on 200 consumer headline pairs. That makes it a ranking hint, not a verdict."

**1:50–2:00: honest limits, in one breath**
- "The demo outcomes are simulated with a known truth, the archive is 2013–15 consumer media, the seed was chosen and disclosed, approvals were scripted, and nothing was sent. Code and review trail are in the repo."
