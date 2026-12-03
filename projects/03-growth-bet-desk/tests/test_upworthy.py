"""Validation-harness tests on a tiny FIXTURE archive (invented rows in the archive's column layout, not real data)."""
import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401
import upworthy

ROOT = Path(__file__).resolve().parent.parent
COLS = ["", "created_at", "updated_at", "clickability_test_id", "excerpt", "headline", "lede", "slug", "eyecatcher_id",
        "impressions", "clicks", "significance", "first_place", "winner", "share_text", "square", "test_week"]


def row(test, date, headline, image, n, k, winner="False"):
    return {"": "0", "created_at": date + " 10:00:00.000", "updated_at": "", "clickability_test_id": test, "excerpt": "",
            "headline": headline, "lede": "", "slug": "", "eyecatcher_id": image, "impressions": str(n), "clicks": str(k),
            "significance": "", "first_place": "", "winner": winner, "share_text": "", "square": "", "test_week": ""}


def fixture_rows():
    rows = []
    for d, t in [("2013-06-23", "t_before"), ("2013-06-24", "t_buf_lo"), ("2013-06-25", "t_exact_lo"),
                 ("2014-01-10", "t_exact_hi"), ("2014-01-11", "t_buf_hi"), ("2014-01-12", "t_after")]:
        rows += [row(t, d, "Headline one " + t, "img1", 4000, 40), row(t, d, "Headline two " + t, "img1", 4000, 90, "True")]
    rows += [row("t_noimg", "2014-03-01", "Same image? no", "imgA", 4000, 40), row("t_noimg", "2014-03-01", "Different", "imgB", 4000, 50)]
    rows += [row("t_samehl", "2014-03-02", "Same headline", "img9", 4000, 40), row("t_samehl", "2014-03-02", " Same headline ", "img9", 4000, 50)]
    rows += [row("t_three", "2014-04-01", "H%d" % i, "img3", 2400, 30 + i) for i in range(3)]
    rows += [row("t_bad", "2014-05-01", "x", "img4", 0, 0)]
    return rows


class UpworthyCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.v, self.data = d / "validation", d / "data"
        self.v.mkdir()
        self.data.mkdir()
        for name in ("dev.csv", "final.csv"):
            with open(self.data / name, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=COLS)
                w.writeheader()
                w.writerows(fixture_rows())
        (self.v / "PROTOCOL.md").write_text("fixture protocol\n", encoding="utf-8")
        shutil.copy(ROOT / "validation" / "calibration.json", self.v / "calibration.json")
        sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
        lock = {"development": {"file": "dev.csv", "sha256": sha(self.data / "dev.csv")},
                "final_run": {"file": "final.csv", "sha256": sha(self.data / "final.csv")},
                "protocol": {"sha256": sha(self.v / "PROTOCOL.md")}, "protocol_amendments": [],
                "calibration": {"sha256": sha(self.v / "calibration.json")}, "confirmatory_access_log": []}
        (self.v / "SPLIT.lock").write_text(json.dumps(lock), encoding="utf-8")
        os.environ["UPWORTHY_VALIDATION_DIR"], os.environ["UPWORTHY_DATA_DIR"] = str(self.v), str(self.data)

    def tearDown(self):
        os.environ.pop("UPWORTHY_VALIDATION_DIR")
        os.environ.pop("UPWORTHY_DATA_DIR")
        self.tmp.cleanup()

    def call(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = upworthy.main(list(argv))
        return code, json.loads(buf.getvalue())


class TestUpworthy(UpworthyCase):
    def test_erratum_window_pins_dates(self):
        tests, hyg = upworthy.load(self.data / "dev.csv")
        kept, err = upworthy.apply_erratum(tests)
        for t in ("t_buf_lo", "t_exact_lo", "t_exact_hi", "t_buf_hi"):
            self.assertNotIn(t, kept)
        for t in ("t_before", "t_after"):
            self.assertIn(t, kept)
        self.assertEqual(err["dropped_exact_window"], 2)
        self.assertEqual(err["dropped_buffered_window"], 4)
        self.assertEqual(hyg["dropped_bad_packages"], 1)

    def test_pair_rule(self):
        tests, _ = upworthy.load(self.data / "dev.csv")
        kept, _ = upworthy.apply_erratum(tests)
        pairs = upworthy.choose_pairs(kept, 11)
        got = {p["test"] for p in pairs}
        self.assertNotIn("t_noimg", got)        # different images
        self.assertNotIn("t_samehl", got)       # same headline after strip
        self.assertIn("t_three", got)
        self.assertEqual(sum(1 for p in pairs if p["test"] == "t_three"), 1)   # one pair per test
        self.assertEqual(pairs, upworthy.choose_pairs(kept, 11))               # deterministic

    def test_fake_winner_metrics_shape_and_no_overlap(self):
        tests, _ = upworthy.load(self.data / "dev.csv")
        kept, _ = upworthy.apply_erratum(tests)
        r = upworthy.fake_winner(upworthy.choose_pairs(kept, 11), 1000, 0.99, 0.97, 11)
        for k in ("judge_decision_rate_all", "judge_wrong_when_speaks", "judge_correct_per_100_decisive", "naive_wrong_pick",
                  "naive_tie_rate", "false_winner_judge_no_clear", "remainder_clicks_decisive", "events_per_arm_median"):
            self.assertIn(k, r)
        self.assertEqual(r["eligible"], r["decisive"] + r["no_clear_truth"])
        # t_three arms have 2,400 impressions: 2400 - 1000 < 1500, so they are not eligible at n=1000
        self.assertEqual(r["eligible"], 2)

    def test_headline_denominators_match(self):
        """Amendment 2: Z and Y are both on decisive pairs; U on no-clear-truth pairs."""
        res = upworthy.run_study(self.data / "dev.csv", (11,), 0.97)
        p = res["fake_winner"]["primary"][0]
        for k in ("judge_speaks_decisive", "judge_wrong_when_speaks", "judge_declares_no_clear", "decisive", "no_clear_truth"):
            self.assertIn(k, p)
        self.assertNotIn("judge_speaks", p)
        self.assertIn("verdict", p["headline"])
        self.assertIn("across seeds", p["headline"])
        self.assertNotIn("never wrong", p["headline"])
        self.assertIn("per_100_decisive_tests", p)

    def test_zero_error_wording_and_plural(self):
        r = {"n": 100, "events_per_arm_median": 1,
             "naive_wrong_pick": {"rate": 0.2}, "judge_decision_rate_decisive": {"rate": 0.28},
             "judge_wrong_when_speaks": {"k": 0, "n": 81, "rate": 0.0, "ci95": [0.0, 0.0453]},
             "false_winner_judge_no_clear": {"rate": 0.1}}
        h = upworthy.headline(r, {})
        self.assertIn("about 1 click per arm", h)
        self.assertIn("wrong on 0 of 81 verdicts (95% CI up to 4.5%", h)
        r["events_per_arm_median"] = 10
        self.assertIn("about 10 clicks per arm", upworthy.headline(r, {}))

    def test_protocol_hash_mismatch_refused(self):
        (self.v / "PROTOCOL.md").write_text("edited protocol\n", encoding="utf-8")
        code, out = self.call("dev")
        self.assertEqual(code, 2)
        self.assertIn("does not match SPLIT.lock", out["refused"])

    def test_split_lock_refuses_resplit(self):
        code, out = self.call("split")
        self.assertEqual(code, 2)
        self.assertIn("split is locked", out["refused"])

    def test_confirmatory_runs_once(self):
        code, out = self.call("final")
        self.assertEqual(code, 0, out)
        code, out = self.call("final")
        self.assertEqual(code, 2)
        self.assertIn("runs once", out["refused"])
        lock = json.loads((self.v / "SPLIT.lock").read_text())
        self.assertIn("final_results", lock)

    def test_comparators_and_answer_parsing(self):
        self.assertEqual(upworthy.h_len("short", "a longer one"), "2")
        self.assertEqual(upworthy.h_emo("You won't believe this", "A plain report on budgets"), "1")
        self.assertEqual(upworthy.parse_answers("1: 2\n2. 1\nnoise\n3) 2"), {1: "2", 2: "1", 3: "2"})


if __name__ == "__main__":
    unittest.main()
