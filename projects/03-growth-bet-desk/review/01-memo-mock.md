# Monday memo: layout mock (CP1)

Everything in `{{fact:...}}` is filled in by code from `facts.json`. The prose shown is placeholder. The model writes it at render time, and the number guard fails the render if it contains any digit outside `<<copy>>` blocks. The facts below are invented placeholders for layout only. **SIMULATED** sections are stamped as such.

---

# lemlist growth desk · week of {{fact:week_label}}

**This week: {{fact:n_verdicts}} verdict, {{fact:n_belief_changes}} belief change, {{fact:n_bets_ready}} bet ready for your approval.**

## 1. What changed in the market
No new market evidence this week. *(Or, for each new or changed P1 finding: its ID, a one-line summary, and a receipt link to the P1 brief section.)*

## 2. Last bet's verdict · `SIMULATED (truth known)`
**{{fact:last_bet_title}}: no reliable difference.** Choose on cost or brand. The belief stays unresolved.
- Chance B is actually worse: {{fact:p_b_worse_pct}}
- Expected cost of being wrong: {{fact:el_per_1000}} replies per 1,000 contacts

> **Caught a fake winner.** At the interim look, B was ahead {{fact:interim_b_events}} replies to {{fact:interim_a_events}}. The desk said "not yet". With the full sample there was no reliable difference. On real archive data, naive picking at this size was wrong {{fact:val_naive_wrong_pct}} of the time ([how we know](#how-we-know)).

## 3. What we believe now
| Belief | Scope | Status | Changed |
|---|---|---|---|
| Predictable-bill message beats database-size message | B2B SaaS, 2–20 reps · cold email · {{fact:b2_period}} | **unresolved** (was hypothesis) | this week, approved {{fact:b2_approved_at}} |
| Branching beats database as the hero claim | homepage · {{fact:b1_period}} | hypothesis | — |

## 4. This week's bet (needs your approval)
**{{fact:new_bet_title}}**
- Hypothesis: ... Evidence: `human-support-is-the-wedge` (P1)
- A (control): <<copy>>"..."<</copy>>
- B (challenger): <<copy>>"..."<</copy>>
- Chance this test gives an answer: {{fact:new_bet_p_answer_pct}} · weeks needed: {{fact:new_bet_weeks}} · baseline {{fact:new_bet_baseline_pct}} (**ASSUMED**)
- Locked rule: switch only if the chance B is better is at least {{fact:rule_p_switch_pct}} and guardrails pass. Judged at {{fact:rule_checkpoints}}.
- Approve: `betdesk.py --target lemlist approve --bet {{fact:new_bet_id}} --hash {{fact:new_bet_hash}}`
- Refused this week: {{fact:refused_bet_title}}. Chance of an answer is only {{fact:refused_p_answer_pct}}. Fix: {{fact:refused_fix}}.

<details id="how-we-know"><summary>How we know</summary>

- **Statistics:** Beta(1,1) per arm. P(B>A) is computed in closed form. Expected loss is in closed form. The 90% interval of the difference is {{fact:cri_low}} to {{fact:cri_high}}.
- **Integrity:** SRM p = {{fact:srm_p}} · contamination {{fact:contam_pct}} · duplicates {{fact:dup_n}} · unknown IDs {{fact:unknown_n}} · outcome lag elapsed: {{fact:lag_ok}}
- **Calibration:** the A/A false-switch rate with this schedule is {{fact:aa_false_switch_pct}} (`SIMULATED`).
- **Validation:** real Upworthy archive, confirmatory split, frozen hash {{fact:val_hash_short}}. Naive wrong {{fact:val_naive_wrong_pct}}; the desk spoke on {{fact:val_judge_speak_pct}} and was wrong {{fact:val_judge_wrong_pct}} of those.
- **AI hunch** (never used in verdicts): measured accuracy {{fact:hunch_sonnet_acc_pct}}.
- **Run cost:** {{fact:tokens}} tokens ≈ {{fact:api_equiv_usd}} API-equivalent (no actual charge; Claude Code subagents).
- **Honest limits:** outcomes are simulated; the archive is US consumer media from 2013–15; no live test; one reviewer.
</details>
