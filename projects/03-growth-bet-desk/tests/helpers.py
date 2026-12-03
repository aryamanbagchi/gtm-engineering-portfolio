"""Shared test helpers. Every workspace lives in a temp dir (BETDESK_WORKSPACE); nothing touches workspace/."""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import betdesk  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
SEEDS = ROOT / "seeds" / "lemlist"


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = betdesk.main(["--target", "acme"] + [str(x) for x in argv])
    return code, json.loads(buf.getvalue())


def bet_spec(**over):
    spec = {"bet_id": "t-bet-1", "hypothesis": "Predictable bill beats database size.", "evidence": ["bill-creep-drives-instantly-switch"],
            "belief_id": "B2-price-predictability",
            "variants": {"A": {"label": "control", "subject": "Find leads faster", "body": "Our database has the contacts you need.",
                               "claims_used": []},
                         "B": {"label": "challenger", "subject": "Know your bill", "body": "Plans with unlimited users.", "claims_used": ["C1"]}},
            "channel": "cold_email", "scope": {"segment": "b2b_saas_2_20_reps", "channel": "cold_email", "period": "2026-12..2027-01"},
            "unit": "contact", "primary_metric": "reply",
            "guardrails": [{"metric": "unsubscribe", "max_harm_abs": 0.005}],
            "baseline_rate": 0.03, "baseline_source": "assumed", "mde_relative": 1.0, "weekly_volume_per_arm": 1000, "max_weeks": 4,
            "checkpoints": [0.5, 1.0],
            "decision_rule": {"p_switch": 0.97, "p_stop": 0.03, "el_max_frac_of_baseline": 0.05, "guard_harm_p": 0.8,
                              "guard_pass_p": 0.2, "decidable_min": 0.6},
            "expected_outcome_lag_days": 7, "seed": 4207}
    spec.update(over)
    return spec


class DeskCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        os.environ["BETDESK_WORKSPACE"] = str(self.dir / "ws")
        os.environ["BETDESK_TODAY"] = "2026-12-31"
        code, out = run("init", "--p1-memory", FIX / "p1_memory.md", "--beliefs", SEEDS / "beliefs.json",
                        "--claims", SEEDS / "claims.json", "--banned", SEEDS / "banned.json")
        assert code == 0, out

    def tearDown(self):
        os.environ.pop("BETDESK_WORKSPACE", None)
        os.environ.pop("BETDESK_TODAY", None)
        self.tmp.cleanup()

    def write_json(self, name, obj):
        p = self.dir / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return p

    def write_csv(self, name, header, rows):
        p = self.dir / name
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return p

    def new_locked_bet(self, runs=200, override=None, **over):
        spec = bet_spec(**over)
        code, out = run("bet-new", self.write_json("bet-%s.json" % spec["bet_id"], spec))
        self.assertEqual(code, 0, out)
        code, rep = run("decidability", "--bet", spec["bet_id"], "--runs", runs)
        self.assertEqual(code, 0, rep)
        args = ["approve", "--bet", spec["bet_id"], "--hash", rep["spec_sha"]]
        if override:
            args += ["--override", override]
        code, out = run(*args)
        self.assertEqual(code, 0, out)
        return spec, rep

    def contacts(self, n, prefix="ct"):
        ids = ["%s_%06d" % (prefix, i) for i in range(n)]
        return ids, self.write_csv("contacts-%s-%d.csv" % (prefix, n), ["contact_id"], [[i] for i in ids])

    def results(self, name, rows):
        return self.write_csv(name, ["contact_id", "arm_sent", "sent_at", "reply", "unsubscribe"], rows)

    def assigned(self, bet_id):
        led = betdesk.Ledger("acme")
        return {r["contact_id"]: r["arm"] for r in led.q("SELECT * FROM assignments WHERE bet_id=?", (bet_id,))}
