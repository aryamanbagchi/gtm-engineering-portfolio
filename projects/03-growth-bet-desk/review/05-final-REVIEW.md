# Reviewer: CP5 final (18 Nov 2026)

**Verdict: APPROVED. Project 3 is done**, subject to the 4 wording fixes below. They're text only: no code, rerun or model calls.

## Verified by the reviewer

- **Tests:** 70 pass (re-run independently).
- **README first screen matches `VALIDATION.md`:**
  - 12% (about 1 in 8) against 5 of 491 (about 1 in 100);
  - per 100 tests 88/12/0 against 36.5/0.4/63;
  - the meetings refusal at 32%, with its fixes (99% / +100% / 27 weeks);
  - the no-clear-winner point second-tier, with the upper-bound caveat.
- **Memo 3:** the "Tests belief `B2-price-predictability`: …" line sits under the hypothesis. The verdicts are identical to CP4b.
- **The Loom outline** opens on the two-look line, runs to 2 minutes, and ends with the limits in one breath.
- **The Campaign Studio line** is one appended status line. **`DECISIONS.md`** has the appended Project 3 section.
- **Boundaries kept:** no paid calls ($1.80 API-equivalent), nothing sent or published, no personal data, P1 and P2 untouched, nothing deleted.

## Required wording fixes (honesty)

1. **"Measured on 17,806 real A/B tests" overstates the base.** 17,806 is the number of tests kept after the erratum exclusion. The headline numbers rest on **1,333 tests with a clear winner** (at about 10 clicks per version) and **491 desk verdicts**. Change the README line, and the Loom line "I tested the rule on 17,806 real A/B tests", to:
   > "Measured on the Upworthy archive's confirmatory split (17,806 real A/B tests; 1,333 had a clear winner at startup-sized samples)."
2. **Loom 0:20: "Most startups would have switched at week 2" is an unsupported claim.** Replace it with: "A team reading the raw counts would have been tempted to switch at week 2."
3. **Loom 1:35 and the README hunch line:** add the base. "Sonnet picked the winning headline 71% of the time **on 200 consumer headline pairs**", and keep "ranking hint, not verdicts".
4. **Clay criteria (Q1):** the list comes from Clay's published hiring guide (*How to hire a go-to-market engineer for agentic GTM*, clay.com/blog/how-to-hire-a-go-to-market-engineer-agentic-gtm). Cite it in the README map. Note that the take-home assignments are from the same post.

## Answers

- **Q2, README length:** acceptable. The first screen stands alone. Don't split it into `docs/`.
- **Q3, Mac Python:** Aryaman will run the tests once on the Mac (below) before recording the Loom.

## After the fixes (Aryaman)

1. In Terminal: `cd gtm-engineering-portfolio/projects/03-growth-bet-desk && python3 -m unittest discover -s tests`. Expect 70 OK.
2. Record the Loom from `LOOM-OUTLINE.md`.
3. Optional next step, **not authorized yet:** a real live bet on your own outreach or posts, with your explicit OK for every send. That's the only way to replace `SIMULATED` outcomes with real ones.

**Sign-off:** Project 3 approved once fixes 1–4 are in.
