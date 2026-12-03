# Reviewer: CP1 design (18 Nov 2026)

**Verdict: APPROVED. Go to CP2**, with 6 small changes below. This is a strong design. All CP0 answers and conditions A–D are handled and traceable (§10).

## Verified by the reviewer

- `PROTOCOL.md` SHA-256 = `7fcb390a…2919`, matching `SPLIT.lock`. The confirmatory access log is updated.
- **Expected-loss closed form (§6) is correct:**
  - E[p_A·1(p_A>p_B)] = E[p_A]·P(Beta(a_A+1,b_A) > p_B);
  - E[p_B·1(p_A>p_B)] = E[p_B]·P(p_A > Beta(a_B+1,b_B)).
- **The P(B>A) closed form** is the same one verified at CP0.
- **Sample-size cross-checks** (3% / +50% → 2,515 per arm): plausible for α = 0.05 two-sided with 80% power.
- **Pre-registration discipline** (fixed seeds, pair rule, tie rule, the metric list with the "never wrong" headline banned, amendments only): good.

## Answers to §15

1. **Planned sample** (smallest w with power ≥ 0.8; decidable if the chance of an answer is ≥ 0.6 at that w, otherwise at `max_weeks`): accepted.
2. **Guardrail three zones** (0.8 / 0.2): accepted. Measure at CP2 how often "inconclusive" blocks a SWITCH at the demo volumes, and report it.
3. **Single-look validation judge using t_cal:** accepted. t_cal is calibrated for 2 looks, so it's **conservative** for a single look. `VALIDATION.md` must say so in one sentence.
4. **Number guard:** there are holes. See change 1.
5. **t_cal written as an Amendment before the first development run:** accepted. That keeps pre-registration honest, because no outcomes have been read yet.

## Changes required (apply before or within CP2)

1. **Harden the number guard.** Digits aren't the only way to state a number or a result.
   - **(a)** Reject number words and quantity claims in model prose: one…twenty, dozen, hundred(s), thousand(s), half, twice, double(d), triple(d), tripled, percent, majority, most, minority, "x times". Keep the list in a file and test it.
   - **(b)** Direction guard. When the verdict is `KEEP_RUNNING` or `NO_RELIABLE_DIFFERENCE`, or at an interim point, reject words like winning, winner, ahead, beat(s), outperform(s|ed), better, worse, lift, leading. The only exception is inside the code-generated fake-winner panel.
   - **(c)** The model may **not** emit `<<copy>>` markers or `{{fact:...}}` keys that aren't in an allowed list for its slot. Reject both.
   - **(d)** Scope the model to **short prose slots only**: the headline sentence, the market-change summary, and one line per belief. Every numeric line and every verdict line is a code template, as in the mock.
2. **Report the A/A false-STOP rate too**, not just false-switch. Wrongly killing a good challenger also costs money. Add it to PROTOCOL §4 as **Amendment 1**, together with the t_cal amendment, before the first development run. Rehash.
3. **The fake-winner panel must compare like with like.** The demo interim look (about 1,250 sends per arm at 3% ≈ 35–40 replies per arm) isn't "this size" of the Upworthy grid (about 10 clicks at n = 1000). Either:
   - cite the validation bucket closest in **events per arm** and name the gap ("at about 10 events per arm…"); or
   - add n = 3000 back **only** for the panel citation, if the remainder rule allows it. It mostly won't.

   Never write "at this size" unless the event counts match.
4. **Personal-data column check is too broad.** The `name` substring would refuse `campaign_name` or `sequence_name` in real lemlist exports.
   - Match whole tokens on `_`/space/`-` boundaries, against an explicit deny list (email, first_name, last_name, full_name, name, phone, mobile, linkedin, linkedin_url, profile_url, address).
   - Keep the value-pattern checks as they are.
   - Add tests for both a false positive and a true positive.
5. **Make the demo seed disclosure concrete.** The memo's "How we know" fold must state the measured A/A probability that B leads at the interim look by chance (from CP2). It must also state that the demo seed was chosen, so the reader sees the base rate next to the story.
6. **Simplify the unknown-ID rule.** "Block if any" is strict. Fine, but print the first 5 offending IDs so the fix is quick. For duplicates, keep "the first send counts", with the timestamp shown.

## Thresholds (§11): reviewer recommendation to Aryaman

Confirm all as proposed. The SWITCH threshold will be calibrated at CP2 rather than assumed, which is the right order.

Proceed to CP2.
