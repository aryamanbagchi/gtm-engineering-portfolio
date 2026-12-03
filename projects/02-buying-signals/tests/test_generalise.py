"""CP1b: a target's rules can define its own signal types, title patterns, classes, penalties and gates.

Written BEFORE the code change. The synthetic target below ('acme-hiring', invented companies on example domains)
is a hiring-signal profile (any target whose 'signals' are job titles); it holds no real company or person.
lemlist's behaviour is guarded separately by test_golden.py (byte-identical outputs).
"""
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import desk  # noqa: E402

T = "acme-hiring"
RUN, DATE = "syn-2026-11-25", "2026-11-25"

RULES = {
    "target": T,
    "product_summary": "synthetic hiring-style profile for tests",
    "fit": {
        "max_points": 40,
        "rules": [
            {"id": "category_gtm_tool", "points": 12, "exclusive_with": ["category_ai_b2b"]},
            {"id": "category_ai_b2b", "points": 10, "exclusive_with": ["category_gtm_tool"]},
            {"id": "stage_a_b", "points": 10, "exclusive_with": ["stage_seed_c"]},
            {"id": "stage_seed_c", "points": 6, "exclusive_with": ["stage_a_b"]},
            {"id": "gtm_stack_named", "points": 6},
            {"id": "b2b_seller", "points": 6},
            {"id": "first_gtm_engineer", "points": 6, "exclusive_with": ["existing_gtm_team"]},
            {"id": "existing_gtm_team", "points": 4, "exclusive_with": ["first_gtm_engineer"]},
        ],
        "penalties": [
            {"id": "seniority_senior", "points": -12, "group": "seniority"},
            {"id": "seniority_leadership", "points": -20, "group": "seniority"},
        ],
        "thresholds": {"min_fit_to_rank": 12, "min_fit_for_sales_leader_hiring": 20,
                       "min_fit_for_funding_without_other_signal": 25},
        "size_exclusion": {"min_headcount": 1000, "reason_code": "too_large"},
    },
    "signals": {
        "max_points": 60,
        "scored_types": ["role_match", "role_adjacent", "funding", "growth_leader_hired"],
        "types": {
            "role_match": {"kind": "primary", "weight": 35, "half_life_days": 21, "max_age_days": 60, "type_cap": 40},
            "role_adjacent": {"kind": "primary", "weight": 12, "half_life_days": 21, "max_age_days": 60, "type_cap": 15,
                              "upgrade_to": "role_match", "upgrade_class": "gtm_engineering_work"},
            "funding": {"kind": "funding", "weight": 10, "half_life_days": 90, "max_age_days": 365, "type_cap": 15,
                        "stage_weight": {"series_a": 15, "series_b": 15, "seed": 10, "series_c": 10}},
            "growth_leader_hired": {"kind": "leader", "weight": 10, "half_life_days": 45, "max_age_days": 120, "type_cap": 10},
        },
        "multipliers": {"board_status_open": 1.0, "board_status_unverified": 0.8, "skeptic_downgrade": 0.5},
    },
    "titles": {
        "types": {
            "role_match": r"\b(gtm|growth|marketing)( automation)? engineer\b",
            "role_adjacent": r"\b(founder'?s office|growth (analyst|associate)|revops|marketing ops)\b",
            "growth_leader_hired": r"\b(head of growth|vp,? marketing|chief revenue officer)\b",
        },
        "false_positives": [
            ["global_trade_management", r"\b(oracle|sap)\b.*\bgtm\b|global trade management"],
            ["recruiting_role", r"\b(recruiter|talent acquisition|hrbp)\b"],
        ],
    },
    "classes": {
        "codes": ["gtm_engineering_work"],
        "drop": {"visa_blocked": "needs local work authorisation, no sponsorship, not remote-eligible",
                 "it_services_agency_staffing": "agency, IT services or staffing"},
    },
    "skeptic_reason_codes": ["skeptic_not_in_snapshot", "skeptic_not_gtm_engineering"],
    "score": {"attention_threshold": 50, "tiers": {"look_threshold": 40, "exclude_human_rejects": True, "show_not_sure_notes": True}},
    "angles": {"allowed_ids": ["proof-a", "proof-b"]},
    "exclusions_before_scoring": [],
    "domains": {"blocked_hosts": ["indeed.com"]},
    "run_limits": {"credit_guard": 300, "scrape_budget": 30},
}

PAGE = """# Example AI careers

We build AI agents that help sales teams close more deals every quarter.
Our customers are mid-market software companies across Europe and India.
We raised our Series A led by a large fund last month.
You will be the first GTM engineer on our small team.
We use Clay and n8n for our GTM workflows every day.
GTM Engineer to build our outbound automation stack from scratch.
We sell GTM automation tooling to revenue teams at startups.
Founder's Office (Growth) to run experiments with the founders.
You will build automations and AI agents for our GTM systems.
You have 5+ years of experience in GTM engineering roles.
Head of GTM to lead our whole go-to-market engineering function.
Applicants must be authorized to work in the US without visa sponsorship.
We closed a seed round to grow our team in Bengaluru.
"""


def cli(*args, expect=0):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = desk.main(["--target", T] + list(args))
    out = json.loads(buf.getvalue() or "{}")
    if expect is not None and code != expect:
        raise AssertionError("desk %s -> %s: %s" % (" ".join(args), code, json.dumps(out, indent=1)))
    return code, out


def row(domain, title, typ, url, days_ago=7, stage=None, status="open"):
    r = {"type": typ, "title": title, "company": domain.split(".")[0].title(), "domain": domain, "domain_source": "board",
         "source_url": url, "fetch_tool": "test", "fetched_at": DATE + "T00:00:00Z",
         "posted_at": "2026-11-%02d" % (25 - days_ago), "board_status": status}
    if stage:
        r["stage"] = stage
    return r


class Base(unittest.TestCase):
    rules = RULES

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("DESK_WORKSPACE")
        os.environ["DESK_WORKSPACE"] = self.tmp.name
        ev = Path(self.tmp.name) / T / "evidence"
        ev.mkdir(parents=True)
        (ev / "page.md").write_text(PAGE, encoding="utf-8")
        rp = Path(self.tmp.name) / "rules.json"
        rp.write_text(json.dumps(self.rules), encoding="utf-8")
        self.rules_path = str(rp)

    def tearDown(self):
        if self.old is None:
            os.environ.pop("DESK_WORKSPACE", None)
        else:
            os.environ["DESK_WORKSPACE"] = self.old
        self.tmp.cleanup()

    def start(self):
        cli("init", "--rules", self.rules_path)
        cli("run-start", "--run", RUN, "--date", DATE, "--fixture")

    def ingest(self, rows):
        p = Path(self.tmp.name) / "rows.json"
        p.write_text(json.dumps({"rows": rows}), encoding="utf-8")
        return cli("ingest", "--run", RUN, str(p))[1]

    def evidence(self, accounts, expect=0):
        p = Path(self.tmp.name) / "ev.json"
        for a in accounts:
            a.setdefault("snapshot", "evidence/page.md")
        p.write_text(json.dumps({"accounts": accounts}), encoding="utf-8")
        return cli("evidence", "--run", RUN, str(p), expect=expect)

    def results(self):
        led = desk.Ledger(T)
        try:
            return desk.evaluate(led, RUN, led.rules())
        finally:
            led.db.close()


class RulesDefinedTypes(Base):
    def test_rules_defined_signal_types_ingest_score_and_render(self):
        self.start()
        out = self.ingest([row("ai.example", "GTM Engineer", "role_match", "https://ai.example/jobs/1")])
        self.assertEqual(out["added"], 1, out)
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/1",
                        "fit": [{"rule": "category_ai_b2b", "quote": "We build AI agents that help sales teams close more deals"},
                                {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
                                {"rule": "stage_a_b", "quote": "We raised our Series A led by a large fund"},
                                {"rule": "first_gtm_engineer", "quote": "You will be the first GTM engineer on our small team"},
                                {"rule": "gtm_stack_named", "quote": "We use Clay and n8n for our GTM workflows"}],
                        "hook": "You will be the first GTM engineer",
                        "signals": [{"source_url": "https://ai.example/jobs/1",
                                     "quote": "GTM Engineer to build our outbound automation stack"}]}])
        r = self.results()["ai.example"]
        self.assertEqual(r["status"], "ranked", r["notes"])
        self.assertEqual(r["fit"], 38)
        self.assertEqual(r["signal"], Decimal("27.8"))   # 35 x 0.5^(7/21), board open
        cli("score", "--run", RUN)
        base = Path(self.tmp.name)
        (base / "sk.json").write_text(json.dumps({"reviews": [{"domain": "ai.example", "verdict": "keep", "note": "ok"}]}))
        cli("skeptic", "--run", RUN, str(base / "sk.json"))
        cli("score", "--run", RUN)
        (base / "an.json").write_text(json.dumps({"angles": [{"domain": "ai.example", "angle_id": "proof-a",
                                                               "reason": "if the first-hire line holds"}]}))
        cli("angles", "--run", RUN, str(base / "an.json"))
        code, out = cli("render", "--run", RUN)
        md = (Path(self.tmp.name) / T / "runs" / RUN / "DESK.md").read_text(encoding="utf-8")
        self.assertIn("**Ai** (ai.example)", md)
        self.assertNotIn("lemlist", md.lower())

    def test_unknown_signal_type_rejected_at_ingest(self):
        self.start()
        code, out = cli("ingest", "--run", RUN, self._rows([row("x.example", "GTM Engineer", "hiring_outbound", "https://x.example/1")]),
                        expect=None)
        self.assertNotEqual(code, 0)
        self.assertIn("type must be one of", json.dumps(out))

    def _rows(self, rows):
        p = Path(self.tmp.name) / "rows2.json"
        p.write_text(json.dumps({"rows": rows}), encoding="utf-8")
        return str(p)


class Titles(Base):
    def test_title_false_positive_global_trade_management(self):
        self.start()
        out = self.ingest([row("erp-shop.example", "Oracle GTM Functional QA Engineer", "role_match", "https://erp-shop.example/1"),
                           row("people.example", "GTM Recruiter", "role_match", "https://people.example/1")])
        codes = sorted(d["detail"] for d in out["dropped"])
        self.assertEqual(out["added"], 0)
        self.assertEqual(codes, ["global_trade_management", "recruiting_role"])

    def test_title_patterns_come_from_rules(self):
        self.start()
        out = self.ingest([row("a.example", "Founder's Office (Growth)", "role_match", "https://a.example/1"),
                           row("b.example", "SDR", "role_match", "https://b.example/1")])
        self.assertEqual(out["added"], 1)                       # SDR is not a target role here
        self.assertEqual([d["detail"] for d in out["dropped"]], ["not_a_target_role"])
        led = desk.Ledger(T)
        t = led.one("SELECT type FROM signals WHERE domain='a.example'")["type"]
        led.db.close()
        self.assertEqual(t, "role_adjacent")


class Adjacent(Base):
    def _setup(self, with_quote):
        self.start()
        self.ingest([row("ai.example", "Founder's Office (Growth)", "role_adjacent", "https://ai.example/jobs/2")])
        acct = {"domain": "ai.example", "source_url": "https://ai.example/jobs/2",
                "fit": [{"rule": "category_gtm_tool", "quote": "We sell GTM automation tooling to revenue teams"},
                        {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"}],
                "signals": [{"source_url": "https://ai.example/jobs/2",
                             "quote": "Founder's Office (Growth) to run experiments with the founders"}]}
        if with_quote:
            acct["classes"] = [{"code": "gtm_engineering_work", "quote": "You will build automations and AI agents for our GTM systems"}]
        self.evidence([acct])
        return self.results()["ai.example"]

    def test_adjacent_stays_adjacent_without_quote(self):
        r = self._setup(False)
        s = [x for x in r["signals"] if x.get("counted")][0]
        self.assertEqual(s["type"], "role_adjacent")
        self.assertEqual(r["signal"], Decimal("9.5"))           # 12 x 0.5^(7/21)

    def test_adjacent_upgrades_with_gtm_engineering_quote(self):
        r = self._setup(True)
        s = [x for x in r["signals"] if x.get("counted")][0]
        self.assertEqual(s["type"], "role_match")
        self.assertEqual(r["signal"], Decimal("27.8"))
        self.assertTrue(any("upgraded" in n for n in s["notes"]))


class AdjacentOtherPosting(Base):
    def test_gtm_quote_from_a_different_posting_does_not_upgrade(self):
        """CP14 fix 3: the upgrade needs class evidence from the SAME posting; a GTM-engineering quote from another posting
        at the same company (here a second, unrelated job page) must not upgrade the adjacent role."""
        self.start()
        ev = Path(self.tmp.name) / T / "evidence" / "other.md"
        ev.write_text("# Example AI: another job\n\nYou will build automations and AI agents for our GTM systems.\n", encoding="utf-8")
        self.ingest([row("ai.example", "Founder's Office (Growth)", "role_adjacent", "https://ai.example/jobs/2"),
                     row("ai.example", "Data Engineer", "role_adjacent", "https://ai.example/jobs/9")])
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/2",
                        "fit": [{"rule": "category_gtm_tool", "quote": "We sell GTM automation tooling to revenue teams"},
                                {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"}],
                        "signals": [{"source_url": "https://ai.example/jobs/2",
                                     "quote": "Founder's Office (Growth) to run experiments with the founders"}]},
                       {"domain": "ai.example", "snapshot": "evidence/other.md", "source_url": "https://ai.example/jobs/9",
                        "classes": [{"code": "gtm_engineering_work",
                                     "quote": "You will build automations and AI agents for our GTM systems"}]}])
        r = self.results()["ai.example"]
        counted = [x for x in r["signals"] if x.get("counted")]
        self.assertEqual([x["type"] for x in counted], ["role_adjacent"])
        self.assertFalse(any("upgraded" in n for x in r["signals"] for n in x["notes"]))
        self.assertEqual(r["signal"], Decimal("9.5"))           # unchanged: 12 x 0.5^(7/21)


class FitRules(Base):
    def _fit(self, fit, title="GTM Engineer"):
        self.start()
        self.ingest([row("ai.example", title, "role_match", "https://ai.example/jobs/3")])
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/3", "fit": fit,
                        "signals": [{"source_url": "https://ai.example/jobs/3",
                                     "quote": "GTM Engineer to build our outbound automation stack"}]}])
        return self.results()["ai.example"]

    BASE = [{"rule": "category_gtm_tool", "quote": "We sell GTM automation tooling to revenue teams"},
            {"rule": "category_ai_b2b", "quote": "We build AI agents that help sales teams close more deals"},
            {"rule": "b2b_seller", "quote": "Our customers are mid-market software companies across Europe"},
            {"rule": "stage_a_b", "quote": "We raised our Series A led by a large fund"},
            {"rule": "gtm_stack_named", "quote": "We use Clay and n8n for our GTM workflows"}]

    def test_exclusive_rules_keep_the_higher(self):
        r = self._fit(self.BASE)
        self.assertEqual(r["fit"], 12 + 6 + 10 + 6)                          # ai_b2b (10) not counted alongside gtm_tool (12)
        ai = [i for i in r["fit_items"] if i["rule"] == "category_ai_b2b"][0]
        self.assertFalse(ai["counted"])

    def test_seniority_penalty_quote_backed_minus_12(self):
        r = self._fit(self.BASE + [{"rule": "seniority_senior", "quote": "You have 5+ years of experience in GTM engineering"}])
        self.assertEqual(r["fit"], 34 - 12)

    def test_seniority_leadership_minus_20_and_only_the_larger_penalty(self):
        r = self._fit(self.BASE + [{"rule": "seniority_senior", "quote": "You have 5+ years of experience in GTM engineering"},
                                   {"rule": "seniority_leadership", "quote": "Head of GTM to lead our whole go-to-market engineering function"}])
        self.assertEqual(r["fit"], 34 - 20)

    def test_no_penalty_without_quote(self):
        self.assertEqual(self._fit(self.BASE)["fit"], 34)


class Gates(Base):
    def test_visa_gate_drops_with_quote_class(self):
        self.start()
        self.ingest([row("us-only.example", "GTM Engineer", "role_match", "https://us-only.example/1")])
        self.evidence([{"domain": "us-only.example", "source_url": "https://us-only.example/1",
                        "classes": [{"code": "visa_blocked",
                                     "quote": "Applicants must be authorized to work in the US without visa sponsorship"}],
                        "signals": [{"source_url": "https://us-only.example/1",
                                     "quote": "GTM Engineer to build our outbound automation stack"}]}])
        r = self.results()["us-only.example"]
        self.assertEqual((r["status"], r["reason"]), ("dropped", "visa_blocked"))

    def test_without_visa_class_the_role_is_kept(self):
        self.start()
        self.ingest([row("ok.example", "GTM Engineer", "role_match", "https://ok.example/1")])
        self.evidence([{"domain": "ok.example", "source_url": "https://ok.example/1",
                        "fit": FitRules.BASE[:4],
                        "signals": [{"source_url": "https://ok.example/1",
                                     "quote": "GTM Engineer to build our outbound automation stack"}]}])
        self.assertEqual(self.results()["ok.example"]["status"], "ranked")

    def test_unknown_class_still_refused(self):
        self.start()
        self.ingest([row("ok.example", "GTM Engineer", "role_match", "https://ok.example/1")])
        code, out = self.evidence([{"domain": "ok.example", "classes": [
            {"code": "made_up_class", "quote": "We use Clay and n8n for our GTM workflows"}]}], expect=None)
        self.assertNotEqual(code, 0)
        self.assertIn("unknown class code", json.dumps(out))


class Funding(Base):
    def _fund(self, stage):
        self.start()
        self.ingest([row("ai.example", "GTM Engineer", "role_match", "https://ai.example/jobs/4"),
                     row("ai.example", "Raised a round", "funding", "https://news.example/round", days_ago=0, stage=stage)])
        self.evidence([{"domain": "ai.example", "source_url": "https://ai.example/jobs/4", "fit": FitRules.BASE[:4],
                        "signals": [{"source_url": "https://ai.example/jobs/4",
                                     "quote": "GTM Engineer to build our outbound automation stack"},
                                    {"source_url": "https://news.example/round",
                                     "quote": "We raised our Series A led by a large fund"}]}])
        r = self.results()["ai.example"]
        return [x for x in r["signals"] if x["type"] == "funding"][0]

    def test_stage_weighted_funding_series_a_15(self):
        self.assertEqual(self._fund("Series A")["counted"], Decimal("15.0"))

    def test_stage_weighted_funding_seed_10(self):
        self.assertEqual(self._fund("seed")["counted"], Decimal("10.0"))

    def test_unknown_stage_uses_default_weight(self):
        self.assertEqual(self._fund(None)["counted"], Decimal("10.0"))


class Validation(Base):
    def _refused(self, rules):
        Path(self.rules_path).write_text(json.dumps(rules), encoding="utf-8")
        code, out = cli("init", "--rules", self.rules_path, expect=None)
        self.assertNotEqual(code, 0)
        return json.dumps(out)

    def test_unknown_rules_key_rejected(self):
        bad = copy.deepcopy(RULES)
        bad["signals"]["types"]["role_match"]["half_life_day"] = 21     # typo
        self.assertIn("half_life_day", self._refused(bad))

    def test_unknown_top_level_key_rejected(self):
        bad = copy.deepcopy(RULES)
        bad["titels"] = {}
        self.assertIn("titels", self._refused(bad))

    def test_bad_title_regex_rejected(self):
        bad = copy.deepcopy(RULES)
        bad["titles"]["types"]["role_match"] = "(unclosed"
        self.assertIn("role_match", self._refused(bad))

    def test_penalty_must_be_negative(self):
        bad = copy.deepcopy(RULES)
        bad["fit"]["penalties"][0]["points"] = 12
        self.assertIn("seniority_senior", self._refused(bad))

    def test_tiers_need_look_threshold(self):
        bad = copy.deepcopy(RULES)
        bad["score"]["tiers"] = {"look": 40}
        self.assertIn("look_threshold", self._refused(bad))

    def test_skeptic_codes_from_rules(self):
        self.start()
        self.ingest([row("ok.example", "GTM Engineer", "role_match", "https://ok.example/1")])
        self.evidence([{"domain": "ok.example", "source_url": "https://ok.example/1", "fit": FitRules.BASE[:4],
                        "signals": [{"source_url": "https://ok.example/1",
                                     "quote": "GTM Engineer to build our outbound automation stack"}]}])
        cli("score", "--run", RUN)
        p = Path(self.tmp.name) / "sk.json"
        p.write_text(json.dumps({"reviews": [{"domain": "ok.example", "verdict": "drop",
                                              "reason_code": "skeptic_not_gtm_engineering", "note": "pure sales role"}]}))
        cli("skeptic", "--run", RUN, str(p))
        r = self.results()["ok.example"]
        self.assertEqual((r["status"], r["reason"]), ("dropped", "skeptic_not_gtm_engineering"))



class ClassicIsolation(unittest.TestCase):
    """CP14 fix 1: titles, stage_weight and classes.* belong to custom profiles (signals.scored_types). A classic rules file
    (lemlist-style, no scored_types) that carries one is refused at validate_rules, and the code ignores it anyway."""
    def classic(self):
        r = json.loads((HERE / "fixtures" / "rules_v1.json").read_text()) if (HERE / "fixtures" / "rules_v1.json").exists() else None
        if r is None:
            self.skipTest("classic fixture rules are git-ignored")
        self.assertFalse(desk.custom_profile(r))
        return r

    def test_classic_rules_with_custom_keys_are_refused(self):
        for key, add in (("titles", lambda r: r.update(titles={"types": {"hiring_outbound": r"\\bsdr\\b"}})),
                         ("classes", lambda r: r.update(classes={"drop": {"visa_blocked": "x"}})),
                         ("stage_weight", lambda r: r["signals"]["types"]["funding"].update(stage_weight={"seed": 20}))):
            r = self.classic()
            add(r)
            with self.assertRaises(desk.Invalid) as e:
                desk.validate_rules(r)
            self.assertIn(key, json.dumps(e.exception.problems))
            self.assertIn("scored_types", json.dumps(e.exception.problems))

    def test_classic_rules_ignore_custom_keys_in_code(self):
        r = self.classic()
        r["titles"] = {"types": {"hiring_outbound": r"\\bnever-matches\\b"}}
        r["classes"] = {"codes": ["extra_code"], "drop": {"visa_blocked": "x"}}
        self.assertEqual(desk.title_config(r)[2], desk.TYPE_TITLE)          # default lemlist title patterns
        self.assertEqual(desk.class_codes(r), desk.CLASS_CODES)            # no extra classes
        self.assertEqual(desk.classify_title("Sales Development Representative", "hiring_outbound", r), ("hiring_outbound", None))


if __name__ == "__main__":
    unittest.main()
