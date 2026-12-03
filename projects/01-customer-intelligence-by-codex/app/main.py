import json
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import store
from .models import Company, ImportBatch, RunRequest
from .evidence import import_items, counts
from .analysis import config, execute, PROMPT_VERSION
from .report import render_report

from .learning import DecisionInput

mutation_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    yield


app = FastAPI(title="Customer Intelligence & Positioning Engine", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def local_guard(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    if host not in ("127.0.0.1", "localhost", "testserver"):
        return JSONResponse({"detail": "Local access only"}, status_code=403)
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-origin writes blocked"}, status_code=403)
        if "application/json" not in request.headers.get("content-type", ""):
            return JSONResponse({"detail": "Send application/json"}, status_code=415)
        if len(await request.body()) > 1_000_000:
            return JSONResponse({"detail": "Request exceeds 1 MB"}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response


@app.exception_handler(KeyError)
async def missing(request, exc):
    return JSONResponse({"detail": "Study or analysis not found"}, status_code=404)


@app.get("/api/health")
def health():
    settings = config()
    return {"status": "ok", "provider_ready": bool(settings["key"]), "model": settings["model"], "limits": {"records": 30, "total_characters": 80000, "per_record": 16000}}


@app.get("/api/studies")
def studies():
    return store.list_studies()


@app.post("/api/studies")
def create(company: Company):
    if not company.name.strip():
        raise HTTPException(422, "Enter a company name")
    return {"id": store.create_study(company.model_dump())}


@app.get("/api/studies/{study_id}")
def study(study_id: str):
    data = store.get_study(study_id)
    data["counts"] = counts(data["sources"])
    # Large immutable snapshots are fetched only when a run is opened.
    data["runs"] = [{k: v for k, v in r.items() if k not in ("snapshot", "raw_output", "result", "draft_output", "draft_result")} for r in data["runs"]]
    return data


@app.post("/api/studies/{study_id}/sources")
def add(study_id: str, batch: ImportBatch):
    with mutation_lock:
        return import_items(study_id, batch.items)


@app.post("/api/studies/{study_id}/runs")
def analyze(study_id: str, request: RunRequest, tasks: BackgroundTasks):
    with mutation_lock:
        snapshot = store.get_study(study_id)
        if any(r["status"] == "running" for s in store.list_studies() for r in store.get_study(s["id"])["runs"]):
            raise HTTPException(409, "An analysis is already running. Wait for it to finish.")
        snapshot.pop("runs")
        if request.parent_run_id:
            parent = get_run(study_id, request.parent_run_id)
            if request.mode != "agent" or parent["status"] != "completed" or not any(f["id"] == request.finding_id for f in parent["result"]["findings"]):
                raise HTTPException(422, "Challenge requires a completed run and one of its supported findings")
        elif request.finding_id:
            raise HTTPException(422, "Choose the saved run containing this finding")
        run = {"id": store.uid("run"), "created_at": store.now(), "status": "running", "mode": request.mode,
               "stage": "Queued", "prompt_version": PROMPT_VERSION, "snapshot": snapshot, "error": None,
               "public_research": request.public_research if request.mode!="learning" else False, "parent_run_id": request.parent_run_id, "finding_id": request.finding_id}
        store.save_run(study_id, run)
        tasks.add_task(execute, study_id, run, snapshot)
        return {"id": run["id"], "status": "running"}


def get_run(study_id, run_id):
    run = next((r for r in store.get_study(study_id)["runs"] if r["id"] == run_id), None)
    if run is None:
        raise KeyError("Run not found")
    return run


@app.get("/api/studies/{study_id}/runs/{run_id}")
def run(study_id: str, run_id: str):
    return get_run(study_id, run_id)


@app.get("/api/studies/{study_id}/runs/{run_id}/report")
def report(study_id: str, run_id: str):
    r = get_run(study_id, run_id)
    if r["status"] != "completed":
        raise HTTPException(409, "Only completed analyses can be exported")
    return HTMLResponse(render_report(r), headers={"Content-Disposition": 'attachment; filename="customer-intelligence-report.html"'})


@app.get("/api/demo-inputs")
def demo_inputs():
    return json.loads((store.ROOT / "samples" / "n8n-public.json").read_text())


@app.post("/api/demo")
def demo():
    sample = demo_inputs()
    with mutation_lock:
        study_id = store.create_study(sample["company"])
        import_items(study_id, sample["items"])
    return {"id": study_id}


@app.post("/api/studies/{study_id}/decisions")
def decision(study_id: str, body: DecisionInput):
    from .learning import record_decision
    with mutation_lock:
        try:
            return record_decision(study_id, body)
        except ValueError as exc:
            raise HTTPException(422, str(exc))


@app.post("/api/learning-demo")
def learning_demo():
    sample=json.loads((store.ROOT/"samples/b2b-learning.json").read_text())
    with mutation_lock:
        sid=store.create_study(sample["company"])
        import_items(sid,sample["round_one"])
    return {"id":sid}


@app.post("/api/studies/{study_id}/demo-round-two")
def next_demo(study_id: str):
    if not store.get_study(study_id)["company"].get("name","").startswith("Fictional ·"):
        raise HTTPException(422,"Only the labelled fictional workspace accepts demo updates")
    sample=json.loads((store.ROOT/"samples/b2b-learning.json").read_text())
    with mutation_lock:
        return import_items(study_id,sample["round_two"])


@app.get("/")
def index():
    return FileResponse(store.ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=store.ROOT / "static"), name="static")
