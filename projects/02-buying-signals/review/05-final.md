# CP5: v4/v5 rule pass, code fixes 3–8, docs — final checkpoint

**Date:** 17 Nov 2026 (IST); the runs are dated in UTC. **Status:** waiting for review.

**Nothing is applied to any CRM.** LocalCRM holds 0 records and 0 writes. Nothing was sent or published.

> **Synthetic labels (role-played from evidence); not a human review.** The 9 labels behind every label-driven rule are still the ones I wrote at CP4 with `--synthetic`. **Before anything is pitched, Aryaman needs to label the ranked accounts himself.** That is the one step that turns "the loop works" into "the rules are right".

Tests: **64 passing** (`python3 -m unittest discover -s tests`). There are 14 new tests in `tests/test_cp5.py`, and 1 new and 1 adjusted in `tests/test_desk.py`.

## 1. Rule pass through apply-rule + replay

Both changes were filed with `propose --file` (requests saved in `workspace/lemlist/requests/`) and applied with `apply-rule`. Each replay ran on the latest run (2026-11-17) and was re-checked on run 1.

The replay report now also lists **unlabelled** accounts that change status, cross the 50 line, or move within 10 points of it. The refusal guard still reads only labelled accounts.

### v4: tool-evidence strength, enterprise lists, Amplemarket (`p_9dd816f3`)

**What the rule does:**
- A tools line gets the full +8 only if it shows company use: "we use", "you'll use", "our stack", or an imperative duty such as "Use / Maintain …".
- A candidate-requirement line ("experience with", "experiencia con", "familiarity with", "proficient in", "a plus") gets ×0.5. A line that matches neither pattern is also treated as a requirement.
- A list that names Outreach or Salesloft gives **0 SMB bonus** and an `enterprise_stack` note, even when Apollo is also on the list.
- Amplemarket joins the SMB tier, and `amplemarket.com` joins the competitor domains.

**Replay on run 2026-11-17** (`replay-v3-v4.md`, full table in `replay-v3-v4-recheck.md`):

| Account | Label | v3 | v4 | Why |
|---|---|---|---|---|
| adlumen.example | reject (synthetic) | ranked 53.1 | **ranked 46.1 (falls below the line)** | Salesloft/Outreach on the same line as Apollo: SMB bonus 0 |
| kuvio.example | keep (synthetic) | ranked 55.0 | ranked 52.0 (stays above) | "Experiencia con herramientas…" is a candidate requirement: ×0.5 |
| pagecraftinc.example | — | ranked 52.9 | **ranked 49.7 (falls below)** | Amplemarket now counts, but as a requirement: ×0.5 |
| mentorrobotics.example | — | ranked 55.5 | ranked 50.3 (still above, by 0.3) | Apollo listed with SalesLoft and Outreach: SMB bonus 0 |
| entropy3d.example | — | ranked 40.2 | ranked 38.7 | requirement line: ×0.5 |

Run 1 shows the same two labelled moves: adlumen drops below the line, Kuvio stays above. **adlumen fell as you expected. Mentor did not fall under v4 alone.** It fell under the open-count fix in §2 (fix 9).

### v5: exclude at ≥1,000 stated staff (`p_b6e51506`)

| Account | v4 | v5 |
|---|---|---|
| blueheronboots.example | ranked 38.4 | **dropped (too_large)**: (paraphrased: the page states about 2,300 employees worldwide) |

Megasoft (30,000+) and Nordmedia (11,000+) were already dropped for low fit. Their reason code is now `too_large`. No labelled account changed, and nothing above the line was affected. The −10 at >200 staff stays.

## 2. Code fixes 3–8 (no rule change), each with tests

| Fix | What changed | Test(s) |
|---|---|---|
| 3. A reject label keeps an account out of the CRM | `crm_diff.json` has an `excluded` list with the reason and the label's provenance ("synthetic label, role-played from evidence; not a human review"). Unverified and transcribed-only domains are listed there too. The list is part of the hash the approver signs; older diffs still verify. | `test_reject_label_keeps_account_out_of_crm_diff_with_provenance`, `test_transcribed_only_domain_stays_out_of_crm` |
| 4. Weight proposals count only signal-questioning rejects | Rejects count against a signal's weight only for these reasons: stale, wrong company, duplicate, not a sales role, repost, or a skeptic signal code. New label reasons: `not_a_sales_role`, `repost`. `propose-rules` lists the rejects it ignored. **With this run's labels the 30 → 7 proposal no longer appears.** Re-checked: `confirmation_rates` = hiring_outbound 2 labelled, 2 keep; 7 rejects ignored. The re-check run re-filed the weak_fit threshold proposal as `p_9323e657`; it is not applied, and it would be refused for the same reason as before (it drops Kuvio). | `test_size_and_fit_rejects_never_lower_a_signal_weight` |
| 5. Skeptic verdicts carry forward | Each verdict now stores its basis: posting URL + cleaned-page sha256. A later run reuses the most recent verdict only if the basis is unchanged; otherwise the account is re-reviewed. Existing verdicts were backfilled (34) only where every page predates the verdict. **MiniVault's downgrade now carries into run 2: 39.3 → 27.9.** | `test_skeptic_verdict_carries_forward_only_for_same_posting_and_page` |
| 6. Domains: ATS header, audit trail, payroll hosts | (a) The cleaner now keeps a linked logo/wordmark as `[alt](url)`. A first version (clean-v2) still dropped it because the image URL's digits looked like a phone number; clean-v3 converts the link first. Both snapshots are kept and disclosed. (b) `verify-domain` reads "Visit website" lines and, on Ashby/Greenhouse/Lever/Workable pages, the header link. With `--correct-to` it moves the account to the linked domain and writes an audit row. (c) Every account now has a `domain-source` audit row: 67 backfilled from candidate files, marked transcribed where the run predates `fetch.py`. (d) Payroll/ATS hosts are never the employer. **adp.com is now dropped** (`blocked_domain_host`). | `test_cleaner_keeps_the_ats_header_logo_link`, `test_ats_header_corrects_a_wrong_guessed_domain_with_audit`, `test_every_account_has_a_domain_source_audit_row`, `test_payroll_ats_hosts_are_never_the_employer` |
| 7. Run dates in UTC | `run-start` refuses a date that isn't today's UTC date, unless `--backfill-reason` is given. Same-day runs are ordered by creation time. Run 2's date is corrected to **2026-11-16**: it was collected 19:01–19:20 UTC on 16 Nov. The run id `2026-11-17` is kept as a label, and the change is in the audit log. All run-2 ages are one day younger, e.g. Tinkerframe 61.3 → 62.0. | `test_run_dates_are_utc_and_same_day_runs_keep_their_order` |
| 8. Cost visibility | `cost --tokens --model`. DESK.md's cost table now has Tokens and Est. model cost columns. Prices are in `tools/model_prices.json`, with source and date; the estimate is labelled. Run 2: **≈ 942.5k agent tokens, ≈ $5.29** at Opus 5.5 list prices (blend 90/10). Run 1: tokens were not recorded. | `test_cost_table_shows_tokens_and_estimate` |
| 9 (found in the trial). Open-ended headcounts | "100+ colleagues" or "over 260" is a lower bound and cannot support `size_small` (1–50) or `size_mid` (51–200). The gate now refuses it at extraction, and scoring stops counting existing items with a note. This is the rule's own wording ("stated headcount 51–200") enforced in code, **not a rule version**: please confirm that is acceptable. It affects 2 accounts: **Halo Group 53.4 → 48.4, Mentor Robotics 50.3 → 45.3** (both fall below the line). | `test_lower_bound_counts_cannot_support_a_bounded_bracket` |

**Domain corrections (0 credits except Mentor's 1-credit re-scrape).** All three were moved with `verify-domain --correct-to`, with audit rows:
- **mentor-robotics.example → mentorrobotics.example**, from the Ashby wordmark link.
- **aether.com → aether.example**, from the Ashby header.
- **n8n.com → n8n.io**, from Ashby's "Back to n8n's Job Listings" link.

Also from `verify-domain`:
- Kuvio, Tinkerframe, N-Docs, Waypoint, Habitat Ledger, Aquilo and four others are now verified by their own "Visit website" line.
- **Halo Group could not be verified.** The Indeed page links no company site, and its domain came from a transcribed "apply: careers.halogroup.example" note. Its trail says so, and it stays out of the CRM until a page links it.

**Remotia.** The UTC fix moved it into the review band. A fresh-context skeptic **downgraded** it: the saved page shows no posting date, so freshness can't be checked.

## 3. Cheaper extractor trial (cost-aware model routing)

Setup: the same 5 saved run-2 pages (Halo, Rotorline, Hexagram, Vanwise, Entropy3D) and the same instructions, with no Firecrawl calls. Checked with `tools/compare_extraction.py`, which runs the gate's dry run and compares fields against stored evidence. Scores were then compared on a scratch copy of the ledger.

| Model | Gate problems | Score vs stored (Opus) | Field differences | Tokens | Est. cost |
|---|---|---|---|---|---|
| Opus 5.5 (stored, run 2) | 0 | — | — | ≈ 85k (≈ 17k/page × 5) | ≈ $0.48 |
| **Sonnet 5.5** | **0** | **identical on 5/5** | Left out `size_mid` for Halo (correctly; this is how fix 9 was found). Left out `uses_outbound_tooling` on Vanwise and Entropy3D, which Opus claimed but the one-line rule never counted. Tool names differ only for non-scoring tools (CRMs, Sales Navigator). | 94,495 | ≈ $0.26 |
| Haiku 5.5 | 0 | 4/5 identical; **Entropy3D −1.5** | Missed the tools line (Apollo) on Entropy3D. It flagged the Entropy3D/Turnview naming, which the CP4 skeptic had also raised. | 119,834 | ≈ $0.02 |

**Decision: the default stays unchanged.** Sonnet matched Opus on every score at about half the estimated cost, but 5 pages are too few to switch. Next step: run Sonnet in parallel on next week's 30 pages and switch only if the gate and scores still match. Haiku missed a scoring field on 1 of 5 pages, so it doesn't qualify yet. These trial tokens are logged in `runs/2026-11-17/trial/trial-costs.json` and kept outside run 2's budget and guard.

## 4. Before / after (lemlist)

**Run 1 (2026-11-16):**

| Rules | Worth attention | Below the line | Dropped |
|---|---|---|---|
| v1 (CP3) | Tinkerframe 62.0, N-Docs 56.0, Kuvio 55.0, Waypoint 54.0, adlumen 53.1 | MiniVault 41.1, Habitat L. 41.0, PropNews 39.4, Aquilo 39.0 | — |
| v3 (CP4) | Tinkerframe 62.0, Kuvio 55.0, adlumen 53.1 | — | — |
| **v5 (now)** | **Tinkerframe 62.0, Kuvio 52.0** | adlumen 46.1, N-Docs 46.0, Waypoint 44.0, Habitat L. 41.0, PropNews 39.4, MiniVault 27.9 | Aquilo |

**Run 2 (run id 2026-11-17, UTC date 2026-11-16):**

| | Worth attention | First below the line |
|---|---|---|
| v3, CP4 | Tinkerframe 61.3, Mentor 54.9, Kuvio 54.4, Halo 52.9, Pagecraft 52.4, adlumen 52.3 | (see CP4 DESK.md) |
| **v5 + fixes, now** | **Tinkerframe 62.0, Kuvio 52.0** | Pagecraft 49.7, Halo 48.4, Rotorline 48.4, Hexagram 47.9, Vanwise 47.9, FundFacts 47.7 |

Headline now: "69 companies found · 42 checked · 31 ranked · 2 worth attention · 23 not checked (budget)".

**The two survivors are the two synthetic keeps.** That is consistent with the labels, but it is also what you'd expect when rules are tuned to labels I wrote. It is not independent evidence.

**The 50 line now has a crowded band just below it** (ten accounts at 46–50). A small rule change moves several accounts across it. That is another reason human labels are the next step.

## 5. CRM

| Diff | Run | Ops | Status |
|---|---|---|---|
| `4e40737e6f53dc30` | 2026-11-17 | create kuvio.example, tinkerframe.example | **proposed, not applied** |
| `50870db084bcc046` | 2026-11-16 | create kuvio.example, tinkerframe.example | proposed, not applied (superseded by the run-2 diff; don't apply both) |
| `a66cbde62b621ce6`, `0b2a7269b1ff94d9`, `dd574eb2140336e0` | — | — | superseded (re-proposing marked them) |

Applying `4e40737e6f53dc30` needs Aryaman's OK on that hash.

## 6. CP5 deliverables

- `README.md` (project): founder-facing pitch, how to run, the formula, human gates, cost per run, honest limits. It states plainly that labels are synthetic and that human labelling is the next step.
- `LOOM-OUTLINE.md` (kept private; not in the public repo): a 3-minute outline. Run 1 had enterprise noise → synthetic labels → proposal → replay (including the bug it caught) → refusal guard → run 2 doesn't repeat the mistake → cost per run. Nothing has been recorded.
- Status lines updated:
  - root `README.md` (status, project table, resume point);
  - `CONTEXT.md` and `DECISIONS.md` (new dated Project 2 sections);
  - `BRIEF.md`, `CLAUDE.md` (new commands and rules) and the `signal-desk` skill (UTC dates, full pages with headers, token logging, carried verdicts, CRM exclusions).
- `replay-v2-v3.md` now carries the SUPERSEDED banner. CP4's `replay-v3-v4-refused.md` has a note explaining that the refused proposal was numbered v4 at the time; the v4 that exists now is the tool-evidence change.

## 7. Credits and tokens this checkpoint

| | Credits | Tokens |
|---|---|---|
| Mentor Ashby re-scrape (logged in run 2's cost table) | 1 | — |
| Remotia skeptic (run 2) | 0 | 76,541 |
| Extractor trial (outside the run) | 0 | 214,329 (Haiku + Sonnet) |

- **Run 2's total is now 141 credits** (guard 300).
- **Project total ≈ 442 credits confirmed:** 154 + 147 + 141. The reviewer's own 3 spot-check credits are not included.

## 8. What I'm unsure about

1. **Fix 9 changed scores without a rule version.** It enforces the rule's own text, but it moved two accounts below the line. If you'd rather it went through `propose`/`apply-rule`, it can be re-filed as a requested change; the scores would be the same.
2. **Survivors equal the synthetic keeps.** See §4. This can look like validation, but it isn't.
3. **The 40–50 band is crowded and full of unverified domains.** Pagecraft (49.7), Hexagram and Vanwise are aggregator-row guesses. Pagecraft's Indeed page links no site, so it can't be fixed for free.
4. **Token figures are approximate.** They come from agent usage reports; the extractor total is 3 × ~170k. The orchestrating session isn't counted, and run 1 has no token record. **CP4's "about 750k tokens" was an arithmetic slip:** the per-agent figures add up to ≈ 866k (≈ 943k with the Remotia skeptic).
5. **Some decisions are mine, not yours:**
   - the requirement factor ×0.5;
   - the company-use and requirement word lists (EN/ES only, plus "a plus");
   - treating "unclear" tool lines as requirements.
6. **Two CRM diffs propose the same two creates.** The run-1 diff should simply never be applied. `crm-apply` would skip ops that were already applied, but it's cleaner to apply only the current one.

## 9. Reviewer: please check

1. `runs/2026-11-17/replay-v3-v4.md` and `-recheck.md`: are adlumen ↓ and Kuvio = right, and is Mentor's 50.3 under v4 alone what you expected?
2. Fix 9 (open-ended headcounts): accept as a code fix, or re-file it as a rule change?
3. `crm_diff.json` for run 2: does the `excluded` list read clearly enough for an approver? It's empty this week; see the test for an example.
4. `runs/2026-11-17/trial/compare-*.json` and `score-impact.json`: is "Sonnet in parallel next week, then switch" the right next step?
5. `README.md` "Honest limits" and `LOOM-OUTLINE.md`: anything that overclaims?

**Stopping here.** No CRM apply, no outreach, no publishing, no Project 3.
