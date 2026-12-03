"""Builds the labelled fixture run (anonymised fixtures based on real rows from the 16 Nov 2026 feasibility run) into a workspace root.

Used by test_desk.py and by fixture_demo.py. Every step goes through desk.main(), the same
CLI path a live run uses.
"""
import io
import json
import os
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures"
sys.path.insert(0, str(HERE.parent / "tools"))
import desk  # noqa: E402

RUN1 = "fixture-2026-11-16"


def cli(*args, expect=0):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = desk.main(["--target", "lemlist"] + list(args))
    out = json.loads(buf.getvalue())
    if expect is not None and code != expect:
        raise AssertionError("desk %s -> exit %s: %s" % (" ".join(args), code, json.dumps(out, indent=1)))
    return out


def build(root, upto="render"):
    """Steps: init, run-start, cost, ingest, prerank, evidence, score, skeptic, angles, render, crm-propose."""
    os.environ["DESK_WORKSPACE"] = str(root)
    ev_dir = Path(root) / "lemlist" / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    for f in sorted((FIX / "snapshots").glob("*.md")):
        shutil.copyfile(f, ev_dir / f.name)
    cli("init", "--rules", str(FIX / "rules_v1.json"))
    cli("run-start", "--run", RUN1, "--date", "2026-11-16", "--budget", "4", "--fixture")
    for c in json.loads((FIX / "run1_costs.json").read_text())["costs"]:
        cli("cost", "--run", RUN1, "--step", c["step"], "--credits", str(c["credits"]), "--calls", str(c["calls"]),
            "--model-calls", str(c["model_calls"]), "--note", c["note"])
    out = {"ingest": cli("ingest", "--run", RUN1, str(FIX / "run1_candidates.json"))}
    out["prerank"] = cli("prerank", "--run", RUN1)
    out["evidence"] = cli("evidence", "--run", RUN1, str(FIX / "run1_evidence.json"))
    out["score1"] = cli("score", "--run", RUN1)
    if upto == "score":
        return out
    cli("skeptic", "--run", RUN1, str(FIX / "run1_skeptic.json"))
    out["score2"] = cli("score", "--run", RUN1)
    cli("angles", "--run", RUN1, str(FIX / "run1_angles.json"))
    if upto == "angles":
        return out
    out["crm"] = cli("crm-propose", "--run", RUN1)
    out["render"] = cli("render", "--run", RUN1)
    return out
