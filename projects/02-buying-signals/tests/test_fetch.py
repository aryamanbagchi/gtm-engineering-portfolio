"""Tests for CP3 review must-fixes 1-4 and the smaller review points. Standard library only."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))
import desk  # noqa: E402
import fetch  # noqa: E402
import fixture_build as fb  # noqa: E402
from fixture_build import cli  # noqa: E402

FIX = HERE / "fixtures"
LIVE = "2026-11-20"
# Anonymised job-page text (based on a real page fetched 16 Nov 2026; names and wording changed), shortened, plus SYNTHETIC lines marked as such to exercise each cleanup rule.
RAW_PAGE = """![Kuvio logo](https://workablehr.s3.amazonaws.com/uploads/account/logo/000000/logo)

# **Sales Development Representative (SDR)**

Kuvio es una plataforma de agentes con inteligencia artificial que automatiza la conciliación de pagos.

- Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)
- Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)
- Contact SYNTHETIC: write to jobs-synthetic@kuvio.example for questions
- SYNTHETIC: our team lead Zorblat Quenvik will call you

## Interview process

1. SYNTHETIC: a call with our Head of People

## **[Visit website](https://www.kuvio.example/)**

## Similar jobs

- SDR at Other Company
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fetch-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def live_run(self):
        fb.build(self.tmp)                      # fixture run 1 (rules v1, accounts incl. kuvio.example, clearledger.example)
        cli("run-start", "--run", LIVE, "--date", LIVE, "--backfill-reason", "test", "--approved-credits", "300")  # a NON-fixture run


class TestFullPageSnapshots(Base):
    def test_cleanup_rules_by_code(self):
        cleaned, counts = fetch.clean_page(RAW_PAGE, redact_terms=["Zorblat Quenvik"])
        self.assertIn("Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)", cleaned)
        self.assertIn("# Sales Development Representative (SDR)", cleaned)        # bold markers stripped
        self.assertNotIn("jobs-synthetic@kuvio.example", cleaned)
        self.assertNotIn("Zorblat", cleaned)
        self.assertNotIn("Head of People", cleaned)
        self.assertNotIn("Other Company", cleaned)
        self.assertIn("Visit website", cleaned)
        self.assertEqual((counts["contact_line"], counts["redacted_line"], counts["image_line"]), (1, 1, 1))
        self.assertGreater(counts["team_section"], 0)
        self.assertGreater(counts["sidebar_cut"], 0)

    def test_snapshot_records_hashes_and_never_stores_raw_or_names(self):
        self.live_run()
        raw = self.tmp / "raw_page.md"; raw.write_text(RAW_PAGE)
        red = self.tmp / "redact.txt"; red.write_text("Zorblat Quenvik\n")
        out = fetch.snapshot("lemlist", LIVE, raw, "https://example.invalid/kuvio", "2026-11-20T10:00Z", "kuvio.example-full.md", red)
        text = (self.tmp / "lemlist" / "evidence" / "kuvio.example-full.md").read_text()
        self.assertTrue(text.startswith("FULL PAGE SNAPSHOT"))
        man = json.loads((self.tmp / "lemlist" / "evidence" / "manifest.json").read_text())["files"][0]
        self.assertEqual(man["raw_sha256"], hashlib.sha256(RAW_PAGE.encode()).hexdigest())
        self.assertEqual(man["cleaned_sha256"], out["cleaned_sha256"])
        self.assertFalse(man["raw_stored"])
        self.assertNotIn("Zorblat", json.dumps(man))
        with self.assertRaises(desk.Invalid):
            fetch.snapshot("lemlist", LIVE, raw, "u", "t", "kuvio.example-full.md")  # never overwritten

    def test_live_gate_refuses_excerpts_and_full_page_supersedes_them(self):
        self.live_run()
        ex = {"accounts": [{"domain": "kuvio.example", "snapshot": "evidence/kuvio.md", "source_url": "x",
                            "fit": [{"rule": "b2b_seller", "quote": "Kuvio es una plataforma de agentes con inteligencia artificial"}]}]}
        self.assertIn("display-only", cli("evidence", "--run", LIVE, self.jfile("ex.json", ex), expect=2)["problems"][0])
        raw = self.tmp / "raw_page.md"; raw.write_text(RAW_PAGE)
        fetch.snapshot("lemlist", LIVE, raw, "u", "2026-11-20T10:00Z", "kuvio.example-full.md")
        full = {"accounts": [{"domain": "kuvio.example", "snapshot": "evidence/kuvio.example-full.md", "source_url": "x",
                              "hook": "cadencias de outbound por email, LinkedIn y WhatsApp",
                              "fit": [{"rule": "outbound_motion", "quote": "Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp (40-60 cuentas/día)"}]}]}
        cli("evidence", "--run", LIVE, self.jfile("full.json", full))
        led = desk.Ledger("lemlist")
        live = led.q("SELECT snapshot FROM evidence WHERE domain='kuvio.example' AND superseded=0")
        self.assertEqual({r["snapshot"] for r in live}, {"evidence/kuvio.example-full.md"})
        # the SAME quote as the fixture excerpt must still produce a live full-page row (no id collision)
        self.assertEqual(len(live), 2)
        self.assertTrue(led.q("SELECT 1 FROM evidence WHERE domain='kuvio.example' AND superseded=1"))


class TestRawCollection(Base):
    def test_register_saves_verbatim_and_rows_are_built_by_code(self):
        self.live_run()
        resp = {"mode": "market", "results": [
            {"status": "open", "checked_at": "2026-11-20T09:00:00Z", "title": "Sales Development Representative", "company": "Tinkerframe",
             "company_domain": "tinkerframe.example", "posted_at": "2026-11-16T12:13:17.719Z", "url": "https://jobs.workable.com/view/n8DK/x"},
            {"status": "unverified", "checked_at": "2026-11-20T09:00:00Z", "title": "Sales Development Representative", "company": "Twinlane",
             "posted_at": "2026-11-03T06:00:00Z", "url": "https://www.indeed.com/viewjob?jk=1", "apply_url": "https://jobs.twinlane.example/careers/job/1"},
            {"status": "unverified", "checked_at": "2026-11-20T09:00:00Z", "title": "Business Development Representative - Enterprise",
             "company": "MiniVault", "url": "https://job-boards.greenhouse.io/minivault-demo/jobs/4000000003"},
            {"status": "unverified", "checked_at": "2026-11-20T09:00:00Z", "title": "SDR", "company": "Clevermint",
             "url": "https://www.indeed.com/viewjob?jk=2", "apply_url": "https://grnh.se/0demo000001"}]}
        src = self.jfile("resp.json", resp)
        out = fetch.register("lemlist", LIVE, "jobs_search", "hiring:SDR 14d", src)
        saved = Path(out["file"]).read_bytes()
        self.assertEqual(saved, Path(src).read_bytes())
        self.assertEqual(out["provenance"], "agent_saved")
        rows = {r["company"]: r for r in fetch.rows_from_raw("lemlist", LIVE)}
        self.assertEqual((rows["Tinkerframe"]["domain"], rows["Tinkerframe"]["domain_source"]), ("tinkerframe.example", "board"))
        self.assertEqual((rows["Twinlane"]["domain"], rows["Twinlane"]["domain_source"]), ("twinlane.example", "company_page"))
        self.assertEqual((rows["MiniVault"]["domain"], rows["MiniVault"]["domain_source"]), ("minivault-demo.com", "inferred_slug"))
        self.assertNotIn("domain", rows["Clevermint"])
        self.assertEqual(fetch.domain_from({"url": "https://jobs.smartrecruiters.com/NordmediaSEGruppe/744000000000006-x"}), (None, None))
        for ats in ("https://recruiting.ultipro.com/WEB1/JobBoard/x", "https://workforcenow.adp.com/mascsr/default/x"):
            self.assertEqual(fetch.domain_from({"url": "https://www.indeed.com/viewjob?jk=9", "apply_url": ats}), (None, None))
        self.assertTrue(rows["Tinkerframe"]["note"].startswith("agent_saved:"))
        with self.assertRaises(desk.Invalid):
            fetch.register("lemlist", LIVE, "jobs_search", "hiring:SDR 14d", src)  # same response twice

    def test_api_route_without_key_says_so(self):
        os.environ.pop("FIRECRAWL_API_KEY", None)
        with self.assertRaises(desk.Invalid) as e:
            fetch.api_call("/scrape", {"url": "x"})
        self.assertIn("agent_saved", e.exception.problems[0])


class TestReviewPoints(Base):
    def test_crm_diff_never_contains_an_unverified_domain(self):
        fb.build(self.tmp)
        led = desk.Ledger("lemlist")
        led.db.execute("UPDATE accounts SET domain_source='inferred_slug' WHERE domain='kuvio.example'")
        led.db.commit() if not led.db.isolation_level is None else None
        cli("score", "--run", fb.RUN1)
        out = cli("crm-propose", "--run", fb.RUN1)
        diff = json.loads((self.tmp / "lemlist" / "runs" / fb.RUN1 / "crm_diff.json").read_text())
        self.assertEqual([o["domain"] for o in diff["ops"]], [])
        led2 = desk.Ledger("lemlist")
        statuses = {r["diff_hash"]: r["status"] for r in led2.q("SELECT diff_hash, status FROM crm_proposals")}
        self.assertEqual(sorted(statuses.values()), ["proposed", "superseded"])  # the fixture build's earlier diff is superseded
        self.assertIn("does not match", cli("crm-apply", "--run", fb.RUN1, "--approve", "718558fe2a34d09a", expect=2)["problems"][0])
        cli("render", "--run", fb.RUN1)
        md = (self.tmp / "lemlist" / "runs" / fb.RUN1 / "DESK.md").read_text()
        self.assertIn("kuvio.example, domain unverified", md)

    def test_headline_counts_companies(self):
        fb.build(self.tmp)
        md = (self.tmp / "lemlist" / "runs" / fb.RUN1 / "DESK.md").read_text()
        self.assertIn("# This week: 1 account worth attention for lemlist", md)
        self.assertIn("**10 companies found · 4 checked · 2 ranked · 1 worth attention · 2 not checked (budget)**", md)
        self.assertIn("Posting rows dropped at ingest before any spend: 5", md)

    def test_domain_verified_only_by_header_or_footer_link(self):
        self.live_run()
        body = "\n".join(["SYNTHETIC TEST PAGE", "",
                          "Pervado sells privacy-first analytics software to publishers and advertisers.",
                          "Read more at https://www.pervado.example/blog today.", "",
                          "You will run outbound prospecting into publishers every single day.", ""])
        raw = self.tmp / "p.md"; raw.write_text(body)
        fetch.snapshot("lemlist", LIVE, raw, "u", "2026-11-20T10:00Z", "pervado.example-full.md")
        cli("ingest", "--run", LIVE, self.jfile("r.json", {"rows": [{"type": "hiring_outbound", "title": "SDR", "company": "Pervado",
            "domain": "pervado.example", "domain_source": "inferred_slug", "source_url": "https://jobs.example/perm-live",
            "fetch_tool": "synthetic", "fetched_at": "2026-11-20"}]}))
        ev = {"accounts": [{"domain": "pervado.example", "snapshot": "evidence/pervado.example-full.md", "source_url": "x",
                            "fit": [{"rule": "b2b_seller", "quote": "sells privacy-first analytics software to publishers and advertisers."}]}]}
        cli("evidence", "--run", LIVE, self.jfile("e.json", ev))
        led = desk.Ledger("lemlist")
        self.assertEqual(led.one("SELECT domain_source FROM accounts WHERE domain='pervado.example'")["domain_source"], "inferred_slug")
        raw2 = self.tmp / "p2.md"; raw2.write_text(body + "\n[Pervado Home Page](https://www.pervado.example/)\n")
        fetch.snapshot("lemlist", LIVE, raw2, "u", "2026-11-20T10:00Z", "pervado.example-full-2.md")
        cli("evidence", "--run", LIVE, self.jfile("e2.json", dict(ev, accounts=[dict(ev["accounts"][0], snapshot="evidence/pervado.example-full-2.md")])))
        self.assertEqual(desk.Ledger("lemlist").one("SELECT domain_source FROM accounts WHERE domain='pervado.example'")["domain_source"], "company_page")

    def test_outreach_the_word_is_not_outreach_the_tool(self):
        self.live_run()
        raw = self.tmp / "k.md"; raw.write_text(RAW_PAGE)
        fetch.snapshot("lemlist", LIVE, raw, "u", "2026-11-20T10:00Z", "kuvio.example-full.md")
        line = "Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)"
        url = "https://jobs.workable.com/view/FIXTUREposting0000001/remote-sales-development-representative-(sdr)-in-buenos-aires-at-kuvio"
        bad = {"accounts": [{"domain": "kuvio.example", "snapshot": "evidence/kuvio.example-full.md", "source_url": url,
                             "signals": [{"source_url": url, "quote": "Ejecutar cadencias de outbound por email, LinkedIn y WhatsApp",
                                          "tools": ["Outreach", "Apollo"], "tools_quote": line}]}]}
        self.assertTrue(any("Outreach" in p for p in cli("evidence", "--run", LIVE, self.jfile("o.json", bad), expect=2)["problems"]))
        good = json.loads(json.dumps(bad)); good["accounts"][0]["signals"][0]["tools"] = ["Apollo"]
        cli("evidence", "--run", LIVE, self.jfile("o2.json", good))

    def test_board_verification_carries_forward_seven_days(self):
        fb.build(self.tmp)
        led = desk.Ledger("lemlist")
        url = json.loads((FIX / "run1_candidates.json").read_text())["rows"][0]["source_url"]  # Kuvio, open on 16 Nov
        row = {"type": "hiring_outbound", "title": "Sales Development Representative (SDR)", "company": "Kuvio", "domain": "kuvio.example",
               "domain_source": "board", "source_url": url, "fetch_tool": "t", "board_status": "unverified"}
        for run, day, expect in (("r-1120", "2026-11-20", "open"), ("r-1130", "2026-11-30", "unverified")):
            cli("run-start", "--run", run, "--date", day, "--fixture")
            cli("ingest", "--run", run, self.jfile(run + ".json", {"rows": [dict(row, fetched_at=day)]}))
            self.assertEqual(desk.Ledger("lemlist").one("SELECT board_status FROM signals WHERE source_url=?", (url,))["board_status"], expect)


if __name__ == "__main__":
    unittest.main()


class TestLearningRules(Base):
    """CP4: size statements, the learned size_large rule, tool tiers, requested changes, synthetic-label disclosure."""
    SIZE = "SYNTHETIC TEST TEXT, not from any real page.\n\nWe are a team of 450 people serving Fortune 500 customers worldwide.\n"

    def add_size(self, domain, hc=None, ent=False, quote="We are a team of 450 people serving Fortune 500 customers worldwide."):
        (self.tmp / "lemlist" / "evidence" / (domain + "-size.md")).write_text(self.SIZE)
        c = {"code": "size_statement", "quote": quote}
        if hc is not None:
            c["headcount_min"] = hc
        if ent:
            c["enterprise_customers"] = True
        return cli("evidence", "--run", fb.RUN1, self.jfile(domain + ".json", {"accounts": [
            {"domain": domain, "snapshot": "evidence/%s-size.md" % domain, "source_url": "x", "classes": [c]}]}), expect=None)

    def test_size_statement_values_are_checked_against_the_quote(self):
        fb.build(self.tmp)
        self.assertIn("appears in the quote", self.add_size("clearledger.example", hc=900)["problems"][0])
        self.assertIn("Fortune", self.add_size("clearledger.example", ent=True, quote="We are a team of 450 people serving")["problems"][0])
        self.assertTrue(self.add_size("clearledger.example", hc=450, ent=True)["ok"])
        (self.tmp / "lemlist" / "evidence" / "citadelsec.example-size.md").write_text("SYNTHETIC TEST TEXT.\n\n11.000+ kluge Köpfe mit Gestaltungsdrang\n")
        ok = cli("evidence", "--run", fb.RUN1, self.jfile("de.json", {"accounts": [{"domain": "citadelsec.example",
                 "snapshot": "evidence/citadelsec.example-size.md", "source_url": "x",
                 "classes": [{"code": "size_statement", "quote": "11.000+ kluge Köpfe mit Gestaltungsdrang", "headcount_min": 11000}]}]}), expect=None)
        self.assertTrue(ok["ok"], ok)  # German thousands separator

    def test_labels_propose_general_size_rule_and_replay_flips_with_disclosure(self):
        fb.build(self.tmp)
        self.add_size("clearledger.example", hc=450, ent=True)
        self.add_size("citadelsec.example", ent=True)
        cli("label", "kuvio.example", "keep", "--reason", "good_fit", "--synthetic", "--note", "role-played from evidence")
        cli("label", "clearledger.example", "reject", "--reason", "too_large", "--synthetic")
        cli("label", "citadelsec.example", "reject", "--reason", "too_large", "--synthetic")
        res = cli("propose-rules")
        props = res["proposals"] + res["low_confidence"]
        size = [p for p in props if p["change"] == "add_fit_rule"][0]
        self.assertEqual((size["rule"]["id"], size["rule"]["points"]), ("size_large", -10))
        self.assertFalse([p for p in props if p.get("code") == "too_large"])     # general rule instead of a domain list
        out = cli("apply-rule", size["id"])
        flips = {f["domain"]: f for f in out["flips"]}
        self.assertTrue(flips["clearledger.example"]["after"].startswith("dropped"))
        self.assertNotIn("kuvio.example", flips)
        report = Path(out["report"]).read_text()
        self.assertIn("synthetic labels (role-played from evidence); not a human review", report)
        cli("score", "--run", fb.RUN1)
        bd = json.loads(desk.Ledger("lemlist").one("SELECT breakdown FROM scores WHERE domain='clearledger.example' AND run_id=?", (fb.RUN1,))["breakdown"])
        self.assertTrue(any(i["rule"] == "size_large" and i["points"] == -10 for i in bd["fit_items"]))
        cli("render", "--run", fb.RUN1)
        self.assertIn("Synthetic labels (role-played from evidence); not a human review.",
                      (self.tmp / "lemlist" / "runs" / fb.RUN1 / "DESK.md").read_text())

    def test_reviewer_tool_tiers_via_propose_and_apply(self):
        fb.build(self.tmp)
        change = {"change": "tool_tiers", "requested_by": "reviewer (CP3 review)", "why": "enterprise suites signal a too-large buyer",
                  "smb": ["Instantly", "Apollo", "Smartlead", "La Growth Machine", "HeyReach", "Reply.io", "Woodpecker"],
                  "enterprise": ["Outreach", "Salesloft"]}
        pid = cli("propose", "--file", self.jfile("tiers.json", change))["proposal"]
        self.assertEqual(desk.Ledger("lemlist").active_version(), 1)
        out = cli("apply-rule", pid)
        self.assertEqual(out["rules_version"], 2)
        self.assertIn("Requested by: reviewer (CP3 review).", Path(out["report"]).read_text())
        led = desk.Ledger("lemlist")
        rules = led.rules()
        led.db.execute("UPDATE signals SET tools=? WHERE domain='kuvio.example'", (json.dumps(["Apollo", "Outreach"]),))
        st = desk.load_state(led, fb.RUN1)
        row = [r for r in desk.signal_rows(st, "kuvio.example", rules, "2026-11-16") if r["verified"]][0]
        self.assertEqual((row["tool_hits"], row["enterprise_stack"], row["tool_value"]), (["Apollo"], ["Outreach"], Decimal("7.6")))
        led.db.execute("UPDATE signals SET tools=? WHERE domain='kuvio.example'", (json.dumps(["Salesloft"]),))
        st = desk.load_state(led, fb.RUN1)
        row = [r for r in desk.signal_rows(st, "kuvio.example", rules, "2026-11-16") if r["verified"]][0]
        self.assertEqual(row["tool_value"], Decimal("0.0"))
        self.assertIn("enterprise_stack: Salesloft (0 points)", row["notes"])
        # the same post's tools line must not come back as uses_outbound_tooling fit once the tool bonus is 0 (CP4 replay bug)
        fit, items = desk.fit_score(st, "kuvio.example", rules, desk.signal_rows(st, "kuvio.example", rules, "2026-11-16"))
        self.assertEqual(fit, 26)
        self.assertFalse([i for i in items if i["rule"] == "uses_outbound_tooling" and i["counted"]])
        bad = dict(change, enterprise=["Gong"])
        self.assertIn("tool_tiers", cli("propose", "--file", self.jfile("bad.json", bad), expect=2)["problems"][0])
