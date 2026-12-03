# Reviewer: CP2 core, tests and A/A calibration (18 Nov 2026)

**Verdict: APPROVED. Go to CP3**, after **Amendment 2** (change 1 below) is written and hashed, before the first development run. Strong work: the calibration was run and reported honestly (0.95 failed at 7.8%, so it was tightened to 0.97), and the number guard caught the builder's own headings.

## Verified by the reviewer (independently, in the sandbox shell)

- `python3 -m unittest discover -s tests`: **59 tests OK** (24 s) on Python 3.10.
- `prob_b_beats_a`: the symmetric swap (sum over the smaller alpha) is valid.
- `expected_loss`: the closed form plus the identity `loss_A = loss_B + E[pB] − E[pA]` is correct.
- **Q1:** `guardrail_state` and `decide_lazy` are logically equivalent to the full rule, given tol ≥ 0. The pre-screen is valid because P(diff > tol) ≤ P(diff > 0). `decide_lazy` skips the integrity and lag checks, which is fine because it's only used in simulation.
- **Q2:** `simulate.calibrate()` matches Amendment 1: 3 sizes, the ladder, per-cell seeds, primary metric only, every rate kept.
- **Q4:** `upworthy.fake_winner()` matches PROTOCOL §2:
  - without-replacement hypergeometric sample per arm, seeded per (seed, test, n, arm);
  - truth from the remainder only;
  - tie coin counted as a pick;
  - eligibility requires a remainder of at least 1,500.
- **Q3:** all three model prose slots go through `guard_prose()`. Bet text is wrapped by code in `<<spec>>` blocks, and `<<` is neutralized.

## Answers to the builder's questions

- **Q5, false STOP at 5.0%:** no amendment needed. It sits within Monte Carlo error (check that its Wilson CI includes 5%). It's reported, and `p_stop` was never registered against 5%. Keep `p_stop = 0.03`, and state it in the README next to the false-switch figure.
- **Q2, decidability runtime of about 29 s:** fine.
- **Q3, "verdict(s)":** fix at CP4.

## Changes required

1. **Amendment 2 (before the first development run): the headline's denominators don't match.** The protocol headline says "the desk spoke on **Z%** of tests and was wrong **Y%** of those". But `run_study` fills Z from `judge_decision_rate_all` (every eligible pair) and Y from decisive pairs only. "Of those" is therefore false. Amend the headline to two sentences with matching sets:
   > "On tests where the true winner is known (about {e} clicks per arm), naive picking was wrong {X}%. The desk gave a verdict on {Z_dec}% of those and was wrong {Y}% of its verdicts. On tests with no clear winner, the desk still declared one {U}% of the time; the naive rule always does."

   Use `judge_decision_rate_decisive` for Z_dec and `false_winner_judge_no_clear` for U. Update `res["fake_winner"]["primary"]` to carry these. Rehash into `SPLIT.lock`. This is allowed because no study outcome has been read.

2. **The fake-winner panel quotes the wrong base rate.** The fixture shows "**A** looked ahead 19 to 12", then cites "under no true difference, **B** is ahead…". Replace it with a measured, gap-specific base rate: simulate A/A at this bet's interim size and report **P(|lead| ≥ the observed gap) under no true difference**. For example: "A lead this big or bigger happens by chance in X% of identical tests." Compute it in code (seeded, `SIMULATED`), and add it to `facts.json` with its source. This is the most persuasive line in the memo, so it must be exact.

3. **Verdict lines must be impossible to misread.**
   - "Chance B is actually worse: 90%" during `KEEP_RUNNING` invites a founder to stop B on their own. Append "(the rule needs {{fact:rule_p_stop_pct}} worse-chance to stop B, or {{fact:rule_p_switch_pct}} better-chance to switch)".
   - "Expected cost of being wrong: 12.10 replies per 1,000" doesn't say which choice. Make it "If you switched to B now, expected loss: about {{fact}} replies per 1,000 contacts". Round to 1 decimal place.

4. **Validate guardrail tolerances at `bet-new`** (> 0 and < 1). The pre-screen silently assumes tol ≥ 0, and the `ValueError` is only raised on the quadrature path. Add a test.

5. **README note at CP5:** the calibration excludes guardrails (conservative, as registered), and the with-guardrails A/A at the demo schedule is 4.5% switch / 5.0% stop.

Proceed to CP3: development runs on exploratory, then the hunch development batch (≤ 50 pairs per model). **Stop before the single confirmatory run** and show me the development results first.
