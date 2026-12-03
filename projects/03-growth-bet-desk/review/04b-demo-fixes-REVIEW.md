# Reviewer: CP4b demo fixes (18 Nov 2026)

**Verdict: APPROVED. Go to CP5.** All blocking and required items are fixed, and each one is backed by a test.

## Verified by the reviewer

- **Tests:** 69 pass (re-run independently).
- **Memo 3:** the NO_RELIABLE_DIFFERENCE verdict block is present, along with:
  - the **two-look line** ("Interim: B ahead 45–34 · Final: B ahead 93–80 · no reliable difference at either look"; truth: no difference);
  - the fake-winner panel with the gap chance (34%) first and the archive context line second;
  - the canonical B2 statement, marked "change proposed", with the approve-by-hash command.
- **Memo 2:**
  - "1 checkpoint result (keep running), 0 verdicts";
  - "keep running (not a verdict)";
  - the forecast chance (45%) as the second bullet;
  - the panel order: 26% gap chance, then the archive context, then the seed disclosure (15 seeds tried, 14.4% A/A base rate).
- **"Honest limits"** varies correctly: "no outcomes yet" in memo 1, SIMULATED in memos 2 and 3.
- **The seed criterion was fixed before the search:** `choose_seed.py` SHA-256 `b03476b4…e16a`, which matches both `choose_seed.sha256` and `demo_seed.json`.
- **`beliefs-replay`:** `"differences": []`.
- **Model prose** is now limited to market evidence. Belief statements and headlines are code.

## One non-blocking fix for CP5

**The bet no longer visibly matches its belief.** The redrafted hypothesis reads "adding people and senders without rethinking their setup", but it tests **B2 "predictable-bill message vs database-size message"**. Memo 3 then proposes B2 → unresolved, and a sharp founder will ask "why does that test settle *this* belief?"

**Fix by rendering, not by rerunning:**
- under each bet's hypothesis, code prints "**Tests belief B2:** <canonical B2 statement>";
- at bet approval, `bet-new` prints the same pairing so the human approver judges the link.

Regenerate the memos (same ledger; no new outcomes or model calls needed). In the README, note that the bet ↔ belief link is a human judgement at approval.

## CP5 checklist (the final deliverable)

1. **README.md:**
   - **Founder pitch first:** the validation headline (about 1 in 8 against about 1 in 100), then the trade, then the refusal.
   - **The 3 memos** linked, with memo 3's two-look line quoted.
   - **How to run:** `run_demo.sh`, tests, `upworthy.py check`.
   - **Method:** the rule, calibration (0.95 → 0.97; false switch and false stop side by side; with-guardrails A/A 4.5%/5.0%), decidability, integrity checks, beliefs.
   - **Design decisions:** code judges and the model only drafts; prose was cut because it's a liability; placeholders prove origin, not correctness; the AI hunch is a ranking hint, not a verdict.
   - **A Clay hiring-criteria map:** systems thinking, AI vs fixed rules, human-in-the-loop, guardrails, cost-aware routing (Haiku vs Sonnet accuracy per $), defending choices.
   - **Honest limits:** simulated outcomes; Upworthy is consumer media from 2013–15; the hunch study may be affected by training data; the demo seed was chosen and disclosed; scripted approvals; no live test; one reviewer.
   - **Cost:** $1.80 API-equivalent, no charge.
   - **Attribution:** the Upworthy citation, CC BY 4.0, and the 2024 correction.
2. **CLAUDE.md:** the hard rules (mirroring P2's style). **The skill** `.claude/skills/growth-bet-desk/SKILL.md`: the weekly workflow.
3. **LOOM-OUTLINE.md (2 minutes)**, opening with memo 3's two-look line, "B looked ahead twice. It wasn't better. The desk never crowned it." Then:
   - the archive result;
   - the refused meetings bet;
   - the belief approval;
   - honest limits in one breath.
4. **Root status lines:** `README.md`, `CONTEXT.md`, `DECISIONS.md` (Project 3 built through CP5; nothing sent or published). Add one status line to `03-campaign-studio/BRIEF.md` saying it's superseded.
5. Write `review/05-final.md`, then stop for the final review.
