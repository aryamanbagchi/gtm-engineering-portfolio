# acme growth desk · week of 2026-12-28

**This week: 1 verdict, 0 belief changes, 0 bets ready for your approval.**

## What changed in the market
First memo: 6 active `P1` findings recorded as the starting point.

## Last bet's verdict

## Verdict: KEEP_RUNNING (checkpoint 1 of 2) · `SIMULATED (truth known)`

**Predictable bill beats database size.**

- Keep running: not enough evidence yet. No winner is declared.
- Chance B is actually worse: 90% (the rule needs 97% worse-chance to stop B, or 97% better-chance to switch)
- If you switched to B now, expected loss: about 12.1 replies per 1,000 contacts
- Sample at this checkpoint: 600 per arm
- Chance of an answer by the final checkpoint: 49%

> **Caught a fake winner.** A looked ahead, 19 replies to 12 for B. The desk said: Keep running: not enough evidence yet.
> A lead this big or bigger happens by chance in 27% of identical tests with no true difference (`SIMULATED`).
> For comparison, on real archive tests with about 10 clicks per version, picking the leader was wrong about 1 in 8. This look had about 16 replies per version, where naive error is lower.

## What we believe now

| Belief | Scope | Status | Changed |
|---|---|---|---|
| Small outbound teams respond more to adaptive multichannel sequences than to database size as the lead message. | b2b_saas_2_20_reps · cold_email · 2026-12..2027-01 | **hypothesis** | — |
| Small outbound teams respond more to a predictable-bill message than to a database-size message. | b2b_saas_2_20_reps · cold_email · 2026-12..2027-01 | **hypothesis** | — |
| Offering a named human expert raises engagement from small teams compared with the current self-serve message. | b2b_saas_2_20_reps · cold_email · 2026-12..2027-01 | **hypothesis** | — |
| Founders respond more to a guided first campaign than to a feature list. | founders_solo · cold_email · 2026-12..2027-01 | **hypothesis** | — |
| Teams comparing with Instantly respond to a no-lock-in message (only once domain ownership is confirmed). | instantly_comparers · cold_email · 2026-12..2027-01 | **hypothesis** | — |
| Reliability worries reduce response to automation-heavy messages. | b2b_saas_2_20_reps · cold_email · 2026-12..2027-01 | **hypothesis** | — |

## This week's bet (needs your approval)
No bet drafted this week.

<details><summary>How we know</summary>

- **Statistics:** `Beta(1,1)` prior per arm; the chance B is better is computed in closed form; expected loss in closed form.
- **Rule calibration:** with two looks, the false-switch rate under no true difference is 4.9% and the false-stop rate is 5.0% (`SIMULATED`, validation/calibration.json).
- **Integrity (verdict fixture-bet):** SRM p 1.00 · contamination 0.0% · duplicates 0 · unknown IDs 0 · 90% interval of B minus A: -2.72 pp to +0.36 pp
- **Archive validation (real data):** on real A/B tests at startup-sized samples (about 10 clicks per version), picking the leader crowned the wrong winner about 1 time in 8. The desk's verdicts were wrong about 1 time in 98, because it says "not yet" instead of guessing, and it refuses tests too small to answer before you run them. On tests with no clear winner, the leader rule always names one. (Upworthy archive, US consumer media `2013–15`; frozen run, see validation/VALIDATION.md.)
- **AI hunch:** ranking hint only (measured about 7 in 10 on consumer headlines); never used in a verdict.
- **Run cost:** 0 model tokens ≈ $0.00 API-equivalent (no charge: Claude Code subagents).
- **Honest limits:** outcomes are SIMULATED; the archive is US consumer media from `2013–15`; no live test; one reviewer.
</details>
