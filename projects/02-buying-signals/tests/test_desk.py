"""Tests for the Signal-to-Pipeline Desk. Standard library only.

    python3 -m unittest discover -s tests -v

Fixtures (tests/fixtures/) are ANONYMISED versions of real rows and page excerpts saved during the 16 Nov 2026
feasibility check (names, URLs and wording replaced with fictional ones), clearly labelled. Apart from that
anonymisation, the only invented data is marked SYNTHETIC in the
test that uses it (a made-up 'Acme Outbound Test Co' on the reserved .example TLD).
"""
import copy
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))
import crm  # noqa: E402
import desk  # noqa: E402
import fixture_build as fb  # noqa: E402
from fixture_build import RUN1, cli  # noqa: E402

FIX = HERE / "fixtures"
RULES = json.loads((FIX / "rules_v1.json").read_text())
RULES["_version"] = 1


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="desk-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def led(self):
        return desk.Ledger("lemlist")

    def scores(self, run=RUN1):
        return {r["domain"]: dict(r) for r in self.led().q("SELECT * FROM scores WHERE run_id=?", (run,))}

    def desk_md(self, run=RUN1):
        return (self.tmp / "lemlist" / "runs" / run / "DESK.md").read_text()


# ------------------------------------------------------------------ maths
class TestMaths(unittest.TestCase):
    def test_decay_matches_hand_calculation(self):
        self.assertEqual(desk.contribution(30, 30, 2, False, Decimal("1")), Decimal("28.6"))   # Kuvio hiring
        self.assertEqual(desk.contribution(8, 30, 2, False, Decimal("1")), Decimal("7.6"))     # Kuvio tool_named
        self.assertEqual(desk.contribution(18, 45, 12, False, Decimal("1")), Decimal("15.0"))  # ClearLedger leader
        self.assertEqual(desk.contribution(30, 30, 30, False, Decimal("1")), Decimal("15.0"))  # one half-life

    def test_undated_signal_counts_half_weight_without_decay(self):
        self.assertEqual(desk.contribution(30, 30, None, True, Decimal("1")), Decimal("15.0"))
        self.assertEqual(desk.contribution(30, 30, None, True, Decimal("0.8")), Decimal("12.0"))  # Pervado row

    def test_rounding_is_half_up_not_bankers(self):
        self.assertEqual(round(2.25, 1), 2.2)                         # what Python's round() would do
        self.assertEqual(desk.r1(2.25), Decimal("2.3"))
        self.assertEqual(desk.r1(Decimal("0.05")), Decimal("0.1"))
        # weight 9, undated (x0.5), skeptic downgrade (x0.5) lands exactly on 2.25
        self.assertEqual(desk.contribution(9, 30, None, True, Decimal("0.5")), Decimal("2.3"))

    def test_relative_dates_are_anchored_and_marked_approximate(self):
        self.assertEqual(desk.parse_posted("13 days ago", "2026-11-16T14:29:40Z"), ("2026-11-02", "approximate"))
        self.assertEqual(desk.parse_posted("2026-09-17T03:34:48-04:00", None), ("2026-09-17", "exact"))
        self.assertEqual(desk.parse_posted("2026-11-14T22:04:14.729Z", None), ("2026-11-14", "exact"))
        self.assertEqual(desk.parse_posted(None, None), (None, "unknown"))

    def test_inferred_slug_domain_caps_signal_score(self):
        rows = [{"state": "live", "verified": True, "type": "hiring_outbound", "value": Decimal("35.0"),
                 "tool_value": Decimal("8.0"), "notes": []},
                {"state": "live", "verified": True, "type": "sales_leader_hiring", "value": Decimal("18.0"),
                 "tool_value": Decimal("0.0"), "notes": []}]
        total, notes = desk.capped(copy.deepcopy(rows), RULES, 30, inferred=True)
        self.assertEqual(total, Decimal("30.0"))
        self.assertTrue(any("inferred" in n for n in notes))
        total, _ = desk.capped(copy.deepcopy(rows), RULES, 30, inferred=False)
        self.assertEqual(total, Decimal("60.0"))  # 35 + 8 + 18 = 61 -> total cap 60


# ------------------------------------------------------------------ hygiene
class TestHygiene(unittest.TestCase):
    def test_domain_normalisation(self):
        self.assertEqual(desk.registrable("https://careers.acme.com/jobs?utm_source=li&utm_campaign=x"), "acme.com")
        self.assertEqual(desk.registrable("www.lunio.co.th"), "lunio.co.th")
        self.assertEqual(desk.registrable("HTTP://WWW.Kuvio.example:443/"), "kuvio.example")
        self.assertIsNone(desk.registrable("not a domain"))

    def test_blocked_hosts_match_registrable_domain(self):
        blocked = desk.blocked_hosts(RULES)
        for host in ("pr.report", "jobs.ashbyhq.com", "apply.workable.com", "fr.indeed.com", "acme.bamboohr.com",
                     "jobs.personio.de", "wellfound.com", "www.welcometothejungle.com"):
            self.assertIn(desk.registrable(host), blocked, host)
        self.assertNotIn("kuvio.example", blocked)

    def test_title_false_positives_from_real_rows(self):
        cases = {"Senior DSP/SDR Engineer - Myworkdayjobs.com": "radio_or_telecom_sdr",
                 "Fashion Sales Advisor - Harbour Town Hilton Head": "place_name",
                 "Revenue Enablement Readiness Manager - SDR": "enablement_or_trainer",
                 "Sales Development Representative (SDR) - Inbound Sales": "inbound_only_role",
                 "Group Head of Sales Operations & Strategy H/F": "sales_operations"}
        for title, code in cases.items():
            self.assertEqual(desk.classify_title(title, "hiring_outbound"), (None, code), title)
        self.assertEqual(desk.classify_title("Outbound Sales Development Representative (SDR)", "hiring_outbound"),
                         ("hiring_outbound", None))
        self.assertEqual(desk.classify_title("Junior Sales Associate SDR BDR for B2B Software", "hiring_outbound"),
                         ("hiring_outbound", None))
        self.assertEqual(desk.classify_title("SDR - App Store partnerships", "hiring_outbound"), ("hiring_outbound", None))
        self.assertEqual(desk.classify_title("Retail Store Associate - Sales", "hiring_outbound"), (None, "retail_store_sales"))
        self.assertEqual(desk.classify_title("Regional Head of Sales, Threat Prevention (East)", "sales_leader_hiring"),
                         ("sales_leader_hiring", None))

    def test_quote_gate_and_negation_trap_per_language(self):
        src = "Honestly the tool is not worth the money for small teams."
        self.assertTrue(desk.quote_problems("worth the money for small teams", src, "en"))
        self.assertEqual(desk.quote_problems("not worth the money for small teams", src, "en"), [])
        self.assertTrue(desk.quote_problems("worth it", src, "en"))  # too short
        cases = [("es", "La herramienta nunca funciona bien con equipos grandes.", "funciona bien con equipos grandes"),
                 ("fr", "Nous travaillons sans outil d'automatisation pour la prospection.", "outil d'automatisation pour la prospection"),
                 ("de", "Wir haben kein Tool für die Automatisierung der Akquise.", "Tool für die Automatisierung der Akquise"),
                 ("pt", "A equipe não usa ferramentas de prospecção automatizada.", "usa ferramentas de prospecção automatizada")]
        for lang, source, quote in cases:
            problems = desk.quote_problems(quote, source, lang)
            self.assertTrue(problems and "reverse its meaning" in problems[0], (lang, problems))
        kuvio = (FIX / "snapshots" / "kuvio.md").read_text()
        self.assertTrue(desk.quote_problems("te sentís cómodo con la ambigüedad del día a día", kuvio, "es-real"))
        self.assertEqual(desk.quote_problems("Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp", kuvio, "es-real"), [])

    def test_negation_lookahead_stops_at_line_break_and_sentence_end(self):
        kuvio = (FIX / "snapshots" / "kuvio.md").read_text()
        # anonymised Kuvio lines: the tools item, then a heading, then "No somos..." further down; and an artificial
        # version where "No somos" is the very next line: a different statement, so no trap
        nxt = "- Experiencia con herramientas de outreach (Apollo, Lemlist, Instantly o similar)\nNo somos un buen fit si..."
        self.assertEqual(desk.quote_problems("Experiencia con herramientas de outreach (Apollo, Lemlist, Instantly o similar)", nxt, "line"), [])
        self.assertEqual(desk.quote_problems("Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)", kuvio, "real"), [])
        same_sentence = "This tool is great for small teams not."
        self.assertTrue(desk.quote_problems("This tool is great for small teams", same_sentence, "in-sentence"))
        real = "Buscamos a la persona que va a liderar la generación de pipeline en Kuvio. No es un rol de ventas tradicional."
        self.assertEqual(desk.quote_problems("Buscamos a la persona que va a liderar la generación de pipeline en Kuvio.", real, "own-period"), [])
        after_period = "This tool is great for small teams. Not everyone agrees."
        self.assertEqual(desk.quote_problems("This tool is great for small teams", after_period, "after-period"), [])
        self.assertTrue(desk.quote_problems("worth the money for small teams", "It is not worth the money for small teams.", "before"))
        # quotes may still span a line break in the source
        self.assertEqual(desk.quote_problems("Develop and test the sales motion", "Develop and test\nthe sales motion now.", "span"), [])

    def test_no_personal_data_fields_or_values_accepted(self):
        good = {"type": "hiring_outbound", "title": "SDR", "source_url": "https://x.example/1", "fetch_tool": "t",
                "fetched_at": "2026-11-16"}
        self.assertEqual(desk.check_row(good, 0), [])
        for bad in ({"contact_email": "a@b.co"}, {"person_name": "Someone"}, {"linkedin_url": "https://linkedin.com/in/x"},
                    {"hiring_manager": "Someone"}):
            self.assertTrue(any("personal-data" in p for p in desk.check_row(dict(good, **bad), 0)), bad)
        self.assertTrue(desk.check_row(dict(good, title="SDR - apply to jane@acme.example"), 0))
        self.assertTrue(desk.check_row(dict(good, note="call +44 20 7946 0958"), 0))
        self.assertTrue(desk.check_row(dict(good, salary="60k"), 0))  # unknown fields are refused too
        self.assertEqual(desk.personal_data_problems("posted 2026-11-14, 40-60 contactos/día", "x"), [])


# ------------------------------------------------------------------ fixture run
class TestFixtureRun(Base):
    def test_kuvio_double_count_fixed_and_clearledger_borderline(self):
        fb.build(self.tmp)
        sc = self.scores()
        self.assertEqual((sc["kuvio.example"]["fit"], sc["kuvio.example"]["signal"], sc["kuvio.example"]["total"]), ("26", "36.2", "62.2"))
        fit_items = json.loads(sc["kuvio.example"]["breakdown"])["fit_items"]
        tooling = [i for i in fit_items if i["rule"] == "uses_outbound_tooling"][0]
        self.assertFalse(tooling["counted"])
        self.assertIn("one line counts once", tooling["note"])
        self.assertEqual((sc["clearledger.example"]["total"], sc["clearledger.example"]["status"], sc["clearledger.example"]["rank"]), ("35.0", "ranked", 2))
        self.assertEqual(sc["kuvio.example"]["rank"], 1)
        self.assertIn("mentions lemlist", self.desk_md())

    def test_exclusions_and_outcomes_with_real_rows(self):
        out = fb.build(self.tmp)
        sc = self.scores()
        expect = {"hustlr.example": ("dropped", "staffing_on_behalf"), "innerscale.example": ("dropped", "stale_or_evergreen"),
                  "shaderack.example": ("dropped", "signal_expired"), "pavilo.example": ("dropped", "signal_expired"),
                  "citadelsec.example": ("dropped", "below_fit_threshold"), "mosaiq.example": ("watch", "funding_only_watch"),
                  "pervado.example": ("not_evaluated", "not_evaluated_budget"),
                  "emberlabsinc.example": ("not_evaluated", "not_evaluated_budget")}
        for d, (status, reason) in expect.items():
            self.assertEqual((sc[d]["status"], sc[d]["reason_code"]), (status, reason), d)
        drops = {(x["title"], x["reason_code"]) for x in out["ingest"]["dropped"]}
        self.assertIn(("Fashion Sales Advisor - Harbour Town Hilton Head", "title_false_positive"), drops)
        self.assertIn(("Seed", "blocked_domain_host"), drops)  # EdgeNorth -> pr.report

    def test_innerscale_is_an_agency_but_drops_for_age_not_for_being_an_agency(self):
        fb.build(self.tmp)
        r = self.scores()["innerscale.example"]
        self.assertEqual(r["reason_code"], "stale_or_evergreen")
        self.assertIn("evergreen", json.loads(r["breakdown"])["notes"][0])

    def test_self_competitor_and_known_customer_exclusions(self):
        fb.build(self.tmp, upto="score")
        led = self.led()
        for dom, name in (("lemlist.com", "lemlist"), ("instantly.ai", "Instantly"), ("spendwise.example", "SpendWise")):
            led.db.execute("INSERT INTO accounts VALUES(?,?,?,?,?)", (dom, name, "board", None, RUN1))
        st = desk.load_state(led, RUN1)
        rules = led.rules()
        self.assertEqual(desk.score_account(st, "lemlist.com", rules)["reason"], "self")
        self.assertEqual(desk.score_account(st, "instantly.ai", rules)["reason"], "competitor_or_adjacent_vendor")
        res = desk.score_account(st, "spendwise.example", rules)
        self.assertEqual(res["reason"], "known_public_customer")
        self.assertIn("inferred", res["notes"][0])

    def test_check_point_four_cities_merge_into_one_signal(self):
        fb.build(self.tmp)
        sigs = json.loads(self.scores()["citadelsec.example"]["breakdown"])["signals"]
        self.assertEqual(sum(1 for s in sigs if s["state"] == "duplicate"), 3)
        self.assertIn("3 same-role postings counted once", self.desk_md())

    def test_same_company_under_two_names_and_same_url_twice_are_merged(self):
        fb.build(self.tmp, upto="score")
        rows = {"rows": [
            {"type": "hiring_outbound", "title": "SDR", "company": "KUVIO Inc", "domain": "https://careers.kuvio.example/x?utm_source=y",
             "domain_source": "board", "source_url": "https://jobs.example/kuvio-sdr-2", "fetch_tool": "t", "fetched_at": "2026-11-16"},
            {"type": "hiring_outbound", "title": "SDR", "company": "Kuvio", "domain": "kuvio.example", "domain_source": "board",
             "source_url": "https://jobs.example/kuvio-sdr-2", "fetch_tool": "t", "fetched_at": "2026-11-16"}]}
        out = cli("ingest", "--run", RUN1, self.jfile("dup.json", rows))
        self.assertEqual(out["added"], 1)
        self.assertEqual(out["dropped"][0]["reason_code"], "duplicate_merged")
        led = self.led()
        self.assertEqual(led.one("SELECT COUNT(*) n FROM accounts WHERE domain='kuvio.example'")["n"], 1)
        self.assertEqual({r["alias"] for r in led.q("SELECT alias FROM aliases WHERE domain='kuvio.example'")}, {"kuvio", "kuvio inc"})

    def test_sidebar_quote_is_never_attributed_to_the_page_owner(self):
        fb.build(self.tmp, upto="score")
        bad = {"accounts": [{"domain": "clearledger.example", "snapshot": "evidence/clearledger.md", "source_url": "x",
                             "fit": [{"rule": "size_mid", "quote": "Head of Sales at Referral Co"}]}]}
        out = cli("evidence", "--run", RUN1, self.jfile("side.json", bad), expect=2)
        self.assertIn("similar jobs", out["problems"][0])
        huz = {"accounts": [{"domain": "hustlr.example", "snapshot": "evidence/hustlr.md", "source_url": "x",
                             "fit": [{"rule": "outbound_motion", "quote": "Senior Sales Executive (Founding Sales Lead) at BrightArc Information Technology"}]}]}
        self.assertIn("similar jobs", cli("evidence", "--run", RUN1, self.jfile("side2.json", huz), expect=2)["problems"][0])

    def test_one_quote_supports_one_fit_rule_except_the_stated_pair(self):
        fb.build(self.tmp, upto="score")
        q = "ClearLedger helps companies keep their software and AI costs in check."
        bad = {"accounts": [{"domain": "clearledger.example", "snapshot": "evidence/clearledger.md", "source_url": "x",
                             "fit": [{"rule": "multichannel_need", "quote": q}]}]}
        out = cli("evidence", "--run", RUN1, self.jfile("dq.json", bad), expect=2)
        self.assertIn("one quote counts toward one fit rule", out["problems"][0])

    def test_lemlist_in_an_or_similar_list_is_not_an_existing_customer(self):
        fb.build(self.tmp, upto="score")
        bad = {"accounts": [{"domain": "kuvio.example", "snapshot": "evidence/kuvio.md", "source_url": "x",
                             "classes": [{"code": "probable_existing_customer",
                                          "quote": "Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)"}]}]}
        out = cli("evidence", "--run", RUN1, self.jfile("pec.json", bad), expect=2)
        self.assertIn("use mentions_lemlist", out["problems"][0])
        self.assertEqual(self.scores()["kuvio.example"]["status"], "ranked")

    def test_not_evaluated_budget_and_costs_are_visible(self):
        out = fb.build(self.tmp)
        self.assertEqual(out["prerank"]["not_evaluated_budget"], 2)
        self.assertEqual([s["domain"] for s in out["prerank"]["selected"]], ["kuvio.example", "hustlr.example", "citadelsec.example", "clearledger.example"])
        md = self.desk_md()
        self.assertIn("2 candidates not evaluated this run: budget", md)
        self.assertIn("| **Total** | **8** | **97** | **0** | **0** | **$0.00** | guard 300 credits |", md)
        self.assertNotIn("pervado.example (", md.split("## Dropped and why")[1].split("## Not evaluated")[0])

    def test_credit_guard_stops_collection(self):
        fb.build(self.tmp, upto="score")
        out = cli("cost", "--run", RUN1, "--step", "big search", "--credits", "210", expect=3)
        self.assertIn("stopped at credit guard", out["stop"])
        cli("cost", "--run", RUN1, "--step", "one more", "--credits", "1", expect=2)
        self.assertEqual(self.led().run(RUN1)["stopped_at_guard"], 1)

    def test_skeptic_drop_is_binding(self):
        fb.build(self.tmp, upto="angles")
        cli("skeptic", "--run", RUN1, self.jfile("sk.json", {"reviews": [
            {"domain": "kuvio.example", "verdict": "drop", "reason_code": "skeptic_wrong_company", "note": "test: pretend the post is a recruiter's"}]}))
        cli("score", "--run", RUN1)
        cli("evidence", "--run", RUN1, str(FIX / "run1_evidence.json"))  # re-adding evidence cannot revive it
        cli("score", "--run", RUN1)
        r = self.scores()["kuvio.example"]
        self.assertEqual((r["status"], r["reason_code"]), ("dropped", "skeptic_wrong_company"))
        cli("render", "--run", RUN1)
        self.assertIn("skeptic: test: pretend", self.desk_md())
        bad = {"reviews": [{"domain": "clearledger.example", "verdict": "drop", "note": "no code"}]}
        self.assertIn("reason_code", cli("skeptic", "--run", RUN1, self.jfile("sk2.json", bad), expect=2)["problems"][0])

    def test_render_refuses_without_skeptic_and_angles(self):
        fb.build(self.tmp, upto="score")
        out = cli("render", "--run", RUN1, expect=2)
        self.assertTrue(any("kuvio.example needs a skeptic verdict" in p for p in out["problems"]))

    def test_fit_hook_is_verbatim_short_and_required(self):
        fb.build(self.tmp, upto="score")
        long_hook = {"accounts": [{"domain": "clearledger.example", "snapshot": "evidence/clearledger.md", "source_url": "x",
                     "hook": "Our sales team runs a proven outbound motion that delivers a steady, reliable pipeline."}]}
        self.assertIn("12 words or fewer", cli("evidence", "--run", RUN1, self.jfile("h.json", long_hook), expect=2)["problems"][0])
        made_up = {"accounts": [{"domain": "clearledger.example", "snapshot": "evidence/clearledger.md", "source_url": "x",
                   "hook": "a great outbound team ready to buy"}]}
        self.assertIn("not found verbatim", cli("evidence", "--run", RUN1, self.jfile("h2.json", made_up), expect=2)["problems"][0])
        fb.build(self.tmp / "full")
        self.assertIn("\u201ccadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)\u201d",
                      (self.tmp / "full" / "lemlist" / "runs" / RUN1 / "DESK.md").read_text())

    def test_verified_twin_is_kept_and_snapshot_link_verifies_inferred_domain(self):
        fb.build(self.tmp, upto="score")
        (self.tmp / "lemlist" / "evidence" / "perm.md").write_text(
            "SYNTHETIC TEST TEXT.\nPervado Home Page (https://www.pervado.example/)\n"
            "Pervado sells privacy-first analytics software to publishers and advertisers.\n"
            "You will run outbound prospecting into publishers every single day.\n")
        ev = {"accounts": [{"domain": "pervado.example", "snapshot": "evidence/perm.md", "source_url": "x",
              "hook": "run outbound prospecting into publishers every single day",
              "fit": [{"rule": "b2b_seller", "quote": "sells privacy-first analytics software to publishers and advertisers."},
                      {"rule": "outbound_motion", "quote": "You will run outbound prospecting into publishers every single day."}],
              "signals": [{"source_url": "https://jobs.ashbyhq.com/pervado/00000000-0000-4000-8000-000000000001",
                           "quote": "You will run outbound prospecting into publishers every single day."}]}]}
        cli("evidence", "--run", RUN1, self.jfile("perm.json", ev))
        self.assertEqual(self.led().one("SELECT domain_source FROM accounts WHERE domain='pervado.example'")["domain_source"], "company_page")
        # a second, unverified posting of the same role must not displace the verified one
        cli("ingest", "--run", RUN1, self.jfile("twin.json", {"rows": [
            {"type": "hiring_outbound", "title": "Sales Development Representative (SDR) @ Pervado", "company": "Pervado",
             "domain": "pervado.example", "domain_source": "board", "source_url": "https://jobs.example/pervado-twin",
             "fetch_tool": "synthetic", "fetched_at": "2026-11-16", "board_status": "unverified"}]}))
        cli("score", "--run", RUN1)
        sigs = json.loads(self.scores()["pervado.example"]["breakdown"])["signals"]
        counted = [s for s in sigs if Decimal(s.get("counted") or "0") > 0]
        self.assertEqual(len(counted), 1)
        self.assertTrue(counted[0]["verified"])

    def test_angle_must_exist_in_the_brief(self):
        fb.build(self.tmp, upto="angles")
        bad = {"angles": [{"domain": "kuvio.example", "angle_id": "deliverability-at-scale-gap", "reason": "dropped finding"}]}
        out = cli("angles", "--run", RUN1, self.jfile("ang.json", bad), expect=2)
        self.assertIn("not in the target's brief", out["problems"][0])
        bad = {"angles": [{"domain": "kuvio.example", "angle_id": "brand-new-claim", "reason": "x"}]}
        cli("angles", "--run", RUN1, self.jfile("ang2.json", bad), expect=2)

    def test_crm_apply_needs_matching_hash_and_is_idempotent(self):
        out = fb.build(self.tmp)
        h = out["crm"]["diff_hash"]
        self.assertIn("does not match", cli("crm-apply", "--run", RUN1, "--approve", "0000000000000000", expect=2)["problems"][0])
        led = self.led()
        self.assertEqual(led.crm.list(), {})
        self.assertEqual(cli("crm-apply", "--run", RUN1, "--approve", h)["applied"], 1)
        again = cli("crm-apply", "--run", RUN1, "--approve", h)
        self.assertEqual((again["applied"], again["already_applied"]), (0, 1))
        rec = self.led().crm.get("kuvio.example")
        self.assertEqual(rec["signal_desk_score"], "62.2")
        self.assertEqual(set(rec), set(crm.PROPERTIES))
        self.assertEqual(self.led().one("SELECT COUNT(*) n FROM crm_writes")["n"], 1)
        p = self.tmp / "lemlist" / "runs" / RUN1 / "crm_diff.json"
        d = json.loads(p.read_text()); d["ops"][0]["after"]["signal_desk_score"] = "99"; p.write_text(json.dumps(d))
        self.assertIn("edited", cli("crm-apply", "--run", RUN1, "--approve", h, expect=2)["problems"][0])

    def test_crm_adapter_is_company_only_and_local_only(self):
        db = sqlite3.connect(":memory:")
        local = crm.LocalCRM(db)
        with self.assertRaises(crm.CRMError):
            local.upsert("acme.example", {"name": "Acme", "email": "x@acme.example"})
        with self.assertRaises(crm.CRMError):
            crm.backend("hubspot", db)

    def test_sqlite_uses_truncate_journal(self):
        fb.build(self.tmp, upto="score")
        self.assertEqual(self.led().one("PRAGMA journal_mode")[0].lower(), "truncate")

    def test_determinism_same_inputs_same_bytes(self):
        a, b = self.tmp / "a", self.tmp / "b"
        fb.build(a)
        md_a = (a / "lemlist" / "runs" / RUN1 / "DESK.md").read_bytes()
        fb.build(b)
        md_b = (b / "lemlist" / "runs" / RUN1 / "DESK.md").read_bytes()
        self.assertEqual(md_a, md_b)
        os.environ["DESK_WORKSPACE"] = str(a)
        led = desk.Ledger("lemlist")
        r1 = desk.evaluate(led, RUN1, led.rules())
        r2 = desk.evaluate(led, RUN1, led.rules())
        key = lambda rs: [(d, r["status"], str(r["total"]), r.get("rank")) for d, r in sorted(rs.items())]
        self.assertEqual(key(r1), key(r2))


# ------------------------------------------------------------------ memory and learning (run 2 uses SYNTHETIC rows)
SYN = ("SYNTHETIC TEST TEXT, not from any real company.\n\nAcme Outbound Test Co sells scheduling software to "
       "logistics companies and their dispatch teams.\n\nYou will run outbound prospecting sequences to new accounts every day.\n")


class TestMemoryAndLearning(Base):
    def second_run(self, run="fixture-2026-12-07", day="2026-12-07"):
        fb.build(self.tmp)
        (self.tmp / "lemlist" / "evidence" / "acme.md").write_text(SYN)
        cli("run-start", "--run", run, "--date", day, "--budget", "4", "--fixture")
        cli("ingest", "--run", run, self.jfile("r2.json", {"rows": [
            {"type": "hiring_outbound", "title": "Sales Development Representative", "company": "Acme Outbound Test Co",
             "domain": "acme-test.example", "domain_source": "board", "source_url": "https://jobs.example/acme-sdr",
             "fetch_tool": "synthetic", "fetched_at": day, "posted_at": "2026-12-05", "board_status": "open", "note": "SYNTHETIC"},
            {"type": "funding", "title": "Seed", "company": "Acme Outbound Test Co", "domain": "acme-test.example",
             "domain_source": "provider", "stage": "seed", "source_url": "https://funding.example/acme", "fetch_tool": "synthetic",
             "fetched_at": day, "posted_at": "2026-12-01", "board_status": "open", "note": "SYNTHETIC"}]}))
        cli("prerank", "--run", run)
        cli("evidence", "--run", run, self.jfile("e2.json", {"accounts": [{"domain": "acme-test.example", "snapshot": "evidence/acme.md",
            "source_url": "https://jobs.example/acme-sdr", "hook": "run outbound prospecting sequences to new accounts every day",
            "fit": [{"rule": "b2b_seller", "quote": "sells scheduling software to logistics companies and their dispatch teams."},
                    {"rule": "outbound_motion", "quote": "You will run outbound prospecting sequences to new accounts every day."}],
            "signals": [{"source_url": "https://jobs.example/acme-sdr", "quote": "You will run outbound prospecting sequences to new accounts every day."},
                        {"source_url": "https://funding.example/acme", "quote": "Acme Outbound Test Co sells scheduling software to logistics companies"}]}]}))
        cli("score", "--run", run)
        need = cli("score", "--run", run)["skeptic_required"]
        cli("skeptic", "--run", run, self.jfile("s2.json", {"reviews": [{"domain": d, "verdict": "keep", "note": "test keep"} for d in need]}))
        cli("score", "--run", run)
        ranked = [d for d, r in self.scores(run).items() if r["status"] == "ranked"]
        cli("angles", "--run", run, self.jfile("a2.json", {"angles": [{"domain": d, "angle_id": "no_angle", "reason": "test"} for d in ranked]}))
        cli("render", "--run", run)
        return run

    def test_second_run_reports_only_what_changed(self):
        run = self.second_run()
        sc = self.scores(run)
        self.assertEqual(sc["kuvio.example"]["total"], "48.3")  # 21 days later: 17.6 + 4.7 + fit 26
        acme = json.loads(sc["acme-test.example"]["breakdown"])
        self.assertTrue(any(s["type"] == "funding" and Decimal(s["counted"]) > 0 for s in acme["signals"]))  # funding as a bonus
        md = self.desk_md(run)
        section = md.split("## What changed since last run")[1].split("##")[0]
        self.assertIn("`crossed_threshold` **kuvio.example**: score 62.2 -> 48.3 (below the 50 line)", section)
        self.assertIn("`new_account` **acme-test.example**", section)
        self.assertIn("other accounts unchanged (vs `fixture-2026-11-16`)", section)
        self.assertNotIn("clearledger.example", section)

    def test_repost_seen_longer_than_max_age_is_evergreen(self):
        fb.build(self.tmp)
        run = "fixture-2027-03-01"
        cli("run-start", "--run", run, "--date", "2027-03-01", "--fixture")
        cli("ingest", "--run", run, self.jfile("rp.json", {"rows": [
            {"type": "hiring_outbound", "title": "Sales Development Representative (SDR)", "company": "Kuvio", "domain": "kuvio.example",
             "domain_source": "board", "source_url": "https://jobs.example/kuvio-repost", "fetch_tool": "synthetic",
             "fetched_at": "2027-03-01", "posted_at": "2027-02-27", "board_status": "open", "note": "SYNTHETIC repost"}]}))
        cli("score", "--run", run)
        r = self.scores(run)["kuvio.example"]
        self.assertEqual(r["reason_code"], "stale_or_evergreen")
        self.assertIn("seen since 2026-11-16", r["breakdown"])

    def test_labels_proposals_and_replay_with_refusal(self):
        run = self.second_run()
        cli("label", "kuvio.example", "keep", "--reason", "good_fit", "--note", "checked the post myself", "--reviewer", "Test Reviewer")
        cli("label", "clearledger.example", "reject", "--reason", "weak_fit", "--synthetic")
        cli("label", "acme-test.example", "reject", "--reason", "weak_fit", "--synthetic")
        fb_md = (self.tmp / "lemlist" / "FEEDBACK.md").read_text()
        self.assertIn("yes (role-played)", fb_md)
        res = cli("propose-rules")
        th = [p for p in res["low_confidence"] if p["change"] == "set_threshold"][0]   # rests on 0 human / 2 synthetic labels
        self.assertEqual((th["from"], th["to"], th["labels_basis"]), (15, 21, "based on 0 human / 2 synthetic labels"))
        self.assertFalse([p for p in res["proposals"] if p["change"] == "set_threshold"])
        self.assertEqual(self.led().active_version(), 1)  # never applied by itself
        out = cli("apply-rule", th["id"])
        self.assertEqual(out["rules_version"], 2)
        flips = {f["domain"]: f for f in out["flips"]}
        self.assertTrue(flips["clearledger.example"]["flip"])
        self.assertTrue(flips["clearledger.example"]["after"].startswith("dropped"))
        self.assertNotIn("kuvio.example", flips)
        report = Path(out["report"]).read_text()
        self.assertIn("reject (synthetic)", report)
        # a change that would drop the human-confirmed keep is refused unless overridden
        p = {"id": "p_testkeep", "change": "set_threshold", "key": "min_fit_to_rank", "from": 21, "to": 30,
             "why": "test", "base_version": 2}
        (self.tmp / "lemlist" / "proposals" / "p_testkeep.json").write_text(json.dumps(p))
        refused = cli("apply-rule", "p_testkeep", expect=2)
        self.assertIn("kuvio.example", refused["problems"][0])
        self.assertEqual(self.led().active_version(), 2)
        ok = cli("apply-rule", "p_testkeep", "--override", "test: accepting the loss on purpose")
        self.assertEqual(ok["rules_version"], 3)
        self.assertIn("Override", (self.tmp / "lemlist" / "rules" / "CHANGELOG.md").read_text())

    def test_rule_files_are_append_only(self):
        fb.build(self.tmp, upto="score")
        p = self.tmp / "lemlist" / "rules" / "v1.json"
        p.write_text(p.read_text().replace('"weight": 30', '"weight": 31'))
        self.assertIn("append-only", cli("score", "--run", RUN1, expect=2)["problems"][0])

    def test_weight_proposal_from_confirmation_rates(self):
        self.second_run()
        for d in ("clearledger.example", "acme-test.example", "kuvio.example"):
            cli("label", d, "reject", "--reason", "stale_or_evergreen", "--synthetic")
        props = cli("propose-rules")
        w = [p for p in props["proposals"] if p["change"] == "set_weight" and p["signal_type"] == "hiring_outbound"]
        self.assertEqual(props["confirmation_rates"]["hiring_outbound"], {"labelled": 2, "keep": 0})
        self.assertEqual(w, [])  # needs at least 3 labelled accounts with that signal: refuses to learn from 2

    def test_size_and_fit_rejects_never_lower_a_signal_weight(self):
        """CP4 review fix 4: the 30 -> 7 proposal came from too_large/weak_fit rejects; those must not count."""
        self.second_run()
        for d in ("clearledger.example", "acme-test.example", "kuvio.example"):
            cli("label", d, "reject", "--reason", "too_large", "--synthetic")
        props = cli("propose-rules")
        self.assertNotIn("hiring_outbound", props["confirmation_rates"])
        self.assertFalse([p for p in props["proposals"] if p["change"] == "set_weight"])
        self.assertEqual(set(props["rejects_not_counted_against_signals"].values()), {"too_large"})


if __name__ == "__main__":
    unittest.main()
