"""One end-to-end run on the synthetic custom target 'acme-hiring' (reserved .example domains; no real company or person):
ingest, prerank, evidence, score, skeptic packet + skeptic, angles, render with tiers, company-plan/snapshot, crm-propose
(proposal only, LocalCRM, never applied) and the review queue. Uses the name-free leader signal (an open leadership posting)."""
import copy
import json
import unittest
from pathlib import Path

import test_generalise as g
import test_cp1c as c1
import desk
import fetch

RULES = copy.deepcopy(c1.RULES)
sig = RULES["signals"]
sig["scored_types"] = ["role_match", "role_adjacent", "funding", "growth_leader_posting"]
sig["types"]["growth_leader_posting"] = sig["types"].pop("growth_leader_hired")
RULES["titles"]["types"]["growth_leader_posting"] = RULES["titles"]["types"].pop("growth_leader_hired")
RULES["fit"]["thresholds"] = {"min_fit_to_rank": 12, "min_fit_for_leader_signal": 20,
                              "min_fit_for_funding_without_other_signal": 25}

HOME = """# Ai

Ai builds AI agents that help B2B sales teams close more deals every quarter.
We are a team of 40 people across Bengaluru and Berlin today.
Ai raised a Series A round to grow the go-to-market team this year.
"""


class EndToEnd(g.Base):
    rules = RULES

    def j(self, name, obj):
        p = Path(self.tmp.name) / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return str(p)

    def test_full_custom_run(self):
        self.start()
        R = g.RUN
        out = self.ingest([
            g.row("ai.example", "GTM Engineer", "role_match", "https://ai.example/jobs/1"),
            g.row("ai.example", "Head of Growth", "growth_leader_posting", "https://ai.example/jobs/2"),
            g.row("beta.example", "Growth Engineer", "role_match", "https://beta.example/jobs/1", days_ago=3),
            g.row("gamma.example", "Talent Acquisition Recruiter", "role_match", "https://gamma.example/jobs/9")])
        self.assertEqual(out["added"], 3, out)            # recruiter title is a false positive, dropped at ingest
        pre = g.cli("prerank", "--run", R)[1]
        self.assertEqual(sorted(x["domain"] for x in pre["selected"]), ["ai.example", "beta.example"])
        fit_ai = [{"rule": "category_ai_b2b", "quote": "We build AI agents that help sales teams close more deals"},
                  {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
                  {"rule": "stage_a_b", "quote": "We raised our Series A led by a large fund"},
                  {"rule": "first_gtm_engineer", "quote": "You will be the first GTM engineer on our small team"},
                  {"rule": "gtm_stack_named", "quote": "We use Clay and n8n for our GTM workflows"}]
        self.evidence([
            {"domain": "ai.example", "source_url": "https://ai.example/jobs/1", "fit": fit_ai,
             "hook": "You will be the first GTM engineer",
             "signals": [{"source_url": "https://ai.example/jobs/1", "quote": "GTM Engineer to build our outbound automation stack"},
                         {"source_url": "https://ai.example/jobs/2",
                          "quote": "Head of GTM to lead our whole go-to-market engineering function"}]},
            {"domain": "beta.example", "source_url": "https://beta.example/jobs/1",
             "fit": [{"rule": "category_gtm_tool", "quote": "We sell GTM automation tooling to revenue teams at startups"},
                     {"rule": "stage_seed_c", "quote": "We closed a seed round to grow our team in Bengaluru"}],
             "hook": "We sell GTM automation tooling",
             "signals": [{"source_url": "https://beta.example/jobs/1", "quote": "You will build automations and AI agents for our GTM systems"}]}])
        g.cli("score", "--run", R)
        packet = g.cli("skeptic-packet", "--run", R)[1]
        self.assertTrue(packet)
        g.cli("skeptic", "--run", R, self.j("sk.json", {"reviews": [
            {"domain": "ai.example", "verdict": "keep", "note": "quotes hold"},
            {"domain": "beta.example", "verdict": "keep", "note": "quotes hold"}]}))
        sc = g.cli("score", "--run", R)[1]
        led = desk.Ledger(g.T)
        try:
            rows = {r["domain"]: dict(r) for r in led.q("SELECT domain, status, total FROM scores WHERE run_id=?", (R,))}
            bd = json.loads(led.one("SELECT breakdown FROM scores WHERE run_id=? AND domain='ai.example'", (R,))["breakdown"])
        finally:
            led.db.close()
        self.assertEqual(rows["ai.example"]["status"], "ranked")
        self.assertGreaterEqual(desk.Decimal(rows["ai.example"]["total"]), 50)          # worth attention
        tb = desk.Decimal(rows["beta.example"]["total"])
        self.assertTrue(40 <= tb < 50, rows)                                             # worth a look
        self.assertIn("growth_leader_posting", [s["type"] for s in bd["signals"]])
        g.cli("angles", "--run", R, self.j("an.json", {"angles": [
            {"domain": "ai.example", "angle_id": "proof-a", "reason": "if the first-hire line holds"},
            {"domain": "beta.example", "angle_id": "no_angle", "reason": "no proof piece fits a seed-stage tool company yet"}]}))
        # company snapshot (before the quick review)
        plan = g.cli("company-plan", "--run", R)[1]
        self.assertIn("ai.example", json.dumps(plan))
        raw = Path(self.tmp.name) / "home.md"
        raw.write_text(HOME, encoding="utf-8")
        snap = fetch.snapshot(g.T, R, raw, "https://ai.example/", g.DATE + "T10:00Z", "ai-home.md", page="company_home")["snapshot"]
        g.cli("company-snapshot", "--run", R, self.j("cs.json", {"accounts": [{
            "domain": "ai.example", "snapshot": snap,
            "size": {"quote": "We are a team of 40 people across Bengaluru and Berlin", "headcount_min": 40},
            "stage": {"quote": "Ai raised a Series A round to grow the go-to-market team", "stage": "series_a"}}]}))
        g.cli("render", "--run", R)
        md = (Path(self.tmp.name) / g.T / "runs" / R / "DESK.md").read_text(encoding="utf-8")
        self.assertIn("worth attention", md)
        self.assertIn("worth a look", md)
        self.assertIn("beta.example", md)
        self.assertNotIn("lemlist", md.lower())
        # CRM: proposal only (LocalCRM); nothing is applied
        crm = g.cli("crm-propose", "--run", R)[1]
        self.assertEqual(crm["ops"], 1)
        diff = json.loads(Path(crm["file"]).read_text(encoding="utf-8"))
        self.assertEqual(diff["backend"], "local")
        self.assertEqual([o["domain"] for o in diff["ops"]], ["ai.example"])             # worth a look stays out until kept
        self.assertIn("worth a look", json.dumps(crm["excluded"]))
        led = desk.Ledger(g.T)
        try:
            self.assertEqual(led.one("SELECT COUNT(*) n FROM audit WHERE action='crm-apply'")["n"], 0)
        finally:
            led.db.close()
        # quick review on the custom profile
        q = g.cli("review", "--run", R, "--queue")[1]
        doms = [c["domain"] for c in q["cards"]]
        self.assertEqual(doms, ["beta.example", "ai.example"])                         # closest to the line first
        self.assertIn("reject not_my_role", q["replies"])
        text = q["card_text"][1]
        self.assertIn("Size: “We are a team of 40 people", text)
        self.assertIn("Fit: ", text)
        self.assertNotIn("too_large", text + q["replies"])
        g.cli("review-answer", "--run", R, "--domain", "ai.example", "--reply", "keep", "--reviewer", "Test Reviewer")
        summ = g.cli("review-summary", "--run", R, "--reviewer", "Test Reviewer")[1]
        self.assertIn("Kept: 1", json.dumps(summ))
        # no personal data anywhere in the stored rows
        led = desk.Ledger(g.T)
        try:
            dump = json.dumps([dict(r) for r in led.q("SELECT * FROM signals")])
        finally:
            led.db.close()
        for bad in ("@", "linkedin.com/in/"):
            self.assertNotIn(bad, dump)


if __name__ == "__main__":
    unittest.main()
