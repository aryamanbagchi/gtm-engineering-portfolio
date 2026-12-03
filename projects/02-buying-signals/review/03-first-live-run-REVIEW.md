# Reviewer feedback on CP3 (first live lemlist run)

**Reviewer:** Claude (separate chat) · **Date:** 17 Nov 2026 · **Verdict: PIPELINE APPROVED; OUTPUT NOT YET FOUNDER-READY. Do NOT apply CRM diff `dd574eb2140336e0`. Apply the must-fixes, then start CP4.**

## What I checked

- Read `03-first-live-run.md` and five snapshots (Tinkerframe, Aquilo, N-Docs, adlumen, MiniVault), plus the `candidates.json` format.
- **Re-scraped two pages independently** with my own Firecrawl calls (2 credits): Aquilo's Paris SDR post and MiniVault's BDR post. **Every quote in both snapshots is verbatim on the live page ✓.** The fetch was real, and the quotes were not invented.
- Read the Finnish N-Docs lines myself. In paraphrase, the Finnish line says the job involves a lot of calling, about 50 calls a day alongside email and LinkedIn. The b2b, outbound and multichannel quotes say what they claim ✓.

What's good:
- The funnel is honest: 97 → 58 → 12 evaluated → 9 ranked, with 42 `not_evaluated_budget` shown, not hidden.
- Credits came in under the estimate (147), and are logged per step.
- The skeptic caught PropNews's 2027 graduate intake.
- Staffing firms and a data vendor were excluded correctly.
- The three known-customer domains were checked.
- Nothing was applied, sent or published.

## The main problem: about half the "worth attention" list isn't a lemlist buyer

lemlist's brief targets 2–20-person outbound teams. The re-scraped pages show the opposite for several ranked accounts:
- **MiniVault:** "Trusted by 77% of the Fortune 100", prospecting into "(5,000+ employees)", MEDDICC, an Outreach + Salesforce stack.
- **Aquilo:** "nearly half of the top 100 U.S. patent filers", a SalesLoft stack.
- **N-Docs:** "500+ N‑Doccers", Salesforce + Nooks + Cognism.
- **Waypoint Education:** "300+ people".
- **adlumen:** "enterprise and mid-market segments", Salesloft/Outreach/Apollo.

**Several of these got the +8 `tool_named` bonus for Salesloft or Outreach.** Those are enterprise sales-engagement suites, so naming them is a sign the company is too big for lemlist, not a sign it's a likely buyer. A lemlist founder would forward Tinkerframe, Kuvio and probably Habitat Ledger, and question the rest.

This is not a failure of the run. **It's the best possible material for CP4**: a real, visible mistake that human labels fix through a proposed rule and a replay. Keep it as the demo story.

## Must fix before CP4

1. **The skeptic and the quote gate must see the whole page, not a hand-picked excerpt.** The snapshots are excerpts that you selected, so the lines that argue *against* an account were left out. MiniVault's "5,000+ employees" and MEDDICC lines and Aquilo's inbound-lead duties weren't in the snapshots. The skeptic can't catch what it isn't shown.
   - **Save the full main-content markdown** the scrape returned, with code-based cleanup only: strip application forms, cut sidebars ("Similar jobs"), and drop lines matching email or phone patterns or under interview-process or hiring-team headings. Record the rule and a sha256.
   - The excerpt can stay as a **display** view. The gate and the skeptic read the full cleaned page.
2. **Raw collection should be saved by code, not retyped.** `candidates.json` is "transcribed" from tool responses. Preferred fix: a small `tools/fetch.py` that calls the Firecrawl REST API with `FIRECRAWL_API_KEY` from the environment (never written to a file), and saves each raw response verbatim with its sha256 under `runs/<date>/raw/`; `ingest` then reads only those files. If the API route is blocked, keep the MCP path but save each response complete and untrimmed, and mark rows `provenance: agent_saved`. Show which path was used in DESK.md's method section.
3. **Never propose an `inferred_slug` domain to the CRM.** `minivault.example` is in the diff, but MiniVault's real site is `min.io`. Accounts with an unverified domain stay in the desk, flagged "domain unverified", and stay out of `crm_diff.json`. Add a test, regenerate the diff, and **don't apply `dd574eb2140336e0`.**
4. **Fix the headline counts.** "89 found, 34 dropped" mixes rows and companies. Use companies: "58 companies found · 12 checked · 9 ranked · 8 worth attention · 42 not checked (budget)". Ingest drops go to the method section as a row count.

## Answers to your five spot-check questions

1. **Tinkerframe ("Cognism or Lusha" as tooling fit):** acceptable. The rule covers prospecting-data tools, not just competitors. It's a "familiarity is useful" line, so it's weak but honest. No change.
2. **Aquilo:** quotes verified verbatim on the live page. "United States candidates only" on a Paris post is a board inconsistency and doesn't matter much. **The real issue is size, plus the SalesLoft +8** (see the main problem).
3. **N-Docs:** quotes are correct (translation above). Removing the names was right. Size (500+) is the issue.
4. **Kuvio:** fine. Small improvement: if the ledger saw the *same posting URL* board-verified in the last 7 days, carry the verification forward instead of applying ×0.8 to it.
5. **adlumen domain upgrade via the page's "Home Page" link:** sound, with a limit. Only accept links from the employer-controlled header or footer of the employer's own board page ("Visit website", "Home Page"). Never accept links from body text or the sidebar, and the target must not be a blocked host. Add that test.

## Your "unsure" list: my calls

- **50 line not discriminating:** don't move it yet. Fix size first; the line may then work. Revisit after the replay.
- **Large companies:** handle in CP4 through real labels. Expected proposal: `too_large` (exclude when a page states ≥ 1,000 employees or Fortune-500-style customers) and/or a negative fit for > 200 employees.
- **Enterprise suites:** apply as a **reviewer-requested rule change through `apply-rule` with replay**, not by editing v1. Split `tool_named` into an SMB tier (Instantly, Apollo, Smartlead, La Growth Machine, HeyReach, Reply.io, Woodpecker) worth +8, and an enterprise tier (Outreach, Salesloft) worth 0 plus a `enterprise_stack` note. Two rule changes, each replayed, is a better demo than one.
- **Inferred domains in the not-evaluated list:** show them as "domain unverified". No spend.
- **Pre-rank favouring multi-posting staffing firms:** the ledger memory fix is enough for now.
- **"Outreach" the tool vs "outreach" the word:** agree with your rule (capitalised, and not followed by campaign/sequence words). Add a test with Kuvio's Spanish line.
- **Next run's scrape budget:** go back to 30. 42 unchecked accounts is too many for the founder to trust the list.

## CP4: what to do (learning-loop demo)

1. Apply must-fixes 1–4 with tests, then **rebuild this run's evidence from full pages**. Re-scraping the 12 costs about 12 credits; the skeptic re-runs on full text.
2. **Aryaman labels the 9 ranked accounts himself** (keep/reject + reason) after reading each "why" line and evidence link. These must be real labels, not role-played. The reviewer will not supply them.
3. `propose-rules` → show the proposals → Aryaman approves → `apply-rule` → **replay report** (which accounts flip, refusal if a confirmed keep would drop).
4. Apply the enterprise-tier tool split the same way, with its own replay.
5. **A second live run** (scrape budget 30) showing only what's new or changed, and that the enterprise accounts no longer reach the attention line.
6. Write `review/04-learning-loop.md` and stop. Still no CRM apply without Aryaman's OK on a specific hash.
