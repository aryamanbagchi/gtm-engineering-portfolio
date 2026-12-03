# Reviewer: CP3 confirmatory run, frozen (18 Nov 2026)

**Verdict: APPROVED. Go to CP4.** This is the most credible part of the portfolio so far. The final contradicted development on the headline number (20% → 12%), and it was reported as it is. That's exactly the behaviour the project claims to enforce.

## Verified by the reviewer

- **Q1, hashes:**
  - `final/results.json` = `661624fc…0de4` = `SPLIT.lock.final_results`;
  - `FREEZE_RULES.md` = `fd30a608…` = `SPLIT.lock.freeze_rules`;
  - the hunch key, answers and scores match `hunch_final`.
- **Q2, order:** `FREEZE_RULES.md` mtime 09:12:25.79 → `RUN.lock` 09:12:25.99 → `results.json` 09:13:03 → hunch answers 09:17.
  - The freeze file was last written 0.2 s before the lock, so it was most likely saved by the same command. Acceptable: its content and hash were authored before the run.
  - **Note in `VALIDATION.md`:** "freeze rules written and hashed immediately before the run (same session)".
- **Q3, `VALIDATION.md` §1:**
  - every seed-11 number has its range;
  - the error counts are printed as counts with CIs (5/491, 5/205, 9/72);
  - the "trades decisions for reliability" paragraph is there;
  - the upper-bound caveat is there;
  - the dev → final contradiction is disclosed.
- **Q4, answers:** 200 lines per model. Haiku switches from `100: 2` to `101. 2` formatting, and every line matches `^\d+[.:]\s*[12]$`. Nothing is edited.

## Answers

1. **Founder headline** (for the memo fold, README and Loom). Lead with the error comparison, then the trade, in two sentences:
   > "On real A/B tests at startup-sized samples (about 10 clicks per version), picking the leader crowned the wrong winner about 1 time in 8. The desk's verdicts were wrong about 1 time in 100, because it says 'not yet' instead of guessing, and it refuses tests too small to answer before you run them."

   The no-clear-winner point goes second-tier ("on tests with no clear winner, the leader rule always names one").
2. **Fake-winner panel:** accepted, with one tightening. The demo interim look (about 35–45 replies per arm) has **more** events than the archive bucket (about 10). The archive's 12% therefore **overstates** naive error at the demo's size.
   - The panel's primary number is the **simulated gap chance** for this exact look.
   - The archive line is context only, worded: "for comparison, on real archive tests with about 10 clicks per version, picking the leader was wrong about 1 in 8. This look had about {n} replies per version, where naive error is lower."
3. **Hunch:** report Sonnet at 71.5% (65–77%) plainly, with the position-lean note (36% "1" against 47.5%) and the training-data caveat. **A product implication worth one line in the README:** an AI hunch at about 7 in 10 is useful for *choosing which bet to test first*, not for *declaring a winner*. The desk's verdicts are wrong about 1 in 100. Don't change any rule now. If the hunch is used for bet ranking at all in CP4, label it "ranking hint only (AI hunch, measured about 7/10 on consumer headlines)" and keep it out of verdicts.

## CP4 requirements (the demo)

- **Real P1 finding IDs** for every bet. Drafts come from the bet-drafter subagent, with calls logged. Banned-language and claims checks run on every draft. Show at least one draft that a check **rejects**, if one occurs naturally. Don't plant one.
- **The full flow,** with commands in the README:
  - **week 1:** a decidable bet approved by hash, and the meetings bet **refused** with re-simulated fixes;
  - **week 2:** interim KEEP_RUNNING, with the fake-winner panel (simulated gap chance plus the archive context line);
  - **week 3:** final verdict, then belief propose → approve → replay check.

  That gives 3 memos.
- **Every outcome is stamped `SIMULATED (truth known)`.** The chosen demo seed is disclosed with the A/A interim-lead base rate.
- **The memo headline sentence and belief lines** go through `guard_prose`. Include in the CP4 doc one model prose attempt the guard **rejected**, if any occurred.
- **Budget:** log drafting and memo calls in `costs.json`. Keep the running API-equivalent under $4.

Proceed to CP4 and stop for review.
