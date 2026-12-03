"""'keep but': a keep with a one-line concern and a concern theme (from quick_review.note_themes, or 'other').
It is a keep for tiers, CRM and learning; the concern shows on DESK.md, later review cards and brief-context; and
propose-rules may offer (never apply) a penalty-softening proposal when >= 2 kept accounts share a theme tied to a penalty.
Synthetic target 'acme-hiring' on reserved .example domains only."""
import copy
import json
import unittest
from pathlib import Path

import test_generalise as g
import test_cp1c as c1
import desk

RULES = copy.deepcopy(c1.RULES)
RULES["quick_review"]["note_themes"]["too_senior"] = {"pattern": r"\bsenior\b|\byears\b", "hint": "Seniority came up in notes.",
                                                      "penalties": ["seniority_senior", "seniority_leadership"]}
RULES["quick_review"]["note_themes"]["visa"] = {"pattern": r"\bvisa\b", "hint": "Visa came up in notes."}
SENIOR = {"rule": "seniority_senior", "quote": "You have 5+ years of experience in GTM engineering"}
FIT_AI = [{"rule": "category_ai_b2b", "quote": "We build AI agents that help sales teams close more deals"},
          {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
          {"rule": "stage_a_b", "quote": "We raised our Series A led by a large fund"},
          {"rule": "first_gtm_engineer", "quote": "You will be the first GTM engineer on our small team"},
          {"rule": "gtm_stack_named", "quote": "We use Clay and n8n for our GTM workflows"}, SENIOR]
FIT_BETA = [{"rule": "category_gtm_tool", "quote": "We sell GTM automation tooling to revenue teams at startups"},
            {"rule": "stage_seed_c", "quote": "We closed a seed round to grow our team in Bengaluru"},
            {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
            {"rule": "gtm_stack_named", "quote": "We use Clay and n8n for our GTM workflows"}, SENIOR]
WHO = "Test Reviewer"


class KeepBut(g.Base):
    rules = RULES

    def j(self, name, obj):
        p = Path(self.tmp.name) / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return str(p)

    def ranked(self):
        self.start()
        self.ingest([g.row("ai.example", "GTM Engineer", "role_match", "https://ai.example/jobs/1"),
                     g.row("beta.example", "Growth Engineer", "role_match", "https://beta.example/jobs/1", days_ago=3)])
        sig = "GTM Engineer to build our outbound automation stack"
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/1", "fit": FIT_AI, "hook": "You will be the first GTM engineer",
                        "signals": [{"source_url": "https://ai.example/jobs/1", "quote": sig}]},
                       {"domain": "beta.example", "source_url": "https://beta.example/jobs/1", "fit": FIT_BETA, "hook": "We sell GTM automation tooling to revenue teams",
                        "signals": [{"source_url": "https://beta.example/jobs/1", "quote": sig}]}])
        g.cli("score", "--run", g.RUN)
        g.cli("skeptic", "--run", g.RUN, self.j("sk.json", {"reviews": [{"domain": d, "verdict": "keep", "note": "ok"}
                                                                         for d in ("ai.example", "beta.example")]}))
        g.cli("score", "--run", g.RUN)
        g.cli("angles", "--run", g.RUN, self.j("an.json", {"angles": [{"domain": "ai.example", "angle_id": "proof-a", "reason": "r"},
                                                                       {"domain": "beta.example", "angle_id": "no_angle", "reason": "r"}]}))

    def answer(self, domain, reply, note=None, theme=None, expect=0):
        args = ["review-answer", "--run", g.RUN, "--domain", domain, "--reply", reply, "--reviewer", WHO]
        args += ["--note", note] if note is not None else []
        args += ["--theme", theme] if theme else []
        return g.cli(*args, expect=expect)[1]

    def label(self, domain):
        led = desk.Ledger(g.T)
        try:
            return dict(led.one("SELECT label, reason_code, note, concern_theme FROM labels WHERE domain=? ORDER BY id DESC", (domain,)))
        finally:
            led.db.close()

    def totals(self):
        led = desk.Ledger(g.T)
        try:
            return {r["domain"]: desk.Decimal(r["total"]) for r in led.q("SELECT domain, total FROM scores WHERE run_id=?", (g.RUN,))}
        finally:
            led.db.close()


class TestRecording(KeepBut):
    def test_keep_but_records_keep_note_and_theme_from_the_note(self):
        self.ranked()
        out = self.answer("ai.example", "keep but", "asks for 5 years, I have less")
        self.assertEqual(out["concern_theme"], "too_senior")
        self.assertEqual(self.label("ai.example"), {"label": "keep", "reason_code": "good_fit",
                                                    "note": "asks for 5 years, I have less", "concern_theme": "too_senior"})

    def test_keep_star_but_is_an_excited_keep(self):
        self.ranked()
        self.answer("ai.example", "keep star but", "on-site in another country", theme="visa")
        self.assertEqual(self.label("ai.example")["reason_code"], "excited")
        self.assertEqual(self.label("ai.example")["concern_theme"], "visa")

    def test_unmatched_concern_is_other(self):
        self.ranked()
        self.answer("ai.example", "keep but", "the product page is thin")
        self.assertEqual(self.label("ai.example")["concern_theme"], "other")

    def test_concern_needed_and_theme_checked(self):
        self.ranked()
        self.assertIn("concern", json.dumps(self.answer("ai.example", "keep but", expect=2)))
        self.assertIn("horoscope", json.dumps(self.answer("ai.example", "keep but", "x y z", theme="horoscope", expect=2)))
        self.assertIn("one line", json.dumps(self.answer("ai.example", "keep but", "a\nb", expect=2)))

    def test_plain_keep_has_no_theme(self):
        self.ranked()
        self.answer("ai.example", "keep")
        self.assertIsNone(self.label("ai.example")["concern_theme"])


class TestCountsAsKeepAndShows(KeepBut):
    def test_tiers_crm_and_learning_treat_it_as_a_keep(self):
        self.ranked()
        t = self.totals()
        self.assertTrue(40 <= t["beta.example"] < 50, t)                 # worth a look
        self.answer("beta.example", "keep but", "seed stage, 5 years asked")
        crm = g.cli("crm-propose", "--run", g.RUN)[1]
        diff = json.loads(Path(crm["file"]).read_text(encoding="utf-8"))
        self.assertIn("beta.example", [o["domain"] for o in diff["ops"]])  # a kept worth-a-look account goes to the CRM diff
        led = desk.Ledger(g.T)
        try:
            self.assertEqual(desk.latest_labels(led)["beta.example"]["label"], "keep")
        finally:
            led.db.close()

    def test_concern_inline_on_desk_md(self):
        self.ranked()
        self.answer("ai.example", "keep but", "asks for 5 years")
        g.cli("render", "--run", g.RUN)
        md = (Path(self.tmp.name) / g.T / "runs" / g.RUN / "DESK.md").read_text(encoding="utf-8")
        line = [l for l in md.splitlines() if "ai.example" in l and l.startswith("|")][0]
        self.assertIn("**kept, but** (Test Reviewer, too_senior): “asks for 5 years”", line)

    def test_concern_on_a_later_review_card(self):
        self.ranked()
        self.answer("ai.example", "keep but", "asks for 5 years")
        led = desk.Ledger(g.T)
        try:
            rules = desk.run_rules(led, g.RUN)
            row = desk.stored(led, g.RUN)["ai.example"]
            lines = desk.card_lines(desk.review_card(led, g.RUN, "ai.example", row, rules))
        finally:
            led.db.close()
        self.assertEqual(lines[-1], "Concern: kept, but (Test Reviewer, too_senior): “asks for 5 years”")

    def test_brief_context_carries_the_concern(self):
        self.ranked()
        self.answer("ai.example", "keep but", "asks for 5 years")
        out = g.cli("brief-context", "--domain", "ai.example")[1]
        self.assertEqual(out["label"], "keep")
        self.assertEqual(out["concern"], {"theme": "too_senior", "note": "asks for 5 years", "reviewer": WHO})
        self.assertIsNone(g.cli("brief-context", "--domain", "beta.example")[1]["concern"])


class TestSofteningProposal(KeepBut):
    def test_two_kept_concerns_on_a_penalty_offer_a_softening_with_replay(self):
        self.ranked()
        self.answer("ai.example", "keep but", "asks for 5 years")
        self.answer("beta.example", "keep but", "wants a senior person")
        out = g.cli("propose-rules")[1]
        soft = [p for p in out["proposals"] if p["change"] == "soften_penalty"]
        self.assertEqual(len(soft), 1, out)
        p = soft[0]
        self.assertEqual((p["penalty"], p["from"], p["to"], p["theme"]), ("seniority_senior", -12, -6, "too_senior"))
        self.assertEqual(p["basis"], ["ai.example", "beta.example"])
        self.assertIn("flips", p["preview"])
        led = desk.Ledger(g.T)
        try:
            self.assertEqual(led.active_version(), 1)                       # never applied automatically
        finally:
            led.db.close()
        g.cli("apply-rule", p["id"])                                         # only an explicit apply changes the rules
        led = desk.Ledger(g.T)
        try:
            pen = {x["id"]: x["points"] for x in led.rules()["fit"]["penalties"]}
        finally:
            led.db.close()
        self.assertEqual(pen["seniority_senior"], -6)

    def test_one_concern_or_an_unlinked_theme_offers_nothing(self):
        self.ranked()
        self.answer("ai.example", "keep but", "asks for 5 years")
        self.answer("beta.example", "keep but", "visa line", theme="visa")
        out = g.cli("propose-rules")[1]
        self.assertFalse([p for p in out["proposals"] + out["low_confidence"] if p["change"] == "soften_penalty"])

    def test_theme_penalties_must_exist(self):
        bad = copy.deepcopy(RULES)
        bad["quick_review"]["note_themes"]["too_senior"]["penalties"] = ["no_such_penalty"]
        Path(self.rules_path).write_text(json.dumps(bad), encoding="utf-8")
        code, out = g.cli("init", "--rules", self.rules_path, expect=None)
        self.assertNotEqual(code, 0)
        self.assertIn("no_such_penalty", json.dumps(out))


class TestClassic(unittest.TestCase):
    def test_classic_replies_include_keep_but(self):
        cfg = desk.review_config({"signals": {"types": {}}})
        self.assertEqual(cfg["replies"]["keep but"], ("keep", "good_fit"))
        self.assertIn("keep but", cfg["prompt"])
        self.assertIn("keep but", cfg["but_replies"])
