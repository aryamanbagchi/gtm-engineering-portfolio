"""Golden outputs: lemlist results and the fixture desk, recorded BEFORE a code change and compared after it.

python3 tests/golden.py capture   -> writes tests/fixtures/golden/ (git-ignored: it holds real company data)
python3 tests/golden.py compute   -> prints a fresh digest (used by test_golden.py)

Works on a temporary COPY of workspace/lemlist (the real ledger is never opened), so it is read-only for real data.
Covers: evaluate() for every lemlist run under every rule version v1..vN; render_markdown() for every run from its stored
scores; replay flips v5->v6 and v1->vN on the latest run; and the fixture desk's DESK.md (fresh folder each time).
"""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
GOLDEN = HERE / "fixtures" / "golden"
SRC = PROJECT / "workspace" / "lemlist"
sys.path.insert(0, str(PROJECT / "tools"))
sys.path.insert(0, str(HERE))


def _plain(x):
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in sorted(x.items())}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, set):
        return sorted(_plain(v) for v in x)
    return x


def lemlist_outputs():
    """{name: text} for every lemlist output; computed on a temp copy."""
    import desk
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(SRC, Path(tmp) / "lemlist", ignore=shutil.ignore_patterns("backups"))
        old = os.environ.get("DESK_WORKSPACE")
        os.environ["DESK_WORKSPACE"] = tmp
        try:
            led = desk.Ledger("lemlist")
            top = led.active_version()
            runs = [r["run_id"] for r in led.ordered_runs() if not r["fixture"]]
            for run in runs:
                for v in range(1, top + 1):
                    res = desk.evaluate(led, run, led.rules(v))
                    out["evaluate/%s/v%d.json" % (run, v)] = json.dumps(_plain(res), indent=1, sort_keys=True)
                if led.one("SELECT 1 FROM scores WHERE run_id=?", (run,)):
                    out["render/%s/DESK.md" % run] = desk.render_markdown(led, run)
            last = desk.latest_scored_run(led)
            for a, b in ((5, top), (1, top)):
                flips, viol = desk.replay(led, last, led.rules(a), led.rules(b))
                out["replay/%s/v%d-v%d.json" % (last, a, b)] = json.dumps(_plain([flips, viol]), indent=1, sort_keys=True)
            led.db.close()
        finally:
            if old is None:
                os.environ.pop("DESK_WORKSPACE", None)
            else:
                os.environ["DESK_WORKSPACE"] = old
    return out


def fixture_output():
    import fixture_build
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "fresh"          # fixture_demo refuses an existing folder; always a fresh one
        old = os.environ.get("DESK_WORKSPACE")
        try:
            with redirect_stdout(io.StringIO()):
                fixture_build.build(fresh)
            text = (fresh / "lemlist" / "runs" / fixture_build.RUN1 / "DESK.md").read_text(encoding="utf-8")
        finally:
            if old is None:
                os.environ.pop("DESK_WORKSPACE", None)
            else:
                os.environ["DESK_WORKSPACE"] = old
    return {"fixture/DESK.md": text}


def compute(include_lemlist=True):
    out = fixture_output()
    if include_lemlist and SRC.is_dir():
        out.update(lemlist_outputs())
    return out


def capture():
    GOLDEN.mkdir(parents=True, exist_ok=True)
    if any(GOLDEN.iterdir()):
        sys.exit("%s is not empty; goldens are recorded once (nothing is deleted)." % GOLDEN)
    out = compute()
    manifest = {}
    for name, text in sorted(out.items()):
        p = GOLDEN / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        manifest[name] = hashlib.sha256(text.encode()).hexdigest()
    (GOLDEN / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    print("captured %d golden files" % len(manifest))


if __name__ == "__main__":
    if sys.argv[1:] == ["capture"]:
        capture()
    elif sys.argv[1:] == ["compute"]:
        print(json.dumps({k: hashlib.sha256(v.encode()).hexdigest() for k, v in compute().items()}, indent=1, sort_keys=True))
    else:
        sys.exit(__doc__)
