"""CP12 fixes: conflicting provider headcounts are shown as conflicting; company pages are cleaned by code (logo walls,
hidden form fields). Standard library only. Records and page text here are SYNTHETIC test data."""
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


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cp12-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)
        fb.build(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def provider(self, about, name="raw.json"):
        raw = self.tmp / name
        raw.write_text(json.dumps({"provider": "thecompaniesapi", "data": {"about": dict({"name": "Kuvio"}, **about)}}))
        return fetch.provider_page("lemlist", RUN1, raw, "kuvio.example", "thecompaniesapi", "2026-11-25T10:00Z")["snapshot"]

    def store(self, snap, line):
        p = self.tmp / "c.json"
        p.write_text(json.dumps({"accounts": [{"domain": "kuvio.example", "snapshot": snap, "size": {"line": line, "headcount_min": 1}}]}))
        cli("company-snapshot", "--run", RUN1, str(p))

    def line(self):
        out = cli("review", "--run", RUN1, "--queue")
        return out["card_text"][[c["domain"] for c in out["cards"]].index("kuvio.example")].split("\n")[-1]


class TestProviderConflict(Base):
    def test_agreeing_exact_and_range_show_the_exact_figure(self):
        s = self.provider({"totalEmployees": "50-200", "totalEmployeesExact": 91})
        self.store(s, "data.about.totalEmployees: 50-200")          # whichever line is given, the code applies the rule
        self.assertIn("Size: 91 (provider data) ·", self.line())
        cs = desk.company_snapshot(desk.Ledger("lemlist"), "kuvio.example")["size"]
        self.assertEqual(cs["value"]["headcount_min"], 91)

    def test_conflicting_values_are_both_shown_flagged_without_headcount_min(self):
        s = self.provider({"totalEmployees": "50-200", "totalEmployeesExact": 400})
        self.store(s, "data.about.totalEmployeesExact: 400")
        self.assertIn("Size: 50-200 / 400 (provider data, conflicting) ·", self.line())
        cs = desk.company_snapshot(desk.Ledger("lemlist"), "kuvio.example")["size"]
        self.assertIsNone(cs["value"]["headcount_min"])
        self.assertTrue(cs["value"]["conflict"])

    def test_single_headcount_line_is_unchanged(self):
        s = self.provider({"employees": 73})
        self.store(s, "data.about.employees: 73")
        self.assertIn("Size: 73 (provider data) ·", self.line())


class TestCodeOnlyCleaning(unittest.TestCase):
    PAGE = "\n".join(["# Acme", "", "SYNTHETIC: Acme sells scheduling software to logistics teams.", "",
                      "[![Brand A](https://x.example/a.png)](https://a.example)", "",
                      "[![Brand B](https://x.example/b.png)](https://b.example)",
                      "[![Brand C](https://x.example/c.png)](https://c.example)",
                      "[![Brand D](https://x.example/d.png)](https://d.example)",
                      "[![Brand E](https://x.example/e.png)](https://e.example)", "",
                      "utm_source", "utm_campaign", "hs_context",
                      "SYNTHETIC: Trusted by 500 logistics companies worldwide.",
                      "[Read the docs](https://acme.example/docs)"])

    def test_logo_walls_and_hidden_fields_are_removed_by_code_on_company_pages(self):
        cleaned, counts = fetch.clean_page(self.PAGE, page="company_home")
        self.assertNotIn("Brand C", cleaned)
        self.assertNotIn("utm_source", cleaned)
        self.assertEqual((counts["logo_wall"], counts["hidden_field"]), (5, 3))
        self.assertIn("scheduling software", cleaned)
        self.assertIn("[Read the docs](https://acme.example/docs)", cleaned)   # a lone link is kept
        self.assertEqual(fetch.CLEAN_RULES_VERSION, "clean-v5")

    def test_job_pages_keep_their_header_links(self):
        cleaned, counts = fetch.clean_page(self.PAGE)   # job pages: no logo-wall rule (the ATS header link must survive)
        self.assertEqual(counts["logo_wall"], 0)
        self.assertIn("Brand C", cleaned)


if __name__ == "__main__":
    unittest.main()
