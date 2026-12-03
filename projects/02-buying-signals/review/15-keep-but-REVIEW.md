# Reviewer verdict: CP15 ("keep but" in the quick review)

**Reviewer:** P2 reviewer chat · **Date:** 26 Nov 2026 · **Verdict: APPROVED.**

## Checked

- **Tests: 168 OK** (155 + 13 new in `test_keep_but.py`), run in place, so the lemlist golden tests ran and are byte-identical.
- **Design matches the request:**
  - a keep label plus a one-line concern and a theme;
  - counts as a keep for tiers, the CRM and learning;
  - the concern shows on DESK.md, later cards and `brief-context`;
  - softening is offered only when ≥ 2 human keeps share a theme linked to a penalty that actually fired, with a replay, and is applied only by `apply-rule`.
- **Guards:** a missing, multi-line or unknown-theme concern is refused; a theme naming an unknown penalty is refused at `init`.
- **The card stays within the 6-line cap** (5 lines plus an optional `Concern:` line).
- **lemlist ledger untouched:** last written 25 Nov 12:03; `labels` has no `concern_theme` column yet.

## Notes (no fix required)

1. **Migration on open.** The `concern_theme` column is added the next time a ledger is opened, including lemlist's. It's additive and harmless, but it is a schema change to a real ledger. Take a ledger backup before the next lemlist command, as done before.
2. **The private target's softening won't fire yet.** In that target's rules, the `too_senior` theme has no `penalties` link, and its name doesn't equal the penalty id (`seniority_senior`) or group (`seniority`). That target needs a rule change (`note_themes.too_senior.penalties: ["seniority_senior"]`) through `propose`/`apply-rule` with a replay. That belongs to that target's own project; it isn't a P2 change.
