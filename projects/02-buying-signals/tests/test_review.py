"""Tests for quick review (human labels at the end of a run). Standard library only. Uses the anonymised fixture run
(tests/fixtures/, saved 16 Nov 2026); reviewer names here are test names, not people."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))
import desk  # noqa: E402
import fixture_build as fb  # noqa: E402
from fixture_build import RUN1, cli  # noqa: E402

R = "Test Reviewer"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="review-test-"))
        os.environ["DESK_WORKSPACE"] = str(self.tmp)
        fb.build(self.tmp)   # kuvio.example ranked 62.2 (above the line), clearledger.example ranked 35.0 (far below)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jfile(self, name, obj):
        p = self.tmp / name
        p.write_text(json.dumps(obj, ensure_ascii=False))
        return str(p)

    def queue(self):
        return [c["domain"] for c in cli("review", "--run", RUN1, "--queue")["cards"]]

    def downgrade_clearledger(self):
        led = desk.Ledger("lemlist")
        ids = [r["id"] for r in led.q("SELECT id FROM signals WHERE domain='clearledger.example'")]
        cli("skeptic", "--run", RUN1, self.jfile("s.json", {"reviews": [
            {"domain": "clearledger.example", "verdict": "downgrade", "signal_ids": ids, "note": "test downgrade"}]}))
        cli("score", "--run", RUN1)


class TestQueue(Base):
    def test_selection_and_ordering(self):
        self.assertEqual(self.queue(), ["kuvio.example"])            # clearledger (35.0) is outside the 5-point band
        self.downgrade_clearledger()                                 # ... but a skeptic downgrade always queues it
        self.assertEqual(self.queue(), ["kuvio.example", "clearledger.example"])  # closest to the line first (12.2 vs 22.5 away)
        led = desk.Ledger("lemlist")                             # move clearledger into the band: now it is closest
        led.db.execute("UPDATE scores SET total='47.0' WHERE run_id=? AND domain='clearledger.example'", (RUN1,))
        led.db.commit() if led.db.in_transaction else None
        self.assertEqual(self.queue(), ["clearledger.example", "kuvio.example"])

    def test_above_the_line_accounts_are_never_cut_by_the_cap(self):
        led = desk.Ledger("lemlist")   # TEST: 12 fake band accounts closer to the line than kuvio (62.2)
        for i in range(12):
            d = "band%02d.example" % i
            led.db.execute("INSERT INTO accounts VALUES(?,?,?,?,?)", (d, d, "board", None, RUN1))
            led.db.execute("INSERT INTO scores VALUES(?,?,?,?,?,?,?,?,?,?,?)", (RUN1, d, 1, "26", "20.0", "4%d.5" % (5 + i % 5),
                           "ranked", None, 10 + i, None, json.dumps({"signals": [], "fit_items": [], "notes": []})))
        led.db.commit() if led.db.in_transaction else None
        q = cli("review", "--run", RUN1, "--queue")
        self.assertEqual(len(q["cards"]), 12)
        self.assertIn("kuvio.example", [c["domain"] for c in q["cards"]])
        self.assertEqual(q["cards"][-1]["domain"], "kuvio.example")   # still ordered by distance from the line
        self.assertEqual(len(q["not_shown"]), 1)

    def test_card_is_compact_and_complete(self):
        out = cli("review", "--run", RUN1, "--queue")
        text, card = out["card_text"][0].split("\n"), out["cards"][0]
        self.assertLessEqual(len(text), 6)
        self.assertTrue(text[0].startswith("**Kuvio** (kuvio.example) · 62.2 · #1"))
        self.assertTrue(text[1].startswith("Why: “"))
        self.assertIn("Apollo (SMB)", text[2])                        # CP11: Size merged into the company line
        self.assertTrue(text[3].startswith("Signal: hiring_outbound, 2 d old · https://"))
        self.assertIn("· Size: unknown ·", text[4])
        self.assertTrue(card["page_sha256"])

    def test_later_writes_review_queue(self):
        out = cli("review", "--run", RUN1, "--write")
        md = Path(out["file"]).read_text()
        self.assertEqual(Path(out["file"]).name, "REVIEW-QUEUE.md")
        self.assertIn("## 1. Kuvio", md)
        self.assertIn("review --run %s" % RUN1, md)

    def test_render_never_waits_for_review(self):
        cli("render", "--run", RUN1)  # no review has happened: render still works
        md = (self.tmp / "lemlist" / "runs" / RUN1 / "DESK.md").read_text()
        self.assertIn("- No human review yet.", md)
        self.assertFalse((self.tmp / "lemlist" / "runs" / RUN1 / "REVIEW-QUEUE.md").exists())
        cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "keep", "--reviewer", R)
        cli("render", "--run", RUN1)
        md = (self.tmp / "lemlist" / "runs" / RUN1 / "DESK.md").read_text()
        self.assertRegex(md, r"- Human review: 1 label by Test Reviewer on \d{4}-\d{2}-\d{2}\.")


class TestAnswers(Base):
    def test_not_sure_creates_no_label_and_needs_a_note(self):
        self.assertIn("needs a one-line note", cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "not sure",
                                                   "--reviewer", R, expect=2)["problems"][0])
        out = cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "not sure", "--note", "can't tell the team size",
                  "--reviewer", R)
        self.assertEqual(out["label"], None)
        led = desk.Ledger("lemlist")
        self.assertEqual(led.q("SELECT COUNT(*) n FROM labels")[0]["n"], 0)
        self.assertEqual(led.q("SELECT COUNT(*) n FROM review_skips")[0]["n"], 1)
        self.assertEqual(self.queue(), ["kuvio.example"])   # a skip is not a label: still in the queue
        self.assertIn("needs a one-line note", cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "reject other",
                                                   "--reviewer", R, expect=2)["problems"][0])

    def test_label_carries_reviewer_posting_and_page_hash(self):
        card = cli("review", "--run", RUN1, "--queue")["cards"][0]
        cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "reject weak_fit", "--reviewer", R)
        row = desk.Ledger("lemlist").one("SELECT * FROM labels")
        self.assertEqual((row["synthetic"], row["reviewer"], row["source_url"], row["page_sha256"], row["run_id"]),
                         (0, R, card["source_url"], card["page_sha256"], RUN1))
        self.assertEqual(self.queue(), [])            # same posting, same page: not asked again
        led = desk.Ledger("lemlist")                   # the page changes: asked again
        snap = led.one("SELECT snapshot FROM signals WHERE source_url=?", (card["source_url"],))["snapshot"]
        p = self.tmp / "lemlist" / snap
        p.write_text(p.read_text() + "\nTEST: page changed.\n")
        self.assertEqual(self.queue(), ["kuvio.example"])

    def test_reviewer_is_a_name_only_and_required_for_human_labels(self):
        self.assertIn("--reviewer", cli("label", "kuvio.example", "keep", "--reason", "good_fit", expect=2)["problems"][0])
        bad = cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "keep", "--reviewer", "me@example.com", expect=2)
        self.assertIn("short name only", bad["problems"][0])

    def test_human_label_overrides_synthetic_for_learning_and_history_stays(self):
        cli("label", "kuvio.example", "reject", "--reason", "weak_fit", "--synthetic")
        cli("review-answer", "--run", RUN1, "--domain", "kuvio.example", "--reply", "keep", "--reviewer", R)
        cli("label", "kuvio.example", "reject", "--reason", "too_large", "--synthetic")   # a later synthetic label does not win
        led = desk.Ledger("lemlist")
        lab = desk.latest_labels(led)["kuvio.example"]
        self.assertEqual((lab["label"], lab["synthetic"], lab["reviewer"]), ("keep", 0, R))
        self.assertEqual(led.q("SELECT COUNT(*) n FROM labels WHERE domain='kuvio.example'")[0]["n"], 3)
        fbk = (self.tmp / "lemlist" / "FEEDBACK.md").read_text()
        self.assertIn("yes (role-played)", fbk)
        self.assertIn("| kuvio.example | keep | good_fit | no | Test Reviewer |", fbk)


class TestSession(Base):
    def run_interactive(self, typed):
        out, err = io.StringIO(), io.StringIO()
        old = sys.stdin
        sys.stdin = io.StringIO(typed)
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = desk.main(["--target", "lemlist", "review", "--run", RUN1])
        finally:
            sys.stdin = old
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_interactive_session_asks_name_once_then_summary_and_proposals_applied_nothing(self):
        self.downgrade_clearledger()
        code, res, err = self.run_interactive("%s\nkeep\nnot sure\nunclear page\n" % R)
        self.assertEqual(code, 0)
        self.assertEqual(err.count("Reviewer name"), 1)
        self.assertEqual(res["summary"], ["Kept: 1", "Rejected: 0", "Skipped (not sure): 1"])
        self.assertEqual(res["answered"], 2)
        self.assertEqual(desk.Ledger("lemlist").active_version(), 1)   # proposals are shown, never applied

    def test_stop_ends_the_session_and_keeps_answers(self):
        self.downgrade_clearledger()
        code, res, err = self.run_interactive("%s\nreject too_large\nstop\n" % R)
        self.assertEqual(res["summary"][1], "Rejected: 1 (too_large 1)")
        self.assertEqual(desk.Ledger("lemlist").one("SELECT reason_code FROM labels")["reason_code"], "too_large")
        self.assertEqual(res["proposals"], [])   # one label is below propose-rules' minimum of 2
        self.assertIn("nothing applied", res["note"])

    def test_session_shows_proposals_with_their_replay(self):
        self.downgrade_clearledger()
        code, res, err = self.run_interactive("%s\nreject weak_fit\nreject weak_fit\n" % R)
        th = [p for p in res["proposals"] if p["change"] == "set_threshold"][0]
        self.assertTrue(th["flips"])                                     # the replay is shown with the proposal
        self.assertTrue(th["apply_with"].startswith("apply-rule"))
        self.assertEqual(desk.Ledger("lemlist").active_version(), 1)


if __name__ == "__main__":
    unittest.main()
