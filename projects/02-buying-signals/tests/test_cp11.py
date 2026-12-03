"""CP11 follow-ups: clean-v4 for company pages, cachedAt, product-naming quotes, merged Size line, provider records as weaker
evidence, about/careers planning. Standard library only. Page text marked SYNTHETIC is invented for the test."""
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
from fixture_build import RUN1, cli  # noqa: E402

FORM_PAGE = """# Valoris-like page

SYNTHETIC: Join us at our event.

First Name

Email: someone@example.com

SYNTHETIC: Kuvio is the AI reconciliation platform for finance teams across Latin America.

[About us](https://kuvio.example/about) [Careers](https://kuvio.example/careers) [Blog](https://kuvio.example/blog) [Team 25 event](https://kuvio.example/team-25) [Jobs board](https://community.kuvio.example/jobs) [Company](https://kuvio.example/#)
"""
HOME = """# Kuvio

SYNTHETIC TEST PAGE. Kuvio builds AI agents that automate payment reconciliation for finance teams.

Our news articles are free to read and will stay that way.
"""
SELLS = {"quote": "Kuvio builds AI agents that automate payment reconciliation for finance teams.",
         "names": "AI agents that automate payment reconciliation"}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cp11-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)
        fb.build(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def home(self, text, name="kuvio.example-home.md", url="https://kuvio.example/", cached=None):
        raw = self.tmp / (name + ".raw")
        raw.write_text(text)
        return fetch.snapshot("lemlist", RUN1, raw, url, "2026-11-25T10:00Z", name, page="company_home", cached_at=cached)["snapshot"]

    def snap(self, entry, expect=0):
        return cli("company-snapshot", "--run", RUN1, self.jfile("c.json", {"accounts": [entry]}), expect=expect)

    def line(self):
        out = cli("review", "--run", RUN1, "--queue")
        return out["card_text"][[c["domain"] for c in out["cards"]].index("kuvio.example")].split("\n")[-1]

    def provider(self, record):
        raw = self.tmp / "prov.json"
        raw.write_text(json.dumps(record))
        return fetch.provider_page("lemlist", RUN1, raw, "kuvio.example", "apollo", "2026-11-25T10:00Z")["snapshot"]


class TestCleanV4(Base):
    def test_company_pages_skip_the_form_cut_but_drop_contact_lines(self):
        cleaned, counts = fetch.clean_page(FORM_PAGE, page="company_home")
        self.assertIn("AI reconciliation platform", cleaned)
        self.assertNotIn("someone@example.com", cleaned)
        self.assertEqual(counts["form_cut"], 0)
        job, jc = fetch.clean_page(FORM_PAGE)                       # job pages keep the clean-v3 behaviour
        self.assertNotIn("AI reconciliation platform", job)
        self.assertGreater(jc["form_cut"], 0)
        self.assertGreaterEqual(int(fetch.CLEAN_RULES_VERSION.split("-v")[1]), 4)   # v4 introduced this; v5 (CP12) keeps it

    def test_cached_at_is_stored_next_to_the_scrape_time(self):
        s = self.home(HOME, cached="2026-11-24T16:42:00Z")
        man = desk.full_page_snapshots(desk.Ledger("lemlist"))[s]
        self.assertEqual((man["fetched_at"], man["cached_at"]), ("2026-11-25T10:00Z", "2026-11-24T16:42:00Z"))
        self.assertIn("fetched 2026-11-25T10:00Z · cached 2026-11-24T16:42:00Z", (self.tmp / "lemlist" / s).read_text().split("\n")[0])


class TestWeakQuotes(Base):
    def test_sells_must_name_a_product_or_category(self):
        s = self.home(HOME)
        weak = {"quote": "Our news articles are free to read and will stay that way."}
        self.assertIn("give `names`", self.snap({"domain": "kuvio.example", "snapshot": s, "sells": weak}, expect=2)["problems"][0])
        p = self.snap({"domain": "kuvio.example", "snapshot": s, "sells": dict(weak, names="news")}, expect=2)["problems"][0]
        self.assertIn("more than generic words", p)
        p = self.snap({"domain": "kuvio.example", "snapshot": s, "sells": dict(SELLS, names="reconciliation software")}, expect=2)["problems"][0]
        self.assertIn("words from the quote", p)
        self.snap({"domain": "kuvio.example", "snapshot": s, "sells": SELLS})
        self.assertIn("Company: \u201cKuvio builds AI agents", self.line())

    def test_a_legacy_quote_without_names_shows_unknown(self):
        s = self.home(HOME)
        led = desk.Ledger("lemlist")   # TEST: a CP10-style stored value (no `names`)
        led.db.execute("INSERT INTO evidence(id, run_id, domain, kind, code, quote, snapshot, source_url, value, superseded) "
                       "VALUES('ev_legacy', ?, 'kuvio.example', 'company', 'sells', 'Our news articles are free to read and will stay that way.', ?, "
                       "'https://kuvio.example/', NULL, 0)", (RUN1, s))
        led.db.commit() if led.db.in_transaction else None
        self.assertTrue(self.line().startswith("Company: unknown"))


class TestSizeMerge(Base):
    def job_size(self):
        led = desk.Ledger("lemlist")   # TEST: a size statement from the job post
        snap = led.one("SELECT snapshot FROM signals WHERE domain='kuvio.example' AND quote IS NOT NULL")["snapshot"]
        led.db.execute("INSERT INTO evidence(id, run_id, domain, kind, code, quote, snapshot, source_url, value, superseded) "
                       "VALUES('ev_jobsize', ?, 'kuvio.example', 'class', 'size_statement', 'a team of 25 people in Buenos Aires', ?, 'x', "
                       "'{\"headcount_min\": 25}', 0)", (RUN1, snap))
        led.db.commit() if led.db.in_transaction else None

    def test_job_post_size_appears_on_the_company_line_labelled(self):
        self.job_size()
        lines = cli("review", "--run", RUN1, "--queue")["card_text"][0].split("\n")
        self.assertEqual(len(lines), 5)
        self.assertFalse([l for l in lines[:-1] if l.startswith("Size:")])
        self.assertIn("Size: \u201ca team of 25 people in Buenos Aires\u201d (job post)", lines[-1])

    def test_provider_data_is_labelled_and_only_fills_unknowns(self):
        rec = {"provider": "apollo", "organization": {"name": "Kuvio", "estimated_num_employees": 40, "latest_funding_stage": "Seed",
                                                      "primary_phone": {"number": "+1 555 0100 222"}, "founder_email": "x@kuvio.example"}}
        s = self.provider(rec)
        page = (self.tmp / "lemlist" / s).read_text()
        self.assertIn("NOT the company's own words", page)
        self.assertNotIn("555", page)
        self.assertNotIn("x@kuvio.example", page)
        bad = self.snap({"domain": "kuvio.example", "snapshot": s, "size": {"line": "employees: 40"}}, expect=2)
        self.assertIn("one whole line", bad["problems"][0])
        self.snap({"domain": "kuvio.example", "snapshot": s,
                   "size": {"line": "organization.estimated_num_employees: 40", "headcount_min": 40},
                   "stage": {"line": "organization.latest_funding_stage: Seed", "stage": "seed"}})
        line = self.line()
        self.assertIn("Size: 40 (provider data)", line)
        self.assertIn("Stage: Seed (provider data)", line)
        # the company's own words win, and provider data cannot replace them
        h = self.home("# Kuvio\n\nSYNTHETIC: Kuvio is a team of 25 people across two offices.\n", name="kuvio.example-about.md",
                      url="https://kuvio.example/about")
        self.snap({"domain": "kuvio.example", "snapshot": h, "size": {"quote": "Kuvio is a team of 25 people across two offices.",
                                                               "headcount_min": 25}})
        self.assertIn("Size: \u201cKuvio is a team of 25 people across two offices.\u201d", self.line())
        again = self.snap({"domain": "kuvio.example", "snapshot": s,
                           "size": {"line": "organization.estimated_num_employees: 40", "headcount_min": 40}}, expect=2)
        self.assertIn("only for unknowns", again["problems"][0])


class TestProviderKeys(Base):
    def test_camel_case_headcount_keys_are_kept_and_regeneration_never_overwrites(self):
        rec = {"provider": "thecompaniesapi", "data": {"name": "Kuvio", "totalEmployees": "50-200", "totalEmployeesExact": 91,
                                                        "contactEmail": "x@kuvio.example", "fundingStage": "Seed"}}
        s = self.provider(rec)
        page = (self.tmp / "lemlist" / s).read_text()
        self.assertIn("data.totalEmployeesExact: 91", page)
        self.assertIn("data.totalEmployees: 50-200", page)
        self.assertNotIn("x@kuvio.example", page)
        again = fetch.provider_page("lemlist", RUN1, self.tmp / "prov.json", "kuvio.example", "thecompaniesapi", "2026-11-25T11:00Z")
        self.assertEqual(again["snapshot"], "evidence/kuvio.example-provider-2.md")   # same raw record, new page, old one kept
        self.assertTrue((self.tmp / "lemlist" / s).exists())


class TestAboutPlan(Base):
    def test_about_and_careers_links_come_from_the_saved_homepage(self):
        s = self.home(FORM_PAGE)
        self.snap({"domain": "kuvio.example", "snapshot": s, "sells": {"quote": "Kuvio is the AI reconciliation platform for finance teams across Latin America.",
                                                                 "names": "AI reconciliation platform"}})
        plan = cli("company-plan", "--run", RUN1, "--about")
        t = [x for x in plan["targets"] if x["domain"] == "kuvio.example"][0]
        self.assertEqual(t["missing"], ["size", "stage"])
        self.assertEqual(t["about_links"], ["https://kuvio.example/about", "https://kuvio.example/careers"])
        self.assertEqual(plan["estimated_credits"], 1)

    def test_sonnet_cost_is_logged_with_model_and_tokens(self):
        self.assertEqual(desk.est_model_cost(1000000, "claude-sonnet-5-5"), Decimal("2.80"))
        out = cli("cost", "--run", RUN1, "--step", "snapshot extraction", "--credits", "0", "--calls", "0", "--model-calls", "1",
                  "--tokens", "50000", "--model", "claude-sonnet-5-5")
        self.assertEqual(out["tokens"], 50000)


if __name__ == "__main__":
    unittest.main()
