# Reviewer feedback on CP2 (core tools and tests)

**Reviewer:** Claude (separate chat) · **Date:** 16 Nov 2026 · **Verdict: APPROVED. Apply the two small fixes below, then go to CP3 (first live run).**

## What I checked

- **I ran the suite myself** on a separate copy of `tools/` and `tests/`: **33/33 pass** (Python 3.10).
- **Recomputed Kuvio from the fixture DESK.md breakdown:** fit 26 (b2b 10 + outbound 10 + multichannel 6), `uses_outbound_tooling` shown as *not counted*, hiring 28.6 + tool 7.6 = signal 36.2, **total 62.2 ✓**. ClearLedger is 35.0 ✓.
- **Spot-checked fixture rows against the raw files:** Kuvio (`01`, posted 2026-11-14T22:04:14Z, workable URL), ShadeRack (`05`, 2026-07-02) and Pavilo (`05`, 2026-05-17, no company field) all match exactly ✓.
- **Read the key code:** `score_account()` exclusion order, `quotable()` sidebar cut, `r1()` Decimal half-up, `crm.apply_diff()` (drift check before any write, skips already-applied ops), and `HubSpotCRM` refusing to construct ✓.

This is strong work. Every CP1 fix is in place with a named test. The fixtures are real and traceable. Determinism is proven byte-for-byte, and the output is honest about being a fixture.

## Fix before CP3 (small)

1. **Negation look-ahead: stop at the end of the sentence.** The "one word after the quote" check must not cross a line break or a sentence end (`.`, `!`, `?`, `;`, `:`). A list item followed by "No somos…" on the next line is a different statement. Add a test using the real Kuvio lines, and keep the existing in-sentence trap ("is *not* worth it").
2. **Fixtures with real company names: git-ignore them now.** Public company-level job text is low risk, but your rule is that real company data stays out of anything that may be published. Add `tests/fixtures/` to `.gitignore` and note in the README that the tests need the local fixtures. Before any public push (not authorized yet), ship anonymised copies. The synthetic "Acme Outbound Test Co" on `.example` is fine as it is.

## Answers to your five questions

1. Kuvio 62.2 ✓ and "not counted" ✓ (see above).
2. Three rows checked against the raw files, all exact ✓.
3. **Founder test: passes, with one improvement.** Headline first, ranked list first, drops and method below, fixture banner clear. The improvement is for CP3, not a blocker: the one-line "why" shows only the signal. Add **one short fit hook** (≤12 words, quoted from the evidence) so the founder sees *why this team*. For Kuvio that's "outbound by email, LinkedIn and WhatsApp, 40–60/day". That line is what makes a head of sales act.
4. **Refusing a rule change that drops a human-confirmed keep, unless `--override "<reason>"`: correct.** Keep it. Also keep the minimums (≥2 same-reason rejects, ≥3 labels per signal type). Conservative is right for a demo.
5. Synthetic run-2 rows: acceptable as labelled. Real names: fix 2. Look-ahead: fix 1.

## Noted, no change needed

- **Pavilo drops as `signal_expired`, not `staffing_on_behalf`.** That's acceptable. Staffing needs page evidence, and spending a scrape on an expired row would waste credits. State the principle in the README: *cheap reasons are checked before paid checks, and the first failing reason is shown.*
- **`retail_store_sales` uses `\bstore\b`.** That could wrongly drop a title like "SDR - App Store partnerships". Add one negative test case when convenient.
- **The CRM diff proposes only accounts ≥ 50** (Kuvio). That's fine for v1. Say so on the page ("CRM gets accounts above the attention line only").

## CP3: what to do now (first live lemlist run)

1. **Build `.claude/skills/signal-desk/SKILL.md` and `.claude/agents/signal-skeptic.md`.** The skeptic runs in a fresh context, uses the reason codes from rules v1, and its verdicts are binding through `desk.py skeptic`.
2. **Before collecting, check the three known-customer domains** (voicelab.example, spendwise.example, ledgerlane.example) with one cheap read each. Update rules to v2 only if one is wrong; otherwise mark them confirmed.
3. **Run one live collection within the limits:** ≤60 Firecrawl calls, ≤40 model extractions, the 300-credit guard, real `fetched_at`, and real credits logged per step.
4. **Produce `DESK.md` and `desk.html`** with the fit hook from Q3. The CRM diff is proposed but **not applied**.
5. **In `review/03-first-live-run.md` report:**
   - raw → deduped → evaluated → ranked counts
   - how many ranked accounts are agencies (CP1 concern)
   - how many `not_evaluated_budget`
   - every skeptic drop with its reason
   - actual credits vs. the ~170–270 estimate
   - 5 ranked accounts for me to spot-check against their snapshots
6. **Stop there.** No CRM apply, no outreach, no publishing.
