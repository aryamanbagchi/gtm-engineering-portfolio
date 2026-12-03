#!/usr/bin/env python3
"""Cost-aware model routing check (CP4 review fix 8): does a cheaper extractor pass the quote gate with the same fields?

    python3 tools/compare_extraction.py --target lemlist --run <run> <extraction.json> [--label haiku]

Runs `desk.py evidence --dry-run` (gates every item, saves nothing) and compares, per account, the fit rules, class codes
(with size values), tool names and hook against the evidence already stored for the same accounts. Standard library only.
"""
import argparse
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk  # noqa: E402


def stored(led, domain):
    ev = led.q("SELECT kind, code, value FROM evidence WHERE domain=? AND superseded=0", (domain,))
    tools = set()
    for s in led.q("SELECT tools FROM signals WHERE domain=? AND quote IS NOT NULL", (domain,)):
        tools |= {t.lower() for t in json.loads(s["tools"] or "[]")}
    return {"fit": sorted({e["code"] for e in ev if e["kind"] == "fit"}),
            "classes": sorted({e["code"] + (":" + e["value"] if e["value"] else "") for e in ev if e["kind"] == "class"}),
            "tools": sorted(tools), "hook": any(e["kind"] == "hook" for e in ev)}


def candidate(ent):
    cls = set()
    for c in ent.get("classes", []):
        v = None
        if c.get("code") == "size_statement":
            v = json.dumps({"headcount_min": c.get("headcount_min"), "enterprise_customers": bool(c.get("enterprise_customers"))}, sort_keys=True)
        cls.add(c.get("code") + (":" + v if v else ""))
    tools = {t.lower() for s in ent.get("signals", []) for t in s.get("tools") or []}
    return {"fit": sorted({f.get("rule") for f in ent.get("fit", [])}), "classes": sorted(cls), "tools": sorted(tools),
            "hook": bool(ent.get("hook"))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True); ap.add_argument("--run", required=True); ap.add_argument("file")
    ap.add_argument("--label", default="candidate")
    a = ap.parse_args(argv)
    buf = io.StringIO()
    with redirect_stdout(buf):
        desk.main(["--target", a.target, "evidence", "--run", a.run, a.file, "--dry-run"])
    gate = json.loads(buf.getvalue())
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    led = desk.Ledger(a.target)
    items = gate.get("items", [])
    rows = []
    for ent in data["accounts"]:
        d = ent["domain"]
        probs = [p for p in gate.get("problems", []) if "(%s)" % d in p]
        got, ref = candidate(ent), stored(led, d)
        n = len(ent.get("fit", [])) + len(ent.get("classes", [])) + len(ent.get("signals", [])) + (1 if ent.get("hook") else 0)
        rows.append({"domain": d, "items": n, "gate_problems": len(probs), "problems": probs,
                     "fit_same": got["fit"] == ref["fit"], "fit_missing": sorted(set(ref["fit"]) - set(got["fit"])),
                     "fit_extra": sorted(set(got["fit"]) - set(ref["fit"])),
                     "classes_same": got["classes"] == ref["classes"], "classes_got": got["classes"], "classes_ref": ref["classes"],
                     "tools_same": got["tools"] == ref["tools"], "tools_got": got["tools"], "tools_ref": ref["tools"],
                     "hook": got["hook"]})
    out = {"label": a.label, "file": a.file, "gate_ok": not gate.get("problems"), "gate_problem_count": len(gate.get("problems", [])),
           "accounts": rows,
           "all_fields_same": all(r["fit_same"] and r["classes_same"] and r["tools_same"] for r in rows)}
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
