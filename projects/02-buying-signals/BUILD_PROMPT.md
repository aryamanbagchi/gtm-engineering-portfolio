# Build prompt: Project 2, Signal-to-Pipeline Desk

Paste everything below the line into a new Claude Code chat opened in
the portfolio root (a private working folder at the time; published as `gtm-engineering-portfolio/`).

---

You're building Project 2 of my (Aryaman Bagchi's) Marketing/GTM Engineering portfolio. A separate Claude chat is the **reviewer**. At each checkpoint below, stop, write the review notes it asks for, and wait for me. I'll paste the reviewer's feedback back to you.

## 0. Authorization and boundaries

- On 16 Nov 2026 I authorized building Project 2 as scoped here. Projects 3, outreach, publishing and public deployment are still not authorized.
- Never put API keys in chat or files. Use environment variables only (`FIRECRAWL_API_KEY` is already set up for Project 1).
- Don't send emails, post publicly, publish briefs about real companies, or write to any CRM without my explicit OK for that specific write.
- No invented evidence, results, pipeline, reply rates or "accuracy" numbers. Unknown stays unknown.
- Don't modify Project 1 (`projects/01-*`). Read from it. If you need a helper from `ci.py`, copy it into Project 2 with a comment saying where it came from.
- Don't delete files. If something needs deleting, tell me.
- Real company workspaces stay git-ignored.
- **Company-level data only.** Store no personal contact details (no names, emails or phone numbers of individuals). For a leadership change, store the role and date, not the person's name.

## 1. Read first (in this order)

1. `README.md`, `CONTEXT.md`, `DECISIONS.md` (root): goals and constraints.
2. `projects/02-buying-signals/BRIEF.md`: the original concept. This prompt supersedes it where they differ.
3. `projects/01-customer-intelligence-by-claude/README.md`, `CLAUDE.md`, `tools/ci.py`, `.claude/agents/skeptic-reviewer.md`, `.claude/skills/customer-intelligence/SKILL.md`: the patterns to reuse (evidence ledger, verbatim quote gate with negation check, skeptic with keep/narrow/drop, SQLite with `journal_mode=TRUNCATE`, tool-as-gate, workspace layout).
4. `projects/01-customer-intelligence-by-claude/workspace/lemlist/BRIEF.md` and `MEMORY.md`: the first demo company's positioning findings. Note that lemlist has no `COVER.md` yet; that's fine.

Then reply with a 6–8 line summary of what you understood, and start Phase 0.

## 2. What we're building, and the test it must pass

**One sentence:** given a target company (starting with lemlist) and its Project 1 brief, the desk finds other companies showing public buying signals for that target's product right now, ranks them with scores anyone can explain, removes stale and false signals, matches each account to one of the target's positioning angles, and proposes CRM updates that only go in after approval. It runs weekly, and it improves from human corrections.

**The founder test:** if lemlist's founder saw the output, would they forward it to their head of sales? The output has to read as "here are 8 accounts worth attention this week, why each one, and what to say". It must not read as a research write-up.

**What makes this different from Project 1:** it must not become "Project 1 for many companies". The demo leads with a ranked list, the score breakdown, signals losing weight with age, false positives dropped with reasons, the CRM diff with approval, and a learning loop. Account prose is minimal.

**Design principle: code is the product, the model is a narrow helper.** The LLM is used only for:
- (a) reading unstructured page text and extracting signal fields into strict JSON, plus a verbatim quote;
- (b) a skeptic review of borderline and top accounts, in a fresh context;
- (c) matching an account to one of the angle IDs that already exist in the target's brief. It can never write new claims.

Everything else is deterministic code: collection plumbing, deduplication, exclusions, scoring, decay, ranking, memory, rule versions, replay, and CRM diffs. The same inputs and rule version must always give the same scores. Don't build a multi-agent system. At most two model roles: the extractor (can be the main agent) and the skeptic subagent.

## 3. Phase 0: feasibility check (max ~1 hour; stop and report)

Answer these with real tool calls, and save the raw results in `workspace/_feasibility/`:

1. **Job-post signals:** run Firecrawl jobs search (and/or Firecrawl search) for 3–4 lemlist-relevant queries, for example SDR/BDR/outbound/"growth" roles at B2B companies, and job posts mentioning competitor tools (Instantly, Apollo, La Growth Machine, Smartlead, Outreach). Report how many usable results you got, whether each has a reliable **posted date** and **company domain**, and the credits used.
2. **Funding / new sales-leader signals:** one or two Firecrawl searches. Same questions.
3. **Apify fallback:** does it add anything for job boards? Try it only if Firecrawl is thin.
4. **CRM:** check whether a HubSpot connection is available to you in this Claude Code environment. **Don't create accounts or sign up for anything.** Ask me whether I have a HubSpot account or a free developer test account. Meanwhile, plan a `LocalCRM` backend (a SQLite table mirroring HubSpot's companies object) behind the same adapter interface, so the build never blocks on HubSpot.
5. **Estimate:** how many plausible accounts per weekly run for lemlist, and the cost per run in credits and model calls.

**Checkpoint 0:** write `projects/02-buying-signals/review/00-feasibility.md`. Cover the findings, a go / adjust / no-go recommendation, and any changes to signal types. Then stop and wait for me.

## 4. Architecture (after Checkpoint 0 is approved)

Build in `projects/02-buying-signals/` (keep `BRIEF.md`; update its status line).

```
CLAUDE.md                         hard rules (mirror Project 1's style)
README.md                         founder-facing pitch + how to run + honest limits
tools/desk.py                     standard-library Python CLI: the gate, like ci.py
tools/crm.py                      CRM adapter: LocalCRM (default) and HubSpot (only if available)
tests/test_desk.py                python3 -m unittest discover -s tests -v
.claude/skills/signal-desk/SKILL.md          the weekly workflow
.claude/skills/signal-desk/references/       file formats
.claude/agents/signal-skeptic.md             fresh-context reviewer
workspace/<slug>/                 git-ignored per-target memory
  ICP.json                        confirmed fit rules, signal types, weights, half-lives, exclusions, angle IDs
  rules/v1.json, v2.json ...      versioned rules (append-only) + CHANGELOG.md
  ledger.sqlite3                  accounts, signals, runs, scores, labels, crm_proposals, crm_writes, audit
  evidence/                       saved page snapshots per signal
  runs/<date>/                    DESK.md, desk.html, crm_diff.json, skeptic.json
  FEEDBACK.md                     generated view of human labels
```

### 4.1 Set up a target from Project 1

`desk.py init --target lemlist --from-brief <path>`: the model drafts `ICP.json` from the brief. That means fit rules (B2B, size band, outbound motion), signal types with weights and half-lives, exclusions (lemlist itself, named competitors, agencies/recruiters/staffing firms, known public customers from case studies) and the brief's finding IDs as angle IDs. **I confirm the ICP before the first run.** Record it as rules v1.

### 4.2 Signals (v1 = at most three types, chosen in Phase 0)

The likely set:
- **hiring:** outbound/SDR/growth roles, with a bonus when the post names a competitor tool;
- **sales_leader_change:** new VP Sales or Head of Growth (role and date only);
- **funding:** a recent round.

Every signal stores: account domain, type, source URL, fetch tool, fetched_at, **posted_at** (null if unknown), extracted fields, and a **verbatim quote** checked against the saved snapshot. Reuse Project 1's quote gate: at least 5 words, verbatim, and a negation check. A signal with no date can count at no more than 50% of its weight and must say "undated".

### 4.3 Deterministic scoring (put the formula in the README)

- `fit_score` (0–40) comes from ICP rules. Each rule has a stated point value.
- `signal_score` (0–60) = the sum over signals of `weight × 0.5^(age_days / half_life_days)`, capped per type and in total. Signals older than `max_age_days` score 0 and are listed as expired.
- `score = fit + signal`. Store the full breakdown per account (which rule and which signal gave how many points).
- Ties are broken by most recent signal, then by domain, for determinism.
- Exclusions run before scoring and are recorded with a reason code. Excluded accounts are shown in a "Dropped" section, never silently removed.
- Deduplication normalizes domains (strip www, subdomains, tracking parameters) and merges the same company appearing under different names.

### 4.4 Skeptic (fresh context, reuses Project 1's style)

The skeptic reviews the top N (e.g. 15) plus every borderline account. For each signal it checks: does the snapshot really say this? Is it really this company (or a recruiter posting for a client)? Is it stale or a repost? Is the account actually a competitor, agency or existing customer? Verdict per account: `keep` / `downgrade` (named signal discounted) / `drop` (reason code). Its verdicts are binding through the tool, just like `not_supporting` in Project 1.

### 4.5 Angle matching

Each kept account gets **one** angle ID from the brief, plus a one-line reason tied to its signal. If nothing fits, write `no_angle`. Never invent a new angle or a product claim.

### 4.6 CRM (approval-gated)

- `desk.py crm-propose --run <date>` writes `crm_diff.json`: create/update company records with properties prefixed `signal_desk_` (score, top_signal, signal_date, angle_id, evidence_url, rule_version, run_id). No contacts, tasks, emails or sequences.
- `desk.py crm-apply --run <date> --approve <diff_hash>` only works when the hash matches the diff I reviewed. It must be idempotent (re-running changes nothing) and append to an audit log. Default backend is LocalCRM. Use the HubSpot backend only if available **and** I approve each write in chat.

### 4.7 Weekly memory and learning loop

- Each run compares itself to the last one and reports only what's new or changed: a new account, a new signal on a known account, a score crossing a threshold, or a signal expiring. Everything else is summarised in one line.
- `desk.py label <domain> keep|reject --reason <code> [--note ...]`: human labels. Role-played labels must carry `--synthetic`, and the output shows them as synthetic.
- `desk.py propose-rules`: counts repeated reject reasons and per-signal-type confirmation rates from labels, then writes **proposals** (e.g. "exclude staffing firms", "funding weight 10 → 6"). It never applies them by itself.
- `desk.py apply-rule <proposal>` → new rules version → **replay**: re-score every labelled account under old and new rules and report the flips. Refuse (unless `--override` with a stated reason) if the change flips a human-confirmed `keep` to dropped. This is the core engineering demo.

### 4.8 Output the founder sees (`DESK.md` + `desk.html`, one screen first)

1. Headline: "This week: N accounts worth attention for lemlist (M found, K dropped)".
2. Table: rank, account, score, the "why" in one line, freshest signal date, angle, evidence link, and an expandable score breakdown.
3. Dropped and why (reason codes plus skeptic notes).
4. What changed since last run.
5. Proposed CRM changes (count plus link to the diff), with approval status.
6. Method, cost of this run (fetches, credits, model calls) and honest limits. Signals suggest a company might buy; they don't predict purchase. Coverage is limited to what public sources show. Labels from one reviewer aren't a validated accuracy figure.

## 5. Tests (at least 20, standard library only)

Required:
- decay math, and the expired signal scoring 0;
- the undated-signal cap;
- determinism (same input and rules, same order and scores);
- domain dedup and merge;
- each exclusion reason;
- quote gate and negation trap;
- skeptic drop is binding;
- angle must exist in the brief;
- `crm-apply` refuses without the matching hash, and is idempotent;
- replay detects flips and the refusal rule works;
- "only new since last run" diffing;
- no personal-data fields accepted in the signal schema;
- SQLite opens with TRUNCATE journal mode.

## 6. Checkpoints (stop at each and wait for me)

For each one, write `projects/02-buying-signals/review/NN-<name>.md`. Include: what was built, the files to look at, the test output, what you're unsure about, and 3–5 specific things for the reviewer to check.

- **CP0:** feasibility (section 3).
- **CP1:** ICP v1 drafted from the lemlist brief, plus the schema and scoring formula, *before* the collection code. I confirm the ICP here.
- **CP2:** `desk.py`, `crm.py` and tests passing, on fixture data only (clearly labelled fixtures).
- **CP3:** first live lemlist run: DESK.md/desk.html, the skeptic results, and the CRM diff (not applied).
- **CP4:** learning-loop demo. I label accounts (real labels from my own checking where possible). Then: a proposed rule → approval → replay with the flip report → a second run showing only what's new and the same mistake not returning.
- **CP5:** README polish, update the root README/DECISIONS/CONTEXT status lines, and a 3-minute Loom script outline (not recorded).

## 7. Budget and machine

- 8GB Apple Silicon Mac: no local models or heavy services. Standard-library Python. A single self-contained `desk.html` with no build step.
- Per run: at most ~60 Firecrawl calls and ~40 model extractions unless I raise it. Log the actual usage in the run.
- Research tool order: Firecrawl first, Apify as fallback, WebFetch last. Record which tool fetched each source.
- Target size: 1–2 focused days of work. If you're running over, cut scope (fewer signal types or accounts) rather than quality, and tell me.

## 8. Definition of done

- All tests pass. One real lemlist run plus one follow-up run.
- The approval-gated CRM diff is shown, and applied to LocalCRM only with my OK.
- The learning loop demo is complete with a replay report.
- The README explains the formula, the human gates and the honest limits.
- No invented results anywhere, and no personal data stored.
- The reviewer has signed off on CP4 or CP5.
