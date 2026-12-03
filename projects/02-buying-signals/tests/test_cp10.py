"""CP10 user fixes: company snapshot on the review card, routine domain checks from company pages, and no paid run without
approved credits. Standard library only. Page text marked SYNTHETIC is invented for the test."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))
import desk  # noqa: E402
import fetch  # noqa: E402
import fixture_build as fb  # noqa: E402
from fixture_build import RUN1, cli  # noqa: E402

HOME = """# Kuvio

SYNTHETIC TEST PAGE. Kuvio builds AI agents that automate payment reconciliation for finance teams.

Founded in 2023, Kuvio is a team of 25 people across Buenos Aires and Santiago.

We raised a $4M seed round led by a fintech fund to grow across Latin America.
"""
ACME_HOME = """# Acme Test

SYNTHETIC TEST PAGE. Acme Test sells scheduling software to logistics companies and their dispatch teams.
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cp10-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)
        fb.build(self.tmp)   # kuvio.example ranked 62.2: in the review queue

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def home(self, domain, text, name=None, url=None):
        raw = self.tmp / ("%s.md" % domain)
        raw.write_text(text)
        return fetch.snapshot("lemlist", RUN1, raw, url or "https://%s/" % domain, "2026-11-24T10:00Z", name or "%s-home.md" % domain,
                              page="company_home")["snapshot"]

    def snap(self, entry, expect=0):
        return cli("company-snapshot", "--run", RUN1, self.jfile("c.json", {"accounts": [entry]}), expect=expect)

    def card(self, domain="kuvio.example"):
        out = cli("review", "--run", RUN1, "--queue")
        i = [c["domain"] for c in out["cards"]].index(domain)
        return out["card_text"][i].split("\n")


class TestCard(Base):
    def test_card_has_five_lines_and_unknowns_without_a_company_page(self):
        lines = self.card()   # CP11: the job-post Size line merged into the company line, so 5 lines (cap 6)
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[4], "Company: unknown · Size: unknown · Stage: unknown · Domain: verified")

    def test_card_shows_gated_company_values(self):
        s = self.home("kuvio.example", HOME)
        self.snap({"domain": "kuvio.example", "snapshot": s,
                   "sells": {"quote": "Kuvio builds AI agents that automate payment reconciliation for finance teams.", "names": "AI agents that automate payment reconciliation"},
                   "size": {"quote": "Kuvio is a team of 25 people across Buenos Aires", "headcount_min": 25},
                   "stage": {"quote": "We raised a $4M seed round led by a fintech fund", "stage": "seed"}})
        self.assertEqual(self.card()[4], "Company: “Kuvio builds AI agents that automate payment reconciliation for finance teams.”"
                         " · Size: “Kuvio is a team of 25 people across Buenos Aires”"
                         " · Stage: “We raised a $4M seed round led by a fintech fund” · Domain: verified")

    def test_missing_values_stay_unknown(self):
        s = self.home("kuvio.example", HOME)
        self.snap({"domain": "kuvio.example", "snapshot": s,
                   "sells": {"quote": "Kuvio builds AI agents that automate payment reconciliation for finance teams.", "names": "AI agents that automate payment reconciliation"}})
        self.assertTrue(self.card()[4].endswith("· Size: unknown · Stage: unknown · Domain: verified"))
        self.snap({"domain": "kuvio.example", "url": "https://kuvio.example/", "result": "unreadable"})
        led = desk.Ledger("lemlist")
        self.assertEqual([r["result"] for r in led.q("SELECT result FROM company_reads ORDER BY id")], ["read", "unreadable"])


class TestGate(Base):
    def test_snapshot_values_pass_the_quote_gate(self):
        s = self.home("kuvio.example", HOME)
        p = self.snap({"domain": "kuvio.example", "snapshot": s, "sells": {"quote": "Kuvio sells reconciliation software to banks"}}, expect=2)
        self.assertIn("sells", p["problems"][0])                                       # not on the page: refused
        p = self.snap({"domain": "kuvio.example", "snapshot": s, "sells": {"quote": "AI agents"}}, expect=2)
        self.assertTrue(any("5 words" in x or "words" in x for x in p["problems"]))    # too short
        p = self.snap({"domain": "kuvio.example", "snapshot": s,
                       "size": {"quote": "Kuvio is a team of 25 people across Buenos Aires", "headcount_min": 250}}, expect=2)
        self.assertIn("headcount_min", p["problems"][0])
        p = self.snap({"domain": "kuvio.example", "snapshot": s,
                       "stage": {"quote": "Founded in 2023, Kuvio is a team of 25 people", "stage": "series_a"}}, expect=2)
        self.assertIn("never inferred", p["problems"][0])                             # a stage must be stated, not guessed
        self.assertEqual(desk.company_snapshot(desk.Ledger("lemlist"), "kuvio.example"), {})

    def test_a_page_that_does_not_name_the_company_gives_no_values(self):
        s = self.home("kuvio.example", "# TERRAFIELD\n\nSYNTHETIC: Terrafield Instruments sells soil and atmosphere sensors to researchers.\n")
        p = self.snap({"domain": "kuvio.example", "snapshot": s,
                       "sells": {"quote": "Terrafield Instruments sells soil and atmosphere sensors to researchers.", "names": "soil and atmosphere sensors"}}, expect=2)
        self.assertIn("does not name 'Kuvio'", p["problems"][0])
        self.snap({"domain": "kuvio.example", "url": "https://kuvio.example/", "result": "other_company"})
        self.assertEqual(desk.company_snapshot(desk.Ledger("lemlist"), "kuvio.example"), {})

    def test_only_company_pages_feed_the_snapshot(self):
        job = desk.Ledger("lemlist").one("SELECT snapshot FROM signals WHERE domain='kuvio.example' AND quote IS NOT NULL")["snapshot"]
        p = self.snap({"domain": "kuvio.example", "snapshot": job, "sells": {"quote": "x y z w v"}}, expect=2)
        self.assertIn("company_home", p["problems"][0])

    def test_snapshot_never_changes_scores_and_survives_new_job_evidence(self):
        led = desk.Ledger("lemlist")
        before = {d: str(r["total"]) for d, r in desk.evaluate(led, RUN1, led.rules()).items()}
        s = self.home("kuvio.example", HOME)
        self.snap({"domain": "kuvio.example", "snapshot": s,
                   "size": {"quote": "Kuvio is a team of 25 people across Buenos Aires", "headcount_min": 25}})
        led = desk.Ledger("lemlist")
        self.assertEqual({d: str(r["total"]) for d, r in desk.evaluate(led, RUN1, led.rules()).items()}, before)
        cli("evidence", "--run", RUN1, str(HERE / "fixtures" / "run1_evidence.json"))   # job-page evidence again
        self.assertIn("size", desk.company_snapshot(desk.Ledger("lemlist"), "kuvio.example"))


class TestDomains(Base):
    def guessed(self):
        led = desk.Ledger("lemlist")   # TEST: kuvio's domain recorded as a wrong guess
        led.db.execute("UPDATE accounts SET domain_source='inferred_slug' WHERE domain='kuvio.example'")
        led.db.commit() if led.db.in_transaction else None

    def test_own_homepage_naming_the_company_verifies_a_guess(self):
        self.guessed()
        s = self.home("kuvio.example", HOME)
        out = self.snap({"domain": "kuvio.example", "snapshot": s,
                         "sells": {"quote": "Kuvio builds AI agents that automate payment reconciliation for finance teams.", "names": "AI agents that automate payment reconciliation"}})
        self.assertEqual(out["domains_verified"], ["kuvio.example"])
        led = desk.Ledger("lemlist")
        self.assertEqual(led.one("SELECT domain_source FROM accounts WHERE domain='kuvio.example'")["domain_source"], "company_page")
        self.assertIn("company homepage https://kuvio.example/ names 'Kuvio'",
                      led.q("SELECT detail FROM audit WHERE action='domain-verified'")[-1]["detail"])

    def test_wrong_guess_is_corrected_from_the_real_homepage(self):
        self.guessed()
        led = desk.Ledger("lemlist")
        led.db.execute("UPDATE accounts SET name='Acme Test' WHERE domain='kuvio.example'")   # TEST: reuse kuvio's rows as 'Acme Test'
        led.db.commit() if led.db.in_transaction else None
        other = self.home("unrelated.example", "# Something else\n\nSYNTHETIC: a different company sells garden furniture online.\n")
        self.assertFalse(cli("verify-domain", "--domain", "kuvio.example", "--snapshot", other)["verified"])   # doesn't name it
        s = self.home("acmetest.example", ACME_HOME)
        out = cli("verify-domain", "--domain", "kuvio.example", "--snapshot", s, "--correct-to", "acmetest.example")
        self.assertEqual((out["domain"], out["verified"]), ("acmetest.example", True))
        self.assertIn("company homepage", out["how"])
        self.assertTrue(desk.Ledger("lemlist").q("SELECT 1 FROM audit WHERE action='domain-corrected'"))

    def test_plan_reads_the_queue_and_unverified_tier_accounts_and_skips_fresh_reads(self):
        plan = cli("company-plan", "--run", RUN1)
        self.assertEqual([t["domain"] for t in plan["targets"]], ["kuvio.example"])
        self.assertEqual(plan["estimated_credits"], 1)
        s = self.home("kuvio.example", HOME)
        self.snap({"domain": "kuvio.example", "snapshot": s,
                   "sells": {"quote": "Kuvio builds AI agents that automate payment reconciliation for finance teams.", "names": "AI agents that automate payment reconciliation"}})
        plan = cli("company-plan", "--run", RUN1)
        self.assertEqual((plan["targets"], plan["read_recently"]), ([], ["kuvio.example"]))


class TestPlanTrail(Base):
    def test_tier_account_with_no_domain_code_trail_is_planned_for_a_read(self):
        led = desk.Ledger("lemlist")   # TEST: clearledger looks hand-typed and sits in worth attention; kuvio is already labelled
        led.audit("domain-source", {"domain": "clearledger.example", "domain_source": "board", "transcribed": True, "how": "TEST: typed by hand"})
        led.db.execute("UPDATE scores SET total='55.0' WHERE run_id=? AND domain='clearledger.example'", (RUN1,))
        led.db.commit() if led.db.in_transaction else None
        cli("label", "clearledger.example", "keep", "--reason", "good_fit", "--reviewer", "Test Reviewer")
        plan = cli("company-plan", "--run", RUN1)
        self.assertIn(("clearledger.example", "domain has no code trail"), [(t["domain"], t["why"]) for t in plan["targets"]])


class TestPaidRunGate(Base):
    def test_run_start_refuses_without_approved_credits(self):
        bad = cli("run-start", "--run", "r-new", "--date", "2026-11-24", "--backfill-reason", "test", expect=2)
        self.assertIn("--approved-credits", bad["problems"][0])
        self.assertIsNone(desk.Ledger("lemlist").one("SELECT 1 FROM runs WHERE run_id='r-new'"))

    def test_guard_is_the_lower_of_approved_and_rules(self):
        out = cli("run-start", "--run", "r-new", "--date", "2026-11-24", "--backfill-reason", "test", "--approved-credits", "40")
        self.assertEqual(out["credit_guard"], 40)
        stop = cli("cost", "--run", "r-new", "--step", "jobs search", "--credits", "40", expect=3)
        self.assertIn("guard 40 (approved)", stop["stop"])
        out = cli("run-start", "--run", "r-big", "--date", "2026-11-24", "--backfill-reason", "test", "--approved-credits", "900")
        self.assertEqual(out["credit_guard"], 300)


if __name__ == "__main__":
    unittest.main()
