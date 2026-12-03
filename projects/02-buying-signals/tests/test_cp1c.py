"""CP1c: for a custom profile the quick-review card, replies, label reasons and note themes come from the target's rules
(quick_review), and collection comes from its collection_plan. Classic (lemlist) behaviour is unchanged. Synthetic target
'acme-hiring' on reserved .example domains (see test_generalise.py); no real company or person."""
import copy
import json
import unittest
from pathlib import Path

import test_generalise as g   # module import: its test classes are not collected twice
import desk

HERE = Path(__file__).resolve().parent
QR = {
    "replies": {"keep": ["keep", "good_fit"], "keep star": ["keep", "excited"], "reject not_my_role": ["reject", "not_my_role"],
                "reject visa_or_location": ["reject", "visa_or_location"], "reject other": ["reject", "other"], "not sure": None},
    "label_reasons": {"keep": ["good_fit", "excited"], "reject": ["not_my_role", "visa_or_location", "other"]},
    "note_themes": {"agency_like": {"pattern": r"\bagency\b|\bservices\b", "hint": "Notes call it agency-like: check the agency class."}},
    "card_lines": ["signal", "company", "fit"],
}
PLAN = {"steps": [
    {"id": "roles_india", "signal_type": "role_match", "tool": "jobs_search", "queries": ["GTM Engineer", "Growth Engineer"],
     "params": {"location": "India", "posted_within_days": 30}, "max_credits": 40},
    {"id": "funding_reports", "signal_type": "funding", "tool": "firecrawl_search", "queries": ["seed round report"], "max_credits": 6}],
    "posting_checks": {"tool": "firecrawl_scrape", "max_credits": 20}}
RULES = copy.deepcopy(g.RULES)
RULES["quick_review"] = QR
RULES["collection_plan"] = PLAN


class Profile(g.Base):
    rules = RULES

    def ranked_run(self):
        self.start()
        self.ingest([g.row("ai.example", "GTM Engineer", "role_match", "https://ai.example/jobs/1")])
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/1",
                        "fit": [{"rule": "category_ai_b2b", "quote": "We build AI agents that help sales teams close more deals"},
                                {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
                                {"rule": "first_gtm_engineer", "quote": "You will be the first GTM engineer on our small team"}],
                        "hook": "You will be the first GTM engineer",
                        "signals": [{"source_url": "https://ai.example/jobs/1", "quote": "GTM Engineer to build our outbound automation stack"}]}])
        g.cli("score", "--run", g.RUN)


class TestQuickReviewFromRules(Profile):
    def test_review_queue_works_and_card_lines_come_from_rules(self):
        self.ranked_run()
        out = g.cli("review", "--run", g.RUN, "--queue")[1]
        lines = out["card_text"][0].split("\n")
        self.assertTrue(lines[0].startswith("**Ai** (ai.example)"))
        self.assertEqual([l.split(":")[0] for l in lines[1:]], ["Signal", "Company", "Fit"])
        self.assertIn("'GTM Engineer'", lines[1])                       # custom signal line names the role title
        self.assertIn("first_gtm_engineer", lines[3])
        self.assertNotIn("Tools:", out["card_text"][0])

    def test_replies_and_label_reasons_come_from_rules(self):
        self.ranked_run()
        code, out = g.cli("review-answer", "--run", g.RUN, "--domain", "ai.example", "--reply", "reject too_large",
                          "--reviewer", "Test Reviewer", expect=None)
        self.assertNotEqual(code, 0)
        self.assertIn("reject not_my_role", json.dumps(out))             # the prompt lists the target's replies
        g.cli("review-answer", "--run", g.RUN, "--domain", "ai.example", "--reply", "2", "--reviewer", "Test Reviewer")  # '2' = keep star
        led = desk.Ledger(g.T)
        try:
            self.assertEqual((led.one("SELECT label, reason_code FROM labels")[:]), ("keep", "excited"))
        finally:
            led.db.close()
        code, out = g.cli("label", "ai.example", "reject", "--reason", "too_large", "--reviewer", "T", expect=None)
        self.assertNotEqual(code, 0)
        self.assertIn("not_my_role", json.dumps(out))

    def test_note_themes_come_from_rules(self):
        self.ranked_run()
        g.cli("review-answer", "--run", g.RUN, "--domain", "ai.example", "--reply", "not sure", "--note", "feels like an agency",
              "--reviewer", "Test Reviewer")
        led = desk.Ledger(g.T)
        try:
            led.db.execute("INSERT INTO review_skips(run_id, domain, note, reviewer, created_at) VALUES(?,?,?,?,?)",
                           (g.RUN, "other.example", "IT services shop", "Test Reviewer", desk.now()))   # TEST: a second note
            led.db.commit() if led.db.in_transaction else None
            hints = desk.note_hints(led)
        finally:
            led.db.close()
        self.assertEqual([h["theme"] for h in hints], ["agency_like"])


class TestClassicUnchanged(unittest.TestCase):
    def test_classic_review_config_is_the_old_constants(self):
        p = HERE / "fixtures" / "rules_v1.json"
        if not p.exists():
            self.skipTest("classic fixture rules are git-ignored")
        cfg = desk.review_config(json.loads(p.read_text()))
        self.assertEqual(cfg["prompt"], desk.REVIEW_PROMPT)
        self.assertEqual(cfg["replies"], desk.REVIEW_REPLIES)
        self.assertEqual(cfg["reasons"], desk.LABEL_REASONS)
        self.assertEqual(cfg["themes"], desk.NOTE_THEMES)
        self.assertEqual(cfg["card"], ["why", "tools", "signal", "company"])


class TestValidation(g.Base):
    def refused(self, rules):
        Path(self.rules_path).write_text(json.dumps(rules), encoding="utf-8")
        code, out = g.cli("init", "--rules", self.rules_path, expect=None)
        self.assertNotEqual(code, 0)
        return json.dumps(out)

    def test_reply_reason_must_be_a_label_reason(self):
        bad = copy.deepcopy(RULES)
        bad["quick_review"]["replies"]["reject size"] = ["reject", "too_large"]
        self.assertIn("too_large", self.refused(bad))

    def test_unknown_card_line_refused(self):
        bad = copy.deepcopy(RULES)
        bad["quick_review"]["card_lines"] = ["signal", "horoscope"]
        self.assertIn("horoscope", self.refused(bad))

    def test_collection_steps_need_max_credits(self):
        bad = copy.deepcopy(RULES)
        del bad["collection_plan"]["steps"][0]["max_credits"]
        self.assertIn("max_credits", self.refused(bad))


class TestCollectionPlan(Profile):
    def test_collection_plan_command_lists_steps_and_total(self):
        self.start()
        out = g.cli("collection-plan")[1]
        self.assertEqual([s["id"] for s in out["steps"]], ["roles_india", "funding_reports"])
        self.assertEqual(out["max_credits_total"], 66)                    # 40 + 6 + 20 posting checks
        self.assertEqual(out["credit_guard"], 300)
