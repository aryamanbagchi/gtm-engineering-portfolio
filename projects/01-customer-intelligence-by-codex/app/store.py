"""SQLite snapshots: sources are immutable; imports and analyses are append-only."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def now():
    return datetime.now(timezone.utc).isoformat()


def uid(prefix):
    return prefix + "_" + uuid.uuid4().hex[:16]


@contextmanager
def db():
    path = Path(os.getenv("CIE_DB", str(ROOT / "data" / "engine.sqlite3")))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def initialize():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY, study_id TEXT REFERENCES studies(id), created_at TEXT, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS studies(id TEXT PRIMARY KEY, created_at TEXT, company TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sources(id TEXT, study_id TEXT REFERENCES studies(id), body TEXT NOT NULL,
                                          PRIMARY KEY(study_id,id));
        CREATE TABLE IF NOT EXISTS imports(id TEXT PRIMARY KEY, study_id TEXT REFERENCES studies(id),
                                          created_at TEXT, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, study_id TEXT REFERENCES studies(id),
                                       created_at TEXT, status TEXT NOT NULL, body TEXT NOT NULL);
        """)
        for row in c.execute("SELECT id, body FROM runs WHERE status='running'").fetchall():
            body = json.loads(row["body"])
            body.update(status="failed", error="Application restarted before this run completed. Start a new run.", stage="Interrupted")
            c.execute("UPDATE runs SET status='failed',body=? WHERE id=?", (json.dumps(body), row["id"]))


def create_study(company):
    study_id = uid("study")
    with db() as c:
        c.execute("INSERT INTO studies VALUES(?,?,?)", (study_id, now(), json.dumps(company)))
    return study_id


def get_study(study_id):
    with db() as c:
        row = c.execute("SELECT * FROM studies WHERE id=?", (study_id,)).fetchone()
        if not row:
            raise KeyError("Study not found")
        result = dict(row)
        result["company"] = json.loads(result["company"])
        for table in ("sources", "imports", "runs", "decisions"):
            order = "rowid" if table == "sources" else "created_at"
            result[table] = [json.loads(r[0]) for r in c.execute("SELECT body FROM " + table + " WHERE study_id=? ORDER BY " + order, (study_id,))]
        return result


def list_studies():
    with db() as c:
        return [dict(id=r["id"], created_at=r["created_at"], company=json.loads(r["company"])) for r in c.execute("SELECT * FROM studies ORDER BY created_at DESC")]


def save_source(study_id, source):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO sources VALUES(?,?,?)", (source["id"], study_id, json.dumps(source)))


def save_import(study_id, record):
    record = dict(record, id=uid("import"), created_at=now())
    with db() as c:
        c.execute("INSERT INTO imports VALUES(?,?,?,?)", (record["id"], study_id, record["created_at"], json.dumps(record)))
    return record


def save_run(study_id, run):
    with db() as c:
        c.execute("INSERT INTO runs VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,body=excluded.body",
                  (run["id"], study_id, run["created_at"], run["status"], json.dumps(run)))



def save_decision(study_id, body):
    record = dict(body, id=uid("decision"), created_at=now())
    with db() as c:
        c.execute("INSERT INTO decisions VALUES(?,?,?,?)", (record["id"], study_id, record["created_at"], json.dumps(record)))
    return record
