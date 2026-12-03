"""Tests for the CP6 review (after the first human review): skip notes kept and shown, note hints, keep-checked proposals,
human labels outrank synthetic ones, superseded proposals, keep-driven attention-line proposal. Anonymised fixtures (based on real rows); reviewer names
and notes here are test text."""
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
import fixture_build as fb  # noqa: E402
from fixture_build import RUN1, cli  # noqa: E402
import test_desk  # noqa: E402  (module import, so its test classes are not collected twice)

R = "Test Reviewer"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="human-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def second_run(self):
        # the 21-days-later run from test_desk: kuvio.example 48.3 (below the line), clearledger.example, acme-test.example
        return test_desk.TestMemoryAndLearning.second_run(self)

    def led(self):
        return desk.Ledger("lemlist")

    def scores(self, run):
        return {r["domain"]: dict(r) for r in self.led().q("SELECT * FROM scores WHERE run_id=?", (run,))}


class TestSkipNotes(Base):
    def test_not_sure_note_is_kept_and_shown_in_feedback_and_desk(self):
        fb.build(self.tmp)
        cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "not sure", "--note", "phone-first, not sequences",
            "--reviewer", R)
        led = self.led()
        self.assertEqual(led.one("SELECT note FROM review_skips")["note"], "phone-first, not sequences")
        self.assertIn('"note": "phone-first, not sequences"', led.one("SELECT detail FROM audit WHERE action='review-skip'")["detail"])
        self.assertIn("| kuvio.example | %s | %s | phone-first, not sequences | quick review |" % (RUN1, R),
                      (self.tmp / "lemlist" / "FEEDBACK.md").read_text())
        cli("review-answer", "--run", RUN1, "--domain", "clearledger.example", "--reply", "keep", "--reviewer", R)
        cli("render", "--run", RUN1)
        self.assertRegex((self.tmp / "lemlist" / "runs" / RUN1 / "DESK.md").read_text(),
                         r"- Human review: 1 label by Test Reviewer on \d{4}-\d{2}-\d{2}; 1 not sure, with notes\.")

    def test_repeated_note_themes_are_hints_never_proposals(self):
        fb.build(self.tmp)
        for d, n in (("kuvio.example", "Phone-first: cold calling is the main channel"), ("clearledger.example", "phone + social, no email sequences")):
            cli("review-answer", "--run", RUN1, "--domain", d, "--reply", "not sure", "--note", n, "--reviewer", R)
        out = cli("propose-rules")
        hints = {h["theme"]: h for h in out["hints_from_notes"]}
        self.assertEqual(hints["phone_first"]["domains"], ["clearledger.example", "kuvio.example"])
        self.assertNotIn("no_email_sequences", hints)          # only one note says it: not a repeated theme
        self.assertEqual(out["proposals"] + out["low_confidence"], [])
        self.assertFalse(list((self.tmp / "lemlist" / "proposals").glob("*.json")) if (self.tmp / "lemlist" / "proposals").exists() else [])


class TestProposer(Base):
    def test_threshold_that_would_drop_a_keep_is_never_proposed(self):
        run = self.second_run()
        cli("label", "kuvio.example", "keep", "--reason", "good_fit", "--reviewer", R)          # fit 26
        cli("label", "clearledger.example", "reject", "--reason", "weak_fit", "--reviewer", R)
        cli("label", "acme-test.example", "reject", "--reason", "weak_fit", "--reviewer", R)
        led = self.led()   # TEST: pretend a weak_fit reject had fit 30, so the naive threshold would be 31 (drops kuvio)
        led.db.execute("UPDATE scores SET fit='30' WHERE run_id=? AND domain='acme-test.example'", (run,))
        led.db.commit() if led.db.in_transaction else None
        out = cli("propose-rules")
        self.assertFalse([p for p in out["proposals"] + out["low_confidence"] if p["change"] == "set_threshold"])
        w = [x for x in out["withheld"] if x["change"] == "set_threshold"][0]
        self.assertIn("kuvio.example (human label)", w["would_drop_keeps"][0])

    def test_human_label_outranks_synthetic_and_basis_is_shown(self):
        run = self.second_run()
        cli("label", "clearledger.example", "keep", "--reason", "good_fit", "--synthetic")
        cli("label", "clearledger.example", "reject", "--reason", "weak_fit", "--reviewer", R)   # the human label wins for learning
        cli("label", "acme-test.example", "reject", "--reason", "weak_fit", "--reviewer", R)
        out = cli("propose-rules")
        th = [p for p in out["proposals"] if p["change"] == "set_threshold"][0]
        self.assertEqual((th["labels_basis"], th["low_confidence"]), ("based on 2 human / 0 synthetic labels", False))
        self.assertEqual(self.led().q("SELECT COUNT(*) n FROM labels WHERE domain='clearledger.example'")[0]["n"], 2)   # history kept

    def test_superseded_proposals_cannot_be_applied(self):
        run = self.second_run()
        cli("label", "clearledger.example", "reject", "--reason", "weak_fit", "--reviewer", R)
        cli("label", "acme-test.example", "reject", "--reason", "weak_fit", "--reviewer", R)
        pid = cli("propose-rules")["proposals"][0]["id"]
        cli("supersede", pid, "--reason", "test: stale")
        self.assertIn("superseded", cli("apply-rule", pid, expect=2)["problems"][0])
        self.assertEqual(json.loads((self.tmp / "lemlist" / "proposals" / (pid + ".json")).read_text())["status"], "superseded")


class TestKeepDrivenLine(Base):
    def keeps_below(self, run):
        led = self.led()   # TEST: three keeps below the 50 line in the latest run (kuvio 48.3 is real; two scores edited)
        led.db.execute("UPDATE scores SET total='46.4', status='ranked' WHERE run_id=? AND domain='clearledger.example'", (run,))
        led.db.execute("UPDATE scores SET total='45.9', status='ranked' WHERE run_id=? AND domain='acme-test.example'", (run,))
        led.db.commit() if led.db.in_transaction else None

    def test_three_human_keeps_below_the_line_propose_lowering_it(self):
        run = self.second_run()
        self.keeps_below(run)
        for d in ("kuvio.example", "clearledger.example", "acme-test.example"):
            cli("label", d, "keep", "--reason", "good_fit", "--reviewer", R)
        out = cli("propose-rules")
        line = [p for p in out["proposals"] if p["change"] == "set_attention"][0]
        self.assertEqual((line["from"], line["to"]), (50, 45))   # just below the lowest kept score, 45.9
        self.assertEqual(line["labels_basis"], "based on 3 human / 0 synthetic labels")
        crossed = {f["domain"] for f in line["preview"]["flips"] if f["flip"]}
        self.assertIn("kuvio.example", crossed)                        # 48.3 newly crosses the line
        self.assertNotIn("warnings", line)

    def test_reject_lifted_over_the_new_line_is_a_warning_and_apply_needs_override(self):
        run = self.second_run()
        self.keeps_below(run)
        for d in ("clearledger.example", "acme-test.example"):
            cli("label", d, "keep", "--reason", "good_fit", "--reviewer", R)
        led = self.led()   # TEST: a third keep below the line, and kuvio.example (48.3) is a human reject
        led.db.execute("INSERT INTO accounts VALUES('keep3.example','Keep3','board',NULL,?)", (run,))
        led.db.execute("INSERT INTO scores VALUES(?,?,?,?,?,?,?,?,?,?,?)", (run, "keep3.example", 1, "26", "20.5", "46.5", "ranked", None, 9,
                       None, json.dumps({"signals": [], "fit_items": [], "notes": []})))
        led.db.commit() if led.db.in_transaction else None
        cli("label", "keep3.example", "keep", "--reason", "good_fit", "--reviewer", R)
        cli("label", "kuvio.example", "reject", "--reason", "weak_fit", "--note", "test reject", "--reviewer", R)
        out = cli("propose-rules")
        line = [p for p in out["proposals"] if p["change"] == "set_attention"][0]
        self.assertIn("kuvio.example (human label): a reject would be lifted above the line", line["warnings"][0])
        self.assertIn("kuvio.example", cli("apply-rule", line["id"], expect=2)["problems"][0])
        self.assertEqual(self.led().active_version(), 1)


if __name__ == "__main__":
    unittest.main()
