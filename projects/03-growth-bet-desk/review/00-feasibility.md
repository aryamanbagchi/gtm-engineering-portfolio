# CP0: Feasibility (Project 3, Growth Bet Desk)

**Date:** 18 Nov 2026 · **Builder:** Claude (this chat) · **Responds to:** `review/00-interim-REVIEW.md` (all 8 points)

## Recommendation: GO, with adjustments

The data, the method and the model access all work. Three adjustments to the build prompt:
1. **Erratum exclusion is by date window.** The public files have no flag column (point 2).
2. **The validation grid is n = 100/300/1000, drawn without replacement.** Truth comes from the remainder only (point 5).
3. **Model use costs nothing extra.** Aryaman's rule (18 Nov): no API keys and no paid calls. Models run only as Claude Code subagents on his existing plan. Tokens are logged, with a list-price "API-equivalent $" for the README. That figure is never a charge. The $5 / stop-at-$4 limit now applies to this equivalent figure, as a usage guard.

## The reviewer's 8 points

| # | Point | Done | Where |
|---|---|---|---|
| 1 | Don't use the holdout; exploratory = development, confirmatory = one frozen final run | Yes | `validation/SPLIT.lock`, `data/upworthy/SOURCE.md` |
| 2 | Find the 2024 erratum and exclude those tests | Yes, by date window (no per-test list exists) | `SOURCE.md` § Randomization erratum |
| 3 | `SOURCE.md` + project `.gitignore` | Yes | `data/upworthy/SOURCE.md`, `.gitignore` |
| 4 | Python on the Mac | **Pending: Aryaman to run one command** (below). Plan a stdlib sampler either way | § Python |
| 5 | Without-replacement founder samples, truth from the remainder, n = 100/300/1000, remainder ≥ 1,500 | Yes (method + indicative numbers) | § Validation design |
| 6 | Report decisive vs no-clear-truth sizes + a 0.95 sensitivity | Yes (indicative, exploratory) | § Validation design |
| 7 | Frame by event counts | Yes | § Validation design |
| 8 | Hunch: same image, different headline only; no `winner`/`significance` as truth | Yes (protocol) | § Hunch study |

### 1. Holdout

The reviewer read the holdout file at 5.7 MB while the download was still running. The finished file has the full size OSF lists (14,174,776 bytes) and ends with a newline. Even so, it is **unused**, as decided. `SOURCE.md` marks it "unused".

### 2. Randomization erratum

- The 2024 Author Correction (*Scientific Data* 11:765) asks causal analyses to omit every experiment **from 25 June 2013 through the end of 10 January 2014**. That's about 7,004 tests (22%).
- The correction says a `problem` variable was added to the main data file. The archive site calls it `randomization_imbalace_risk`. **Neither exists in the public OSF files.** I checked the header: `'', created_at, updated_at, clickability_test_id, excerpt, headline, lede, slug, eyecatcher_id, impressions, clicks, significance, first_place, winner, share_text, square, test_week`. No list of affected test IDs is published either.
- **Rule implemented:** drop a whole test if any package's `created_at` date falls between 2013-06-24 and 2014-01-11 inclusive. That's the official window plus one day on each side, because the timestamp's timezone is undocumented.
- **Exploratory:** 1,057 of 4,873 tests dropped (1,050 under the exact window). 3,816 tests and 18,362 packages are kept. No test straddles the window edge.
- **Confirmatory:** the drop count will be reported by the final run. I haven't parsed the file.
- If an official per-test list turns up later, it replaces this rule in one function, and the change gets recorded.

### 3. Files

- `data/upworthy/SOURCE.md`: URL, download date, licence (CC BY 4.0), the citation and the correction, plus each file's size and SHA-256.
- `.gitignore`: ignores `data/*` and `workspace/` but keeps `data/upworthy/SOURCE.md`. Tested in a scratch git repo: only `SOURCE.md` and `.gitignore` show as untracked. The portfolio root is not a git repo.

### 4. Python

- The shell I use is a Linux VM on the Mac with **Python 3.10.12**, which has no `random.binomialvariate`. The Mac's own `python3` is unknown. **Aryaman: please run** `python3 -c "import sys,random;print(sys.version, hasattr(random,'binomialvariate'))"` in Terminal.
- **Plan either way:** `stats.py` ships stdlib samplers that work on 3.10+, so the results don't depend on the Python version:
  - a binomial sampler, by inversion for small n·p and a normal-approximation fallback (tested against mean and variance);
  - a hypergeometric sampler, by sequential draw without replacement (tested against its exact mean).
- The CP0 probe already uses the sequential hypergeometric draw.

### 5–7. Validation design (fake-winner study)

**Unit:** one same-image, different-headline pair per test, chosen with a fixed seed. Pairs inside a test share arms, so using every pair would count the same arm twice.

**Per arm, for each n:**
- draw n impressions **without replacement**;
- the arm's clicks split hypergeometrically between the founder sample (n) and the remainder (N − n);
- **truth comes from the remainder only**, and the judge and the naive rule see only the sample;
- a pair is eligible only if both remainders have at least 1,500 impressions.

**Indicative numbers:** exploratory split, after the erratum exclusion, one seed. These are not results; the frozen numbers come from the confirmatory run at CP3.

| n per arm | Clicks per arm in the sample (median; p10–p90) | Eligible pairs | Decisive truth (P ≥ 0.99 or ≤ 0.01) | No clear truth | Decisive at 0.95 (sensitivity) |
|---|---|---|---|---|---|
| 100 | 1 (0–3) | 1,968 | 375 (19%) | 1,593 | 680 (35%) |
| 300 | 3 (0–8) | 1,962 | 353 (18%) | 1,609 | 661 (34%) |
| 1000 | 10 (3–23) | 1,687 | 259 (15%) | 1,428 | 522 (31%) |

**What this means:**
- **B2B framing (point 7):** kept packages have a median CTR of 1.11% (IQR 0.67–1.75%), about 3,100 impressions and about 37 clicks per arm. So n = 1000 means about 10 events per arm. That's like a test sending about 250 emails per arm at a 4% reply rate. n = 100 and n = 300 mean 1 and 3 events per arm. Tables and `VALIDATION.md` will lead with events per arm, and give impressions second.
- **Selection bias (point 6):** only 15–19% of pairs have a decisive truth at 0.99, so the decisive set is mostly large true gaps. That flatters the naive picker. `VALIDATION.md` will:
  - report results on both sets;
  - give the sizes of both sets;
  - repeat everything at a 0.95 threshold;
  - say plainly that "wrong-pick rate on decisive pairs" understates how often naive picking misleads.

  On no-clear-truth pairs, the headline metric is "**declared a winner when the data can't support one**", for the naive rule versus the judge.

### 8. AI-hunch study

- **Pairs:** same image, different headline, decisive on the full data at P ≥ 0.99 or ≤ 0.01. Here the full data is fine, because the model never sees counts.
- **Sample:** at most 200 confirmatory pairs; development uses exploratory pairs. Headlines only, in seeded random order, with each pair shown once.
- **Measures:** accuracy with a Wilson CI against 50%, and position bias (the share of "first" answers).
- **Truth:** `winner`, `significance` and `first_place` are **never** used as truth. They may be cross-checked against our truth, and agreement reported. Staff's notes say `significance` is not a statistical-significance estimate.
- **Scale:** the exploratory split has 17,377 same-image, different-headline pairs across 1,989 kept tests. The reviewer's 20,543 was counted before the erratum exclusion.

## Model access (subagents, no spend)

- **Agent mechanism:** a Haiku subagent (Agent tool, `model: haiku`) runs in this chat. A trivial probe reported **71,506 total tokens**, which is about $0.01 API-equivalent at P2's 90/10 blend. Usage comes back as one total with no input/output split, so the 90/10 blend from P2's `model_prices.json` is the stated assumption. **Sonnet has not been probed.** It uses the same mechanism, and I'll confirm it on the first CP3 batch.
- **Fixed overhead:** each subagent call costs about 70k tokens before any work. So the hunch study batches about 50 pairs per call, which is about 4 calls per model per run.
- **API-equivalent estimate**, development run plus final run:

  | Model | Hunch study | Notes |
  |---|---|---|
  | Haiku | ≈ $0.08 | |
  | Sonnet | ≈ $1.7 | |
  | Drafter + memo (about 8 calls, any model) | ≈ $0.5–2 | |

  Total ≈ $2.3–3.8, under the $4 stop. These are equivalents, not charges.
- **Project agent files won't be used here.** `.claude/agents/*.md` with `model:` are only picked up by Claude Code on the Mac. In this chat the model is chosen per Agent call. I'll still write the agent files so the workflow runs in Claude Code later, and the prompts will be identical.
- **No `ANTHROPIC_API_KEY`**, none needed. **Firecrawl:** 0 credits used.

## Estimates and cuts

| Phase | Estimate |
|---|---|
| CP1 design (schema, rule, decidability method, beliefs, memo mock, protocol) | ~2 h |
| CP2 core + ≥30 tests + A/A calibration | ~5 h |
| CP3 validation (exploratory dev, one confirmatory run, hunch study) | ~3 h |
| CP4 3-week lemlist demo + 3 memos | ~3 h |
| CP5 README, skill, Loom outline, status lines | ~2 h |
| **Total** | **~15 h, about 2 focused days** |

**Cut first if over budget:** memo.html polish, then the export-mapping stubs, then the hunch-study size (minimum 100 pairs), then the n-grid (keep 100 and 1000). Never cut the lock, the integrity checks, the number guard or the held-out discipline.

## Answers to the reviewer's questions

- **Source and licence:** OSF project osf.io/jd64p, folder `upworthy-archive-datasets/`, fetched through `osf.io/download/<id>` (which redirects to OSF's Oracle Cloud storage), on 18 Nov 2026. CC BY 4.0, as stated on the archive's documentation page. I haven't checked the licence field on the OSF project separately.
- **Was the confirmatory split opened?** By me: download, byte size, SHA-256 and `wc -l` only. Not parsed, and no outcome read. The reviewer's interim check computed row and test counts and an aggregate median CTR. Both accesses are logged in `validation/SPLIT.lock` (sha256 `57d0c6b5…`).

## Commands to reproduce

```
cd projects/03-growth-bet-desk/data/upworthy
sha256sum *.csv *.py                       # compare with SOURCE.md
python3 -I ../../validation/cp0_explore_probe.py upworthy-archive-exploratory-packages-03.12.2020.csv
```

The probe reads only the exploratory file and runs in under 1 s. Its output is the source of every number in §§2 and 5–8.

## What I'm unsure about

- The erratum rule is a date window, not the authors' flag. The official guidance gives exactly that window, but a per-test flag might drop fewer tests.
- `created_at`'s timezone is undocumented, hence the ±1-day buffer. It changes the exploratory drop by 7 tests.
- The decisive-truth threshold of 0.99 on the remainder leaves only about 260–375 decisive pairs per n in exploratory. Confirmatory is about 4.7× larger, so roughly 1,200–1,700 are expected there.
- Sonnet subagent availability and its token overhead are unconfirmed.

## For the reviewer to check

1. Is the date-window exclusion, with ±1 day and dropping the whole test, acceptable in place of the missing flag column?
2. One pair per test, chosen with a seed: or would you rather use all pairs with test-clustered CIs?
3. Should a pair need a minimum number of remainder **clicks**, as well as ≥ 1,500 impressions, for its truth to count?
4. Is the "API-equivalent $" framing, with no actual spend, acceptable for the $5 guard and the README cost table?
5. Are the `.gitignore` exception for `SOURCE.md` and the `SPLIT.lock` access log OK?
