"""Tests for the two-tier desk (worth attention >= 50, worth a look 45-50), proposed as a rule change (CP7 review).
Uses the anonymised fixtures (based on real rows); the 21-days-later run puts kuvio.example at 48.3, inside the look tier. Reviewer names/notes are test text."""
import hashlib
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
import test_desk  # noqa: E402  (module import, so its test classes are not collected twice)
from fixture_build import cli  # noqa: E402

R = "Test Reviewer"
TIERS = {"change": "set_tiers", "look_threshold": 45, "exclude_human_rejects": True, "show_not_sure_notes": True,
         "requested_by": "test", "why": "two tiers instead of moving the line"}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="tiers-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)
        self.run = test_desk.TestMemoryAndLearning.second_run(self)   # kuvio.example 48.3
        self.pid = cli("propose", "--file", self.jfile("t.json", TIERS))["proposal"]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def led(self):
        return desk.Ledger("lemlist")

    def scores(self, run):
        return {r["domain"]: dict(r) for r in self.led().q("SELECT * FROM scores WHERE run_id=?", (run,))}

    def preview(self):
        return Path(cli("render", "--run", self.run, "--preview-proposal", self.pid)["preview"]).read_text()


class TestTiers(Base):
    def test_preview_shows_look_tier_and_applies_nothing(self):
        live = self.tmp / "lemlist" / "runs" / self.run / "DESK.md"
        before = hashlib.sha256(live.read_bytes()).hexdigest()
        md = self.preview()
        self.assertIn("PREVIEW of proposal `%s` (not applied)" % self.pid, md)
        self.assertIn("## Worth a look (45 to 50)", md)
        self.assertIn("(+1 worth a look)", md)
        look = md.split("## Worth a look")[1].split("##")[0]
        self.assertIn("kuvio.example", look)
        self.assertEqual(hashlib.sha256(live.read_bytes()).hexdigest(), before)
        self.assertEqual(self.led().active_version(), 1)

    def test_human_reject_is_in_neither_tier_and_no_override_is_needed(self):
        cli("label", "kuvio.example", "reject", "--reason", "weak_fit", "--note", "test reject", "--reviewer", R)
        md = self.preview()
        self.assertNotIn("kuvio.example", md.split("## Worth a look")[1].split("Rejected by reviewer")[0])
        self.assertIn("Rejected by reviewer (not shown in either tier): Kuvio (kuvio.example, 48.3) Test Reviewer: weak_fit", md)
        out = cli("replay-proposal", self.pid)
        self.assertEqual(out["would_drop_or_lift"], [])     # the tiers rule excludes it: no warning, no override

    def test_synthetic_reject_entering_the_look_tier_is_a_warning(self):
        cli("label", "kuvio.example", "reject", "--reason", "weak_fit", "--synthetic")
        out = cli("replay-proposal", self.pid)
        self.assertIn("kuvio.example (synthetic label): a reject would be lifted into worth a look", out["would_drop_or_lift"][0])

    def test_not_sure_note_is_shown_inline(self):
        cli("review-answer", "--run", self.run, "--domain", "kuvio.example", "--reply", "not sure", "--note", "phone-first, not sequences",
            "--reviewer", R)
        self.assertIn("**not sure** (Test Reviewer): “phone-first, not sequences”", self.preview())

    def test_crm_gets_look_tier_accounts_only_after_a_human_keep(self):
        md = self.preview()
        self.assertIn("kuvio.example (worth a look, not yet kept by a person)", md)
        cli("label", "kuvio.example", "keep", "--reason", "good_fit", "--reviewer", R)
        md = self.preview()
        self.assertIn("would offer 2 record(s): acme-test.example, kuvio.example. Kept out: none.", md)   # acme is worth attention

    def test_not_sure_keeps_an_account_out_of_the_crm_until_resolved(self):
        cli("review-answer", "--run", self.run, "--domain", "acme-test.example", "--reply", "not sure", "--note", "size unknown",
            "--reviewer", R)
        md = self.preview()
        self.assertIn("acme-test.example (reviewer not sure (Test Reviewer): size unknown)", md)   # worth attention, but out of the CRM
        self.assertIn("Acme Outbound Test Co", md.split("## Worth a look")[0])                     # still shown in its tier
        cli("label", "acme-test.example", "keep", "--reason", "good_fit", "--reviewer", R)       # a later human label resolves it
        self.assertIn("would offer 1 record(s): acme-test.example", self.preview())

    def test_look_line_must_sit_below_the_attention_line(self):
        bad = dict(TIERS, look_threshold=50)
        self.assertIn("look_threshold", cli("propose", "--file", self.jfile("b.json", bad), expect=2)["problems"][0])


if __name__ == "__main__":
    unittest.main()
