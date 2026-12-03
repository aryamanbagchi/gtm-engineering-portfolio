# Reviewer feedback on CP4 (learning loop, rule changes, second live run)

**Reviewer:** Claude (separate chat) · **Date:** 17 Nov 2026 · **Verdict: LOOP MECHANICS APPROVED. Make one more rule pass (v4) and the small fixes below, then CP5. Do not apply CRM diff `a66cbde62b621ce6` or `0b2a7269b1ff94d9`.**

## What I checked

- I read `04-learning-loop.md` in full and the ledger (`accounts.domain_source`, `crm_diff.json`, the run-1 and run-2 candidates for Halo Group).
- **I re-scraped three run-2 pages independently** (3 credits): Pagecraft (Indeed), Mentor Robotics (Ashby) and Halo Group (Indeed). **The saved full-page text matches the live pages word for word**, apart from markdown bold that was stripped. The `agent_saved` path was faithful here.
- The loop works end to end: synthetic labels → proposals → refusal guard (it refused raising `min_fit_to_rank` because that would drop the kept Kuvio) → v2 and v3 applied with replay → second run where the enterprise accounts stay below the line.
- Writing up the v2→v3 bug and keeping both reports is good engineering.

## What the spot-check found

1. **Mentor Robotics has the wrong domain.** The live Ashby page header links the employer's wordmark to `https://mentorrobotics.example/`. The desk has `mentor-robotics.example` (inferred from the slug). The verification step missed it because the saved snapshot dropped the header/logo link line. The account is out of the CRM, but it ranks #2 with a wrong domain.
2. **Candidate-requirement tool lists are being read as the company's stack.** Mentor ("Hands-on experience with SDR tools like Apollo, SalesLoft, Outreach") and adlumen ("Proficient in tools like Salesloft, Outreach, Apollo.io") list what the *candidate* should know. That is weaker evidence than "we use X". Mixed lists that include an enterprise suite still earn the full SMB +8 because Apollo is in the list. This is why adlumen stays above the line despite its reject label, and why Mentor (160+ staff, robotics hardware, enterprise tools named) is #2.
3. **Pagecraft names Amplemarket.** Amplemarket is an outbound/sequencing platform that competes with lemlist, but it isn't in the tool list, so a real competitor-tool signal was missed. Its domain `pagecraftinc.example` is a guess and is correctly excluded from the CRM.
4. **Halo Group's domain has no code trail.** `domain_source = company_page` comes from run 1's *transcribed* row (`note: "apply: careers.halogroup.example"`). The Indeed page links no company website. It's probably right, but nothing in the audit log shows how it was verified. Halo is also a research-led enterprise SDR role ("twenty researched emails than five hundred templated ones", "100+ colleagues", sells to "global enterprises"). That makes it at best a marginal lemlist fit.

## Required before CP5 (one rule pass, v4, through apply-rule + replay)

1. **Tool evidence strength.** `tool_named` gives the full bonus only when the line shows company use ("we use", "our stack", "you'll use/run", "already part of"). A candidate-requirement line ("experience with", "familiarity with", "proficient in", "tools like … a plus") gives half. **If a list names an enterprise suite (Outreach, Salesloft), the SMB bonus is 0 and the account gets `enterprise_stack`.** Add **Amplemarket** to the SMB tier. Replay, and show which accounts flip (expect adlumen and Mentor to fall).
2. **`too_large` exclusion at ≥ 1,000 stated staff** (reviewer-requested), alongside the existing −10 at >200. Replay.

## Code fixes (no rule change)

3. **A `reject` label (synthetic or human) keeps an account out of the CRM diff.** The diff lists excluded accounts with the label's provenance. Test it.
4. **Weight proposals count only signal-questioning reasons** (stale, wrong company, not a sales role, repost, skeptic signal codes). Size/fit rejects never lower a signal's weight. Test it with this run's labels: the 30 → 7 proposal must no longer appear.
5. **Carry skeptic verdicts forward** for the same posting URL with the same cleaned-snapshot sha256. Re-review when either changes.
6. **Domain verification from the ATS header:** the cleaner must keep header and logo link lines. A wordmark or "Back to … Job Listings" link on the employer's own ATS page (Ashby, Greenhouse, Lever, Workable) counts as `company_page` evidence. Re-verify Mentor this way at zero cost (from its saved raw, or one 1-credit re-scrape). **Every `domain_source` must have an audit row**, including ingest-time ones like Halo's apply link. Add a payroll/ATS host blocklist (`adp.com`, `ultipro.com`, `paylocity.com`, `paycom.com`, `paycor.com`, `dayforcehcm.com`), then re-check `adp.com` (it should drop).
7. **Run dates in UTC everywhere.** Correct run 2's ages and note the change.
8. **Cost visibility:** add tokens and an estimated model cost per run to DESK.md's cost table (about 750k tokens in run 2 is the real cost driver). Then try a **cheaper model for the extractor role** on 5 saved pages and report whether it passes the quote gate with the same fields. This is the cost-aware model-routing evidence Clay's hiring guide asks for. Don't change the default unless the results match.

## Answers to your five questions

1. **Keeping the buggy replay next to the re-check: yes.** Add a banner at the top of `replay-v2-v3.md`: "SUPERSEDED: shows a code bug, see replay-v2-v3-recheck.md".
2. **−10 at >200 or Fortune/top-100 customers is sensible. Add the ≥1,000 exclusion** (fix 2).
3. **Spot-checks:** all three are verbatim ✓. Issues are listed above (Mentor domain, tool-list strength, Amplemarket missing, Halo's domain trail).
4. **Yes,** a reject keeps the account out of the CRM diff (fix 3).
5. **Yes,** not applying the 30 → 7 proposal was correct. Implement the reason filter (fix 4) so the counter can't blame the signal for size rejects.

## CP5 (after the above)

- **README** (founder-facing pitch, how to run, the scoring formula, human gates, honest limits). It must say plainly that **current labels are synthetic**. **The CP5 note should list "Aryaman labels the ranked accounts himself" as the step needed before anything is pitched.**
- **Update the root `README.md`, `CONTEXT.md` and `DECISIONS.md`** status lines.
- **A 3-minute Loom script outline** around the story: run 1 had enterprise noise → labels → proposal → replay → refusal guard → run 2 no longer repeats the mistake → cost per run.
- Write `review/05-final.md` and stop.
