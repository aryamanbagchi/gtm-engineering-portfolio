"""Run one bounded workflow; export only public examples by default."""
import argparse
import json
import time
from app import store
from app.evidence import import_items
from app.agent import execute_agent, VERSION
from app.report import render_report


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--study")
    args.add_argument("--supplied-only", action="store_true")
    args.add_argument("--parent")
    args.add_argument("--finding")
    options = args.parse_args()
    store.initialize()
    sid = options.study
    if not sid:
        sample = json.loads((store.ROOT / "samples/n8n-public.json").read_text())
        sample["company"]["question"] = "Should n8n test clearer first-step messaging for beginners, or does the evidence point to another issue?"
        sid = store.create_study(sample["company"])
        import_items(sid, sample["items"])
    snapshot = store.get_study(sid)
    snapshot.pop("runs")
    run = dict(id=store.uid("run"), created_at=store.now(), status="running", mode="agent", stage="Queued",
               snapshot=snapshot, prompt_version=VERSION, public_research=not options.supplied_only,
               parent_run_id=options.parent, finding_id=options.finding, error=None)
    store.save_run(sid, run)
    started = time.monotonic()
    execute_agent(sid, run, snapshot)
    # stdout intentionally contains only status/usage; never configuration or source text.
    print(json.dumps({"study_id": sid, "run_id": run["id"], "status": run["status"], "error": run.get("error"),
        "elapsed_seconds": round(time.monotonic()-started, 1), "calls": run.get("calls", []),
        "findings": len(run.get("result", {}).get("findings", [])), "opportunities": len(run.get("result", {}).get("opportunities", [])),
        "source_attempts": [{"status": a["status"], "url": a["url"], "message": a["message"]} for a in run.get("research", {}).get("attempts", [])]}, indent=2))
    if run["status"] == "completed":
        folder = store.ROOT / "outputs"
        if any(s.get("visibility") == "internal" for s in run["snapshot"]["sources"]) or any(i["input"].get("visibility") == "internal" for i in run["snapshot"]["imports"]):
            folder = folder / "private"
        folder.mkdir(exist_ok=True)
        stem = "challenge" if options.parent else "agent"
        (folder / (stem + "-analysis.json")).write_text(json.dumps(run, indent=2, ensure_ascii=False))
        (folder / (stem + "-report.html")).write_text(render_report(run))


if __name__ == "__main__":
    main()
