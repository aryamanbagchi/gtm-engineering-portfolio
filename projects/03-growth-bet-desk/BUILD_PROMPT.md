# Build prompt: Project 3, Growth Bet Desk

Paste everything below the line into a new Claude Code chat opened in
the portfolio root (a private working folder at the time; published as `gtm-engineering-portfolio/`).

---

You're building Project 3 of my (Aryaman Bagchi's) Marketing/GTM Engineering portfolio. A separate Claude chat is the **reviewer**. At each checkpoint below, stop, write the review file it asks for, and wait for me. I'll bring back the reviewer's feedback.

## 0. Authorization and boundaries

- On 18 Nov 2026 I authorized building Project 3 as scoped here. Outreach, publishing, public deployment and any live test on real people are still **not** authorized.
- Never put API keys in chat or files. Use environment variables only.
- Don't send emails, post publicly, or write to any CRM or sending tool. The desk only drafts.
- **No invented results.** No made-up reply rates, lifts, accuracy, pipeline or "the desk improved X". Every result is either (a) measured on the real public Upworthy archive, (b) produced by the simulator with a known truth and labelled `SIMULATED`, or (c) unknown.
- Don't modify Projects 1 or 2. Read from them. If you reuse a helper, copy it in with a comment saying where it came from.
- Don't delete files. `projects/03-campaign-studio/` is superseded. Append one status line to its `BRIEF.md` saying so, and leave everything else.
- **No personal data.** Contacts are opaque IDs only. Refuse any input that has an email, name, phone or profile-URL column, or values that look like emails.
- Large downloaded data stays git-ignored, with a `SOURCE.md` (URL, date, licence, citation).

## 1. Read first (in this order)

1. Root `README.md`, `CONTEXT.md`, `DECISIONS.md`: goals and constraints.
2. `projects/02-buying-signals/CLAUDE.md`, `README.md`, `BUILD_PROMPT.md`, `tools/desk.py` (skim): the patterns to reuse. That means tool-as-gate CLI, append-only versioned rules with hash checks, replay, approval by hash, cost logging, SQLite with `journal_mode=TRUNCATE`, and fixtures labelled as fixtures. Also `tools/model_prices.json` and `tools/compare_extraction.py` (the cheaper-model check).
3. `projects/01-customer-intelligence-by-claude/workspace/lemlist/BRIEF.md` and `MEMORY.md`: the demo company's findings. Bets are drafted from these finding IDs.

Then reply with a 6–8 line summary of what you understood, and start Phase 0.

## 2. What we're building, and the test it must pass

**One sentence:** a weekly desk that turns market evidence into **one decidable marketing bet**, fairly splits the audience, judges the result with pre-registered rules (code, not AI), updates a scoped list of company beliefs only when the evidence earns it, and writes a one-screen **Monday memo** a founder can trust.

**The founder test:** would a founder forward the Monday memo to their team and use it as the growth-meeting agenda? It must read as "here's what we learned, what we believe now, and the one bet to approve", not as a statistics report. Statistics live behind a "how we know" fold.

**The problem it solves:** small startups fool themselves. They call winners on tiny numbers, test unfairly split lists, peek until something looks good, move the goalposts, generalise one result to everything, and trust AI hunches about which message will win.

**Design principle: code is the product, the model is a narrow helper.** The model is used only for:
- (a) **bet drafter:** turns an evidence finding (a P1 finding ID) into a hypothesis plus two copy variants. It must cite the finding ID and can't invent product claims.
- (b) **memo writer:** writes the memo prose from a computed facts file, using fact placeholders only (see 4.8).
- (c) **the "AI hunch" experiment subject** in the validation (4.9). Its guesses are measured. They never feed a verdict.

Everything else is deterministic code: decidability, assignment, imports, checks, statistics, verdicts, beliefs, memory, rendering. The same inputs and seed must always give the same outputs. No multi-agent system.

## 3. Phase 0: feasibility (max ~1 hour; stop and report)

1. **Upworthy Research Archive** (Matias et al., *Scientific Data* 2021; 32,487 A/B tests). Find the official open-access download from the paper's data availability statement, which is likely on OSF. Report:
   - the licence;
   - the file names and sizes;
   - the columns (test id, package/headline, impressions, clicks, date, exploratory/confirmatory split);
   - whether there's an **exploratory/confirmatory split**;
   - the **randomization-bug erratum** and how flagged tests are marked.

   Download on the Mac into `projects/03-growth-bet-desk/data/upworthy/` (git-ignored). Report typical click-through rates (median, IQR), because we'll compare them with B2B reply rates.
2. **Model access for the hunch test:** can you run Haiku and Sonnet as Claude Code subagents (`model:` in agent frontmatter) and capture token usage? Or is an `ANTHROPIC_API_KEY` set? Don't create accounts. Estimate the cost of 200 pairwise judgments per model, using `model_prices.json` copied from P2 with its source and date.
3. **Python:** version, and whether `random.binomialvariate` exists (3.12+). If not, plan a stdlib binomial sampler with a test.
4. **Estimate:** time for each phase. Name what you'd cut first if over budget.

**Checkpoint 0:** write `projects/03-growth-bet-desk/review/00-feasibility.md` with findings and a go / adjust / no-go recommendation. Then stop.

## 4. Architecture (after CP0 is approved)

```
projects/03-growth-bet-desk/
  BRIEF.md                    the concept in one page (from section 2)
  CLAUDE.md                   hard rules (mirror P2's style)
  README.md                   founder pitch, how to run, method, honest limits, attribution
  tools/betdesk.py            standard-library CLI: the gate
  tools/stats.py              pure math (no I/O): posteriors, P(B>A), expected loss, sample size, SRM, Wilson CI
  tools/simulate.py           seeded simulator with known truth (B2B-like rates)
  tools/upworthy.py           validation harness (load, split, pairs, downsample, score)
  tools/model_prices.json     copied from P2 (source + date inside)
  tests/                      python3 -m unittest discover -s tests -v
  .claude/skills/growth-bet-desk/SKILL.md   the weekly workflow
  .claude/agents/bet-drafter.md, memo-writer.md, hunch-haiku.md, hunch-sonnet.md
  data/upworthy/              git-ignored raw data + SOURCE.md
  validation/                 VALIDATION.md + frozen result JSON (hash recorded)
  workspace/<slug>/           git-ignored per-company memory
    ledger.sqlite3            bets, locks, assignments, imports, verdicts, beliefs, rejections, costs, audit
    beliefs/vN.json + CHANGELOG.md        append-only, hash-checked
    bets/<bet_id>/bet.json, LOCK (hash), assignment.csv, results/, verdicts/
    memos/<date>/MEMO.md, memo.html, facts.json
```

### 4.1 Bet spec (`bet.json`) and the lock

Fields:
- `bet_id`;
- `hypothesis`;
- `evidence` (P1 finding IDs, required);
- `belief_id` it tests;
- `variants` (A = control, B = challenger, with the copy text);
- `channel`;
- `scope` (segment, channel, period);
- `unit` (contact);
- `primary_metric` (one of `reply`, `positive_reply`, `click`, `open`, `meeting`);
- `guardrails` (e.g. `unsubscribe`, `negative_reply`, `spam_complaint`, each with a max tolerated harm);
- `baseline_rate` plus `baseline_source` (`history` or `assumed`, where assumed is flagged everywhere);
- `mde_relative` (the smallest lift worth detecting);
- `weekly_volume_per_arm`;
- `max_weeks`;
- `checkpoints` (default: 50% and 100% of planned sample);
- `decision_rule` (thresholds, defaults in 4.4);
- `expected_outcome_lag_days`.

`betdesk.py approve --bet <id> --hash <h>` locks the spec. After locking, the spec can't change. Any change means a new bet. Results can't be imported into an unlocked bet.

### 4.2 Decidability check (runs before approval; this is a headline feature)

Run a seeded Monte-Carlo simulation (default 2,000 runs) of the locked decision rule, using the stated baseline, the MDE, the weekly volume and the checkpoint schedule. Report:
- the **chance this test gives an answer** by `max_weeks` if the true lift equals the MDE;
- the planned sample per arm and the weeks needed;
- the **false-switch rate** under no true difference (A/A).

Also show the classic two-proportion sample-size formula as a cross-check. **Refuse approval** if the chance of an answer is below 0.6 (default), unless `--override "<reason>"`, which is audited. When refusing, suggest what would make the test decidable: a bolder variant (bigger MDE), a higher-volume metric (with its caveat), a longer window, or pooling segments.

### 4.3 Fair assignment, imports, integrity checks

- `assign --bet <id> --contacts contacts.csv`: deterministic seeded hash of `(bet_id, contact_id)` gives the arm. Store the seed. Show the balance check. Opaque IDs only (see section 0).
- `import --bet <id> results.csv`: per-contact rows (`contact_id, arm_sent, sent_at, events...`) are preferred. Arm-level aggregates are accepted but flagged "integrity checks limited". The column mapping is a small JSON per source tool (generic CSV first; lemlist/Instantly/HubSpot export mappings as stubs, labelled untested).
- **Checks that block a verdict:**
  - **sample-ratio mismatch** (chi-square, p < 0.001);
  - **contamination** (arm sent ≠ arm assigned). These rows are excluded and counted, and the verdict is blocked above 5%;
  - unknown contact IDs;
  - duplicate sends;
  - an outcome window not yet elapsed (`expected_outcome_lag_days`). That gives an "outcomes may not have arrived" flag.

### 4.4 The judge (code only)

- Beta-binomial with a Beta(1,1) prior per arm. Compute:
  - P(B>A) with the exact closed form via `math.lgamma`, cross-checked by seeded Monte-Carlo in tests;
  - the expected loss of choosing each arm;
  - the 90% credible interval of the difference.
- **No peeking:** a verdict is issued only at a locked checkpoint. Between checkpoints, show "interim, no verdict" with counts only. Never say "B is winning".
- **Default decision rule** (editable before the lock, never after):
  - `SWITCH`: at a checkpoint, P(B>A) ≥ 0.95, expected loss of B ≤ 5% of the baseline rate, every guardrail passes, and the integrity checks pass;
  - `STOP_B`: P(B>A) ≤ 0.05, or a guardrail shows harm (P(harm > tolerance) ≥ 0.8);
  - `KEEP_RUNNING`: neither at an interim checkpoint. Show a forecast: the chance of an answer by the final checkpoint, from simulation conditioned on the data so far;
  - `NO_RELIABLE_DIFFERENCE`: final checkpoint reached without a verdict. "Choose on cost or brand. The belief stays unresolved."
- **Plain-language output** for every verdict: the action, "chance B is actually worse: X%", and the expected cost of being wrong in units per 1,000 contacts.
- **Measure the rule:** use the simulator to measure the false-switch rate under A/A with the 2-look schedule. If it's above 5%, tighten the threshold, re-measure, and record both numbers in the README. Don't hide the first one.

### 4.5 Beliefs (append-only, scoped, earned)

- A belief has: `id`, `statement`, `scope` (segment, channel, period), `status` (`hypothesis` / `supported` / `contradicted` / `unresolved`), `evidence` (qualitative P1 finding IDs kept separate from experimental bet verdicts), and `history`.
- `belief-propose --from-verdict <bet_id>` writes a proposal. `belief-apply <proposal> --approve <hash>` creates a new belief version.
- **Refuse:**
  - a status change without a judged verdict;
  - widening the scope beyond the bet's scope;
  - a change after `NO_RELIABLE_DIFFERENCE` other than to `unresolved`.
- **Replay:** re-derive all belief statuses from the verdict history and report any difference from the stored version (the integrity check).

### 4.6 Bet drafting and rejections

- The bet drafter reads P1 findings and proposes up to 3 bets per week, each citing finding IDs. It writes copy variants. A deterministic **banned-language check** runs first (list in `workspace/<slug>/banned.json`), and every bet then gets the decidability check.
- Bets are shown ranked: decidable bets first, then by the size of the expected effect stated in the hypothesis. Approval is mine.
- `reject --bet <id> --reason <code> [--note]`: repeated reasons become **proposed** banned-language or taste rules (same propose → approve pattern as P2). They're never applied automatically.

### 4.7 Simulator (`simulate.py`)

A seeded generator of contacts and outcomes at B2B-like rates. Defaults:
- baseline reply 3%;
- positive reply 1%;
- unsubscribe 0.5%;
- each with the true lift **known and stored**.

Every simulated file and memo section is stamped `SIMULATED (truth known)`. It's used for tests, the A/A calibration, and the demo story.

### 4.8 The Monday memo (`MEMO.md` + self-contained `memo.html`, one screen first)

1. **Headline:** e.g. "This week: 1 verdict, 0 belief changes, 1 bet ready for your approval".
2. **What changed in the market:** new or changed P1 findings since the last memo, with receipts. If nothing changed, say "no new market evidence this week".
3. **Last bet's verdict,** in plain language, with risk and cost-of-wrong, plus a **"Caught a fake winner"** panel when the naive leader at an interim look differs from the verdict. Example: "B looked ahead 5 to 2. The desk said not yet. It's the same story as the validation numbers."
4. **What we believe now:** beliefs with scope and status, changed ones first.
5. **This week's bet (needs approval):** hypothesis, evidence IDs, variants, chance of an answer, weeks needed, the locked rule.
6. **How we know (folded):** the statistics, integrity checks, method, run cost and honest limits.

**Number guard:** the memo writer may only reference values as `{{fact:<key>}}` placeholders resolved from `facts.json`. Rendering **fails** if the model's prose contains any raw digit outside quoted copy variants. Facts are computed by code only.

### 4.9 Validation: the honest proof (real data)

Develop only on the **exploratory** split, or on a seeded split locked in `validation/SPLIT.lock` before you look at any outcomes. Run the final numbers **once** on the held-out (confirmatory) split, then freeze the JSON and its hash. Drop tests flagged by the erratum.

1. **Fake-winner study.**
   - **Pairs:** two packages from the same test, preferring pairs that differ in headline.
   - **Truth from the full data:** "decisive" if P(B>A) ≥ 0.99 or ≤ 0.01, otherwise "no clear truth".
   - **Downsample** each arm to n ∈ {100, 300, 1000, 3000} impressions. Sample clicks binomially at the arm's full-data rate, and state that this is an approximation.
   - **For each n, report:**
     - the **naive** rule's (pick the higher observed rate) wrong-pick rate;
     - for the **judge**: correct switch %, wrong switch % and "not yet" %;
     - on the "no clear truth" pairs: how often naive declares a winner, versus how often the judge does.

   Report Wilson 95% CIs. Fix the seeds.
2. **AI-hunch study.**
   - **Sample:** at most 200 decisive held-out pairs. Show headline text only, in randomized order.
   - **Ask** Haiku and Sonnet which gets more clicks.
   - **Report:** accuracy with Wilson CI against 50%, position bias, tokens, and cost per correct pick.
   - **Limitations:** the headlines may be in the models' training data, and the data is 2013–15 US consumer media, not B2B.
   - **Product rule:** the AI hunch appears in the memo only as "AI hunch (measured accuracy …)" and never affects a verdict.
3. **Simulation study:** A/A false-switch rate and power at B2B-like rates under the 2-look schedule, labelled `SIMULATED`.

`VALIDATION.md` explains each study in plain language first ("At founder-scale samples, the obvious leader was wrong X% of the time"), then the method. **Report whatever the numbers turn out to be**, including if the judge doesn't help. Cite the archive properly.

### 4.10 Demo scenario (the hero moment)

Target: lemlist, the same as P1 and P2. Three simulated weeks:
- **Week 1:** a bet drafted from a real P1 finding, which passes decidability. Plus one drafted bet the desk **refuses** as undecidable, with its suggested fix.
- **Week 2:** at the interim checkpoint, B leads on the naive count but the verdict is `KEEP_RUNNING`. The fake-winner panel shows.
- **Week 3:** the final verdict, matching the simulator's known truth, which is that B was **not** better. A belief is updated to `unresolved` or `contradicted` within scope, with approval.

Every outcome number is `SIMULATED (truth known)`, and the evidence findings are real P1 findings.

## 5. Tests (at least 30, standard library only)

Required:
- posterior and closed-form P(B>A) against Monte-Carlo (tolerance);
- expected loss;
- Wilson CI;
- sample-size cross-check against known values;
- the decidability refusal and override audit;
- determinism (same seed, same outputs);
- assignment balance and stability across reruns;
- SRM detection;
- contamination exclusion and its threshold block;
- duplicate sends;
- the outcome-lag flag;
- no verdict between checkpoints;
- the lock blocks spec edits and blocks import into an unlocked bet;
- each verdict branch, including the guardrail block;
- belief refusals (no verdict, widened scope, change after no-difference);
- belief replay detects tampering;
- the rules/beliefs hash check;
- the number guard rejects raw digits and resolves placeholders;
- the banned-language check;
- the personal-data column and value refusal;
- SQLite in TRUNCATE mode;
- the simulator stamps `SIMULATED`;
- the split lock refuses to re-split;
- the confirmatory run refuses a second run.

## 6. Checkpoints (stop at each and wait for me)

For each one, write `projects/03-growth-bet-desk/review/NN-<name>.md`. Include: what was built, the files to look at, the exact commands and test output, what you're unsure about, and 3–5 specific things for the reviewer to check.

- **CP0: feasibility** (section 3).
- **CP1: design.** Bet schema, decision rule, decidability method, belief rules, memo layout (a mock with placeholder facts), the validation protocol and `SPLIT.lock`, all **before** core code. I confirm the thresholds here.
- **CP2: core and tests.** `stats.py`, `betdesk.py`, `simulate.py` and the tests passing. The A/A calibration result, plus any threshold change it caused.
- **CP3: validation run.** The fake-winner and AI-hunch studies on the exploratory split, then a single confirmatory run, frozen. `VALIDATION.md` drafted. Log the model cost.
- **CP4: demo.** The 3-week lemlist scenario end to end: the refused bet, the fake-winner catch, the verdict, the belief update with approval, three memos.
- **CP5: final.** README (pitch, method, formula, human gates, honest limits, attribution), CLAUDE.md, the skill, a 2-minute Loom outline that opens with the fake-winner moment, root README/CONTEXT/DECISIONS status lines, and the status line in `03-campaign-studio/BRIEF.md`.

## 7. Budget and machine

- 8GB Apple Silicon Mac. Standard-library Python, no numpy needed. A single self-contained HTML with no build step.
- **Model spend: at most $5 total** across drafting, the memo and the hunch study. Stop and tell me at $4. Log every call with tokens and estimated cost.
- **Firecrawl: 0 credits by default** (none are needed). At most 20 credits only if a source can't be reached otherwise, and tell me.
- **Target: 1–2 focused days.** If you're running over, cut in this order: memo.html polish, then export-mapping stubs, then hunch-study size (keep at least 100 pairs), then the n-grid (keep 100 and 1000). Never cut the lock, the integrity checks, the number guard or the held-out discipline.

## 8. Definition of done

- All tests pass. One frozen confirmatory validation with its hash.
- The 3-week demo runs end to end from commands in the README, producing 3 memos.
- The decidability refusal, the fake-winner catch and the approval-gated belief update are all shown.
- Every number in every memo traces to `facts.json`. Every outcome is real-archive or `SIMULATED`, never invented.
- The README states the honest limits: simulated outcomes, Upworthy is consumer media from 2013–15, possible training-data contamination in the hunch study, no live test, one reviewer.
- The reviewer has signed off on CP4 or CP5.
