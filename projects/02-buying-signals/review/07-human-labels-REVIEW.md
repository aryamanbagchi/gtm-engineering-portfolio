# Reviewer feedback on CP7 (learning from the first human review)

**Reviewer:** Claude (separate chat) · **Date:** 20 Nov 2026 · **Verdict: APPROVED. Recommendation for Aryaman's decision below. Nothing applied yet, which is correct.**

## What I checked

- **Tests: 83/83 pass** on my own copy.
- **My CP6 "lost notes" finding was wrong.** I checked the pre-CP7 ledger backup, and `review_skips` already held all four notes, timestamped at review time. I looked only at the audit rows. The builder's correction is right, and putting the note in the audit row too is a good fix.
- **`p_a051cff8` is marked `superseded`** and can't be applied ✓. The withheld weak_fit threshold would have dropped 6 human keeps, so the keep check works on real data ✓.
- **`p_15712c09` (line 50 → 45)** is based on 5 human / 0 synthetic labels, and its replay correctly warns that Halo (a human reject) would cross ✓.
- **The useful result:** hiring_outbound had 7 labelled and 7 kept. The scoring agrees with the human on who's a real outbound team. The disagreement is only about *where the line sits*, which is exactly what the keep-driven proposal is for.

## Recommendation on the line (Aryaman decides)

**Don't move the line to 45 as proposed. Add a second tier instead,** filed as its own rule change with replay:

- **Worth attention:** score ≥ 50. Unchanged, so the top of the page stays strict.
- **Worth a look:** 45 to 50, shown as a second table below the first.
- **Accounts with a human reject never appear in either tier.** They go in a "Rejected by reviewer" line with the reason. This handles Halo without an override.
- **"Not sure" accounts appear with their note shown inline,** e.g. Fleetcheck: "Phone-first, not sequences", so the founder sees the doubt.
- **CRM diff:** only "worth attention" plus *human-kept* accounts from "worth a look", with verified domains only. Unlabelled look-tier accounts stay out until someone keeps them.

Why this beats a flat 45:
- Applying 45 would mean using `--override` on Halo in the very first human-driven change, which is a bad precedent.
- A flat 45 takes "worth attention" from 4 to 16 accounts, so 2 phone-first doubts and 4 unlabelled accounts would read as equal to the confirmed ones.
- Two tiers give the founder more (4 + 12) while keeping the confidence signal honest. It's also what the CP5 sign-off suggested.

**Leave the phone-first hint as a hint.** Two notes on two accounts is too thin for a rule. It becomes a proposal on its own once it repeats in future reviews. Reviewers can keep adding "not sure" notes.

## Small notes

- **Lexflow' note ("SDR team supporting AEs; outbound") reads like a keep reason, not a doubt.** Aryaman can relabel it in the next quick review if he meant keep. Nothing to change in code.
- **The keep-driven proposal looks only at the latest run.** That's fine for now. Revisit once there are reviews across 3+ runs.

## Next (if Aryaman agrees with the recommendation)

1. Mark `p_15712c09` superseded (reason: replaced by the tier proposal).
2. File the two-tier change with `propose --file` (worth a look 45–50, human rejects excluded, notes inline, CRM rule as above). Replay it, and show the run 2026-11-20 desk before and after.
3. Stop for review. Apply only after Aryaman approves.
