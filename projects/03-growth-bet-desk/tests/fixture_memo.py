#!/usr/bin/env python3
"""Builds a FIXTURE memo end to end in a temp workspace (SIMULATED outcomes, truth: no difference) and copies it to
review/02-fixture-MEMO.md so the reviewer can see the rendered layout. Not the CP4 demo.

    python3 tests/fixture_memo.py
"""
import csv
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import FIX, SEEDS, ROOT, bet_spec, run  # noqa: E402
import simulate  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp())
    os.environ["BETDESK_WORKSPACE"] = str(tmp / "ws")
    os.environ["BETDESK_TODAY"] = "2026-12-28"
    run("init", "--p1-memory", FIX / "p1_memory.md", "--beliefs", SEEDS / "beliefs.json", "--claims", SEEDS / "claims.json",
        "--banned", SEEDS / "banned.json")
    spec = bet_spec(bet_id="fixture-bet", mde_relative=1.0, weekly_volume_per_arm=600, max_weeks=2, seed=11)
    (tmp / "bet.json").write_text(__import__("json").dumps(spec))
    run("bet-new", tmp / "bet.json")
    _, rep = run("decidability", "--bet", "fixture-bet", "--runs", 300)
    run("approve", "--bet", "fixture-bet", "--hash", rep["spec_sha"], *([] if rep["decidable"] else ["--override", "fixture"]))
    ids = simulate.make_contacts(1400, 5)
    with open(tmp / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["contact_id", "stamp"]); [w.writerow([i, simulate.STAMP]) for i in ids]
    _, out = run("assign", "--bet", "fixture-bet", "--contacts", tmp / "contacts.csv")
    import betdesk
    led = betdesk.Ledger("acme")
    asg = {r["contact_id"]: r["arm"] for r in led.q("SELECT * FROM assignments WHERE bet_id='fixture-bet'")}
    truth = {"A": dict(simulate.B2B_DEFAULTS), "B": dict(simulate.B2B_DEFAULTS)}
    sizes = rep["checkpoint_sizes_per_arm"]
    order = sorted(asg)
    for wk, (lo, hi), day in ((1, (0, len(order) // 2), "2026-12-07"), (2, (len(order) // 2, len(order)), "2026-12-14")):
        rows = simulate.make_outcomes(asg, truth, wk, day, 99, contacts=order[lo:hi])
        p = tmp / ("w%d.csv" % wk)
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        run("import", "--bet", "fixture-bet", p)
        while True:
            _, v = run("judge", "--bet", "fixture-bet")
            if "verdict" not in v or v.get("verdict") is None or v.get("final") or v.get("verdict") in ("SWITCH", "STOP_B"):
                break
    _, m = run("memo", "--date", "2026-12-28")
    shutil.copy(m["memo"], ROOT / "review" / "02-fixture-MEMO.md")
    shutil.copy(Path(m["memo"]).parent / "facts.json", ROOT / "review" / "02-fixture-facts.json")
    print(m, sizes)


if __name__ == "__main__":
    main()
