"""Tests for the CP4 review: rules v4 (tool-evidence strength, enterprise lists, Amplemarket, >=1,000-staff exclusion)
and code fixes 3-8. Standard library only. Page text marked SYNTHETIC is invented for the test; the rest is from the
anonymised fixtures (tests/fixtures/, based on real rows saved 16 Nov 2026)."""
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

TIERS = {"change": "tool_tiers", "requested_by": "reviewer (CP3 review)", "why": "enterprise suites signal a too-large buyer",
         "smb": ["Instantly", "Apollo", "Smartlead", "La Growth Machine", "HeyReach", "Reply.io", "Woodpecker"],
         "enterprise": ["Outreach", "Salesloft"]}
STRENGTH = {"change": "tool_evidence", "requested_by": "reviewer (CP4 review, required 1)",
            "why": "candidate-requirement tool lists are weaker evidence than company use",
            "add_smb": ["Amplemarket"], "add_competitor_domains": ["amplemarket.com"],
            "evidence_strength": {
                "company_use_patterns": [r"\b(we|our team) (use|uses|leverage|run|rely on)\b", r"\bour (sales |tech |outbound )?stack\b",
                                         r"\byou(['’]ll| will) (use|run|work with|own)\b", r"\balready part of\b",
                                         r"^\s*(use|leverage|maintain|keep)\b"],
                "requirement_patterns": [r"\bexperience (with|using|in)\b", r"\bexperiencia (con|en)\b", r"\bfamiliar(ity)? with\b",
                                         r"\bproficien(t|cy) (in|with)\b", r"\bknowledge of\b", r"\bcomfortable (using|with)\b",
                                         r"\bunderstanding of\b", r"\ba plus\b", r"\bnice to have\b"],
                "requirement_factor": 0.5, "enterprise_list_zeroes_smb": True}}
ASHBY_PAGE = """- [![Acme Test](https://app.ashbyhq.com/api/images/org-theme-wordmark/e595690e-2c45-4f5c-943e-4e282fb2d6d3/7a6c282a-c110-4de3-a82a-325106586e59.png)](https://acmetest.example/)
- [Back to Acme Test’s Job Listings](https://jobs.ashbyhq.com/acme-test)

# Sales Development Representative (SDR)

SYNTHETIC TEST PAGE. Acme Test sells scheduling software to logistics companies and their dispatch teams.

You will run outbound prospecting sequences to new accounts every day.

[Powered by Ashby](https://www.ashbyhq.com/)
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cp5-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def v4(self):
        fb.build(self.tmp)
        cli("apply-rule", cli("propose", "--file", self.jfile("t.json", TIERS))["proposal"])
        return cli("apply-rule", cli("propose", "--file", self.jfile("s.json", STRENGTH))["proposal"])

    def kuvio_row(self, tools, quote):
        led = desk.Ledger("lemlist")
        led.db.execute("UPDATE signals SET tools=?, tools_quote=? WHERE domain='kuvio.example' AND quote IS NOT NULL",
                       (json.dumps(tools), quote))
        st = desk.load_state(led, fb.RUN1)
        return [r for r in desk.signal_rows(st, "kuvio.example", led.rules(), "2026-11-16") if r["verified"]][0]


class TestToolEvidenceStrength(Base):
    def test_requirement_line_gets_half_company_use_gets_full(self):
        out = self.v4()
        self.assertEqual(out["rules_version"], 3)
        rules = desk.Ledger("lemlist").rules()
        self.assertIn("Amplemarket", rules["signals"]["types"]["tool_named"]["tiers"]["smb"])
        # the (anonymised) Kuvio line is a candidate requirement ("Experiencia con ...")
        row = self.kuvio_row(["Apollo", "Instantly"], "Experiencia con herramientas de outreach automatizado (Apollo, Lemlist, Instantly o similar)")
        self.assertEqual((row["tool_strength"], row["tool_value"]), ("candidate_requirement", Decimal("3.8")))
        row = self.kuvio_row(["Apollo", "Instantly"], "You'll use Apollo and Instantly to run every sequence.")  # SYNTHETIC line
        self.assertEqual((row["tool_strength"], row["tool_value"]), ("company_use", Decimal("7.6")))

    def test_list_naming_an_enterprise_suite_gives_no_smb_bonus(self):
        self.v4()
        # a real posting's line (anonymised): Apollo next to Salesloft and Outreach
        row = self.kuvio_row(["Apollo", "Outreach", "Salesloft"],
                             "Proficient in tools like Salesloft, Outreach, Apollo.io for sequencing, follow-ups and pipeline hygiene.")
        self.assertEqual(row["tool_value"], Decimal("0.0"))
        self.assertEqual((row["enterprise_stack"], row["smb_zeroed"]), (["Outreach", "Salesloft"], ["Apollo"]))

    def test_amplemarket_is_an_smb_tool_and_its_domain_a_competitor(self):
        self.v4()
        row = self.kuvio_row(["Amplemarket"], "Experience with tools such as HubSpot, Amplemarket, Clay or Nooks.")  # a real posting's line (anonymised)
        self.assertEqual((row["tool_hits"], row["tool_value"]), (["Amplemarket"], Decimal("3.8")))
        self.assertIn("amplemarket.com", desk.named_competitor_domains(desk.Ledger("lemlist").rules()))


class TestSizeExclusionAndHosts(Base):
    def test_thousand_plus_staff_is_excluded_as_too_large(self):
        fb.build(self.tmp)
        (self.tmp / "lemlist" / "evidence" / "clearledger.example-size.md").write_text("SYNTHETIC TEST TEXT.\n\nJoin our 2,300 employees across 40 countries.\n")
        cli("evidence", "--run", fb.RUN1, self.jfile("c.json", {"accounts": [{"domain": "clearledger.example", "snapshot": "evidence/clearledger.example-size.md",
            "source_url": "x", "classes": [{"code": "size_statement", "quote": "Join our 2,300 employees across 40 countries.", "headcount_min": 2300}]}]}))
        pid = cli("propose", "--file", self.jfile("x.json", {"change": "size_exclusion", "min_headcount": 1000,
                  "requested_by": "reviewer (CP4 review, required 2)", "why": "a 1,000+ company is not lemlist's buyer"}))["proposal"]
        out = cli("apply-rule", pid)
        self.assertTrue(any(f["domain"] == "clearledger.example" and f["after"].startswith("dropped") and "too_large" in f["after"]
                            for f in out["flips"]))
        bad = cli("propose", "--file", self.jfile("y.json", {"change": "size_exclusion", "min_headcount": 150,
                  "requested_by": "t", "why": "t"}), expect=2)
        self.assertIn("min_headcount", bad["problems"][0])

    def test_payroll_ats_hosts_are_never_the_employer(self):
        fb.build(self.tmp)
        cli("run-start", "--run", "r2", "--date", "2026-11-18", "--fixture")
        out = cli("ingest", "--run", "r2", self.jfile("r.json", {"rows": [{"type": "hiring_outbound", "title": "Sales Development Representative",
              "company": "Clipcard", "domain": "adp.com", "domain_source": "company_page", "source_url": "https://uk.indeed.example/clip",
              "fetch_tool": "t", "fetched_at": "2026-11-18"}]}))
        self.assertEqual(out["dropped"][0]["reason_code"], "blocked_domain_host")
        self.assertEqual(fetch.ATS_HOSTS["adp.com"], 0)
        led = desk.Ledger("lemlist")  # an account that got in before the fix drops at scoring
        led.db.execute("INSERT INTO accounts VALUES('ultipro.com','WebPhys','company_page',NULL,?)", (fb.RUN1,))
        led.db.execute("INSERT INTO signals(id, run_id, domain, type, title, source_url, fetch_tool, fetched_at, posted_date, board_status) "
                       "VALUES('sig_u', ?, 'ultipro.com', 'hiring_outbound', 'SDR', 'https://x.example/u', 't', '2026-11-16', '2026-11-15', 'open')", (fb.RUN1,))
        res = desk.evaluate(led, fb.RUN1, led.rules())["ultipro.com"]
        self.assertEqual((res["status"], res["reason"]), ("dropped", "blocked_domain_host"))


class TestCRMAndLearningFixes(Base):
    def test_reject_label_keeps_account_out_of_crm_diff_with_provenance(self):
        fb.build(self.tmp)
        self.assertEqual([o["domain"] for o in cli("crm-propose", "--run", fb.RUN1)["excluded"]], [])
        cli("label", "kuvio.example", "reject", "--reason", "weak_fit", "--synthetic")
        out = cli("crm-propose", "--run", fb.RUN1)
        diff = json.loads((self.tmp / "lemlist" / "runs" / fb.RUN1 / "crm_diff.json").read_text())
        self.assertEqual(diff["ops"], [])
        self.assertEqual(diff["excluded"][0]["domain"], "kuvio.example")
        self.assertIn("synthetic label, role-played from evidence; not a human review", diff["excluded"][0]["why"])
        import crm
        self.assertEqual(crm.diff_hash(diff), out["diff_hash"])  # the exclusions are part of what the approver signs

    def test_skeptic_verdict_carries_forward_only_for_same_posting_and_page(self):
        fb.build(self.tmp)
        led = desk.Ledger("lemlist")
        cli("skeptic", "--run", fb.RUN1, self.jfile("s.json", {"reviews": [
            {"domain": "kuvio.example", "verdict": "downgrade", "signal_ids": [r["id"] for r in led.q("SELECT id FROM signals WHERE domain='kuvio.example'")],
             "note": "test downgrade"}]}))
        cli("run-start", "--run", "r2", "--date", "2026-11-23", "--fixture")
        st = desk.load_state(desk.Ledger("lemlist"), "r2")
        self.assertEqual((st["skeptic"]["kuvio.example"]["verdict"], st["skeptic"]["kuvio.example"]["carried_from"]), ("downgrade", fb.RUN1))
        # the page changes (new cleaned snapshot) -> no carry, a fresh review is needed
        led = desk.Ledger("lemlist")
        snap = led.one("SELECT snapshot FROM signals WHERE domain='kuvio.example' AND quote IS NOT NULL")["snapshot"]
        p = self.tmp / "lemlist" / snap
        p.write_text(p.read_text() + "\nSYNTHETIC: the page changed.\n")
        self.assertNotIn("kuvio.example", desk.load_state(desk.Ledger("lemlist"), "r2")["skeptic"])


class TestDomainTrail(Base):
    def ashby(self):
        fb.build(self.tmp)
        cli("run-start", "--run", "2026-11-20", "--date", "2026-11-20", "--backfill-reason", "test", "--approved-credits", "300")
        raw = self.tmp / "a.md"; raw.write_text(ASHBY_PAGE)
        url = "https://jobs.ashbyhq.com/acme-test/123"
        fetch.snapshot("lemlist", "2026-11-20", raw, url, "2026-11-20T10:00Z", "acme-test.com-full.md")
        cli("ingest", "--run", "2026-11-20", self.jfile("r.json", {"rows": [{"type": "hiring_outbound", "title": "SDR", "company": "Acme Test",
            "domain": "acme-test.com", "domain_source": "inferred_slug", "source_url": url, "fetch_tool": "t", "fetched_at": "2026-11-20"}]}))
        return url

    def test_cleaner_keeps_the_ats_header_logo_link(self):
        cleaned, counts = fetch.clean_page(ASHBY_PAGE)
        self.assertIn("[Acme Test](https://acmetest.example/)", cleaned)
        self.assertEqual(counts["logo_link_kept"], 1)

    def test_ats_header_corrects_a_wrong_guessed_domain_with_audit(self):
        url = self.ashby()
        out = cli("verify-domain", "--domain", "acme-test.com", "--snapshot", "evidence/acme-test.com-full.md")
        self.assertFalse(out["verified"])
        self.assertIn("acmetest.example", out["page_links"])
        self.assertNotIn("ashbyhq.com", out["page_links"])  # 'Back to ... Job Listings' and 'Powered by' point at the ATS
        self.assertIn("is not linked", cli("verify-domain", "--domain", "acme-test.com", "--snapshot", "evidence/acme-test.com-full.md",
                                           "--correct-to", "acme.example", expect=2)["problems"][0])
        cli("verify-domain", "--domain", "acme-test.com", "--snapshot", "evidence/acme-test.com-full.md", "--correct-to", "acmetest.example")
        led = desk.Ledger("lemlist")
        self.assertEqual(led.one("SELECT domain, domain_source FROM signals s JOIN accounts a USING(domain) WHERE source_url=?", (url,))[:],
                         ("acmetest.example", "company_page"))
        self.assertTrue(led.q("SELECT 1 FROM audit WHERE action='domain-corrected'"))
        # a later row with the old guess lands on the corrected account
        cli("run-start", "--run", "r3", "--date", "2026-11-27", "--fixture")
        cli("ingest", "--run", "r3", self.jfile("r3.json", {"rows": [{"type": "hiring_outbound", "title": "SDR II", "company": "Acme Test",
            "domain": "acme-test.com", "domain_source": "inferred_slug", "source_url": url + "-2", "fetch_tool": "t", "fetched_at": "2026-11-27"}]}))
        self.assertIsNone(desk.Ledger("lemlist").one("SELECT 1 FROM accounts WHERE domain='acme-test.com'"))

    def test_every_account_has_a_domain_source_audit_row(self):
        self.ashby()
        led = desk.Ledger("lemlist")
        audited = {json.loads(r["detail"])["domain"] for r in led.q("SELECT detail FROM audit WHERE action='domain-source'")}
        self.assertEqual(audited, {r["domain"] for r in led.q("SELECT domain FROM accounts")})

    def test_transcribed_only_domain_stays_out_of_crm(self):
        fb.build(self.tmp)
        led = desk.Ledger("lemlist")
        led.audit("domain-source", {"domain": "kuvio.example", "domain_source": "board", "transcribed": True, "how": "SYNTHETIC: typed by hand"})
        led.db.commit() if led.db.in_transaction else None
        out = cli("crm-propose", "--run", fb.RUN1)
        self.assertIn("no code trail", out["excluded"][0]["why"])


class TestOpenEndedHeadcount(unittest.TestCase):
    def test_lower_bound_counts_cannot_support_a_bounded_bracket(self):
        self.assertFalse(desk.bounded_headcount("We have offices on three continents and 100+ colleagues worldwide"))   # real posting, anonymised
        self.assertFalse(desk.bounded_headcount("Our team of 160+ is driven by curiosity and a love of building things."))  # real posting, anonymised
        self.assertFalse(desk.bounded_headcount("we have grown into a diverse team of over 60 people"))  # SYNTHETIC
        self.assertTrue(desk.bounded_headcount("We are a team of 35 people in Madrid and Lisbon"))  # SYNTHETIC
        self.assertTrue(desk.bounded_headcount("Between 51 and 200 employees work here today"))    # SYNTHETIC


class TestDatesAndCost(Base):
    def test_run_dates_are_utc_and_same_day_runs_keep_their_order(self):
        fb.build(self.tmp)
        self.assertIn("UTC", cli("run-start", "--run", "x", "--date", "2031-01-01", expect=2)["problems"][0])
        cli("run-start", "--run", "same-day", "--date", "2026-11-16", "--fixture")
        led = desk.Ledger("lemlist")
        self.assertEqual(led.runs_before("same-day"), [fb.RUN1])
        self.assertEqual(led.runs_before(fb.RUN1), [])
        self.assertNotIn("same-day", led.runs_upto("2026-11-16", run_id=fb.RUN1))
        self.assertIsNone(led.previous_run(fb.RUN1))

    def test_cost_table_shows_tokens_and_estimate(self):
        self.assertEqual(desk.est_model_cost(1000000, "claude-opus-5-5"), Decimal("5.60"))   # 0.9 x 4 + 0.1 x 20
        self.assertEqual(desk.est_model_cost(1000000, "claude-haiku-5-5"), Decimal("0.14"))  # 0.9 x 0.10 + 0.1 x 0.50
        self.assertIsNone(desk.est_model_cost(None, "claude-opus-5-5"))
        fb.build(self.tmp)
        cli("cost", "--run", fb.RUN1, "--step", "extractor agent", "--credits", "0", "--calls", "0", "--model-calls", "1",
            "--tokens", "100000", "--model", "claude-opus-5-5")
        self.assertIn("Unknown model", cli("cost", "--run", fb.RUN1, "--step", "x", "--credits", "0", "--model", "gpt-x", expect=2)["problems"][0])
        cli("render", "--run", fb.RUN1)
        md = (self.tmp / "lemlist" / "runs" / fb.RUN1 / "DESK.md").read_text()
        self.assertIn("| extractor agent | 0 | 0 | 1 | 100,000 (claude-opus-5-5) | $0.56 |", md)


if __name__ == "__main__":
    unittest.main()
