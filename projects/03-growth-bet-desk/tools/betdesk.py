#!/usr/bin/env python3
"""Growth Bet Desk: the gate. Standard-library Python 3.10+.

Every state change goes through this CLI and is recorded in workspace/<slug>/ledger.sqlite3.
Run `python3 tools/betdesk.py --target lemlist <command> -h` for each command. Commands:

  init --p1-memory <MEMORY.md> --beliefs <seed.json> [--claims <claims.json>] [--banned <banned.json>]
  bet-new <bet.json>                  validate + banned-language + claims check, store as draft
  decidability --bet <id>             seeded simulation of the locked rule; refuses approval below 0.6
  approve --bet <id> --hash <h> [--override "<reason>"]
  assign --bet <id> --contacts <csv>  deterministic hash split, balance + SRM
  import --bet <id> <csv> [--mapping generic] [--aggregate]
  status --bet <id>                   counts only (no rates, no leader) between checkpoints
  judge --bet <id>                    verdict at the next reached checkpoint (or "interim, no verdict")
  belief-propose --from-verdict <bet> ; belief-apply <proposal.json> --approve <h> ; beliefs-replay ; beliefs
  reject --bet <id> --reason <code> [--note] ; propose-rules ; apply-rule <proposal.json> --approve <h>
  memo --date <YYYY-MM-DD> [--prose <prose.json>]
  cost --step <s> --model <m> --tokens <t> [--overhead-tokens <o>]
"""
import argparse
import csv
import hashlib
import html
import json
import math
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import simulate  # noqa: E402
import stats  # noqa: E402

STAMP = simulate.STAMP
METRICS = ("reply", "positive_reply", "click", "open", "meeting", "unsubscribe", "negative_reply", "spam_complaint")
PRIMARY_METRICS = ("reply", "positive_reply", "click", "open", "meeting")
REJECT_CODES = ("unsupported_claim", "off_brand", "wrong_segment", "too_timid", "duplicate", "other")
REJECT_REPEAT = 2           # a reason seen this many times becomes a *proposed* rule
STATUSES = ("hypothesis", "supported", "contradicted", "unresolved")
VERDICT_TO_STATUS = {"SWITCH": "supported", "STOP_B": "contradicted", "NO_RELIABLE_DIFFERENCE": "unresolved"}
INTEGRITY = {"srm_p": 0.001, "contamination_max": 0.05, "duplicate_max": 0.01}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
BET_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,63}$")


# ------------------------------------------------------------------ helpers
# The next five helpers follow projects/02-buying-signals/tools/desk.py (itself from P1 ci.py): now/digest/write/dump/connect.
class Invalid(ValueError):
    def __init__(self, problems):
        self.problems = problems if isinstance(problems, list) else [problems]
        super().__init__("; ".join(self.problems))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today():
    """UTC calendar date; BETDESK_TODAY (YYYY-MM-DD) pins it for the scripted demo and tests."""
    t = os.environ.get("BETDESK_TODAY")
    return date.fromisoformat(t) if t else datetime.now(timezone.utc).date()


def canon(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canon(value).encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def connect(path):
    """TRUNCATE journaling never deletes files, so the ledger works on synced/mounted folders (P2 pattern)."""
    db = sqlite3.connect(str(path), isolation_level=None)
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("PRAGMA journal_mode=TRUNCATE")
    db.row_factory = sqlite3.Row
    return db


SCHEMA = """
CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS bets(bet_id TEXT PRIMARY KEY, spec_sha TEXT, status TEXT, created_at TEXT, simulated INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS decidability(bet_id TEXT, spec_sha TEXT, report_sha TEXT, decidable INTEGER, p_answer REAL, created_at TEXT,
  PRIMARY KEY(bet_id, spec_sha));
CREATE TABLE IF NOT EXISTS locks(bet_id TEXT PRIMARY KEY, spec_sha TEXT, report_sha TEXT, override TEXT, locked_at TEXT);
CREATE TABLE IF NOT EXISTS assignments(bet_id TEXT, contact_id TEXT, arm TEXT, PRIMARY KEY(bet_id, contact_id));
CREATE TABLE IF NOT EXISTS imports(import_id TEXT PRIMARY KEY, bet_id TEXT, file_sha TEXT, mapping TEXT, aggregate INTEGER,
  rows INTEGER, simulated INTEGER, imported_at TEXT);
CREATE TABLE IF NOT EXISTS sends(bet_id TEXT, import_id TEXT, seq INTEGER, contact_id TEXT, arm_sent TEXT, sent_at TEXT, events TEXT,
  PRIMARY KEY(import_id, seq));
CREATE TABLE IF NOT EXISTS aggregates(bet_id TEXT, import_id TEXT, arm TEXT, sent INTEGER, events TEXT, sent_at TEXT);
CREATE TABLE IF NOT EXISTS verdicts(bet_id TEXT, checkpoint INTEGER, verdict TEXT, detail TEXT, sha TEXT, judged_at TEXT,
  PRIMARY KEY(bet_id, checkpoint));
CREATE TABLE IF NOT EXISTS belief_versions(version INTEGER PRIMARY KEY, sha256 TEXT, applied_at TEXT, reason TEXT, proposal_sha TEXT);
CREATE TABLE IF NOT EXISTS belief_proposals(sha TEXT PRIMARY KEY, bet_id TEXT, body TEXT, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS rule_versions(version INTEGER PRIMARY KEY, sha256 TEXT, applied_at TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS rule_proposals(sha TEXT PRIMARY KEY, body TEXT, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS rejections(id INTEGER PRIMARY KEY AUTOINCREMENT, bet_id TEXT, reason TEXT, note TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS costs(id INTEGER PRIMARY KEY AUTOINCREMENT, step TEXT, model TEXT, tokens INTEGER, overhead_tokens INTEGER,
  api_equiv_usd REAL, at TEXT);
CREATE TABLE IF NOT EXISTS memos(memo_date TEXT PRIMARY KEY, facts_sha TEXT, memo_sha TEXT, findings TEXT, beliefs_version INTEGER,
  created_at TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, action TEXT, detail TEXT);
"""


def workspace_root():
    return Path(os.environ.get("BETDESK_WORKSPACE", PROJECT / "workspace"))


class Ledger:
    def __init__(self, target, create=False):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", target or ""):
            raise Invalid("Target slug must be lowercase letters, digits and hyphens.")
        self.target = target
        self.dir = workspace_root() / target
        if not create and not (self.dir / "ledger.sqlite3").exists():
            raise Invalid("No workspace for %s yet: run init first." % target)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = connect(self.dir / "ledger.sqlite3")
        self.db.executescript(SCHEMA)
        mcols = {r[1] for r in self.db.execute("PRAGMA table_info(memos)")}
        for col in ("verdict_rowid", "decid_rowid"):   # CP4b: "since last memo" by ledger order, not wall-clock seconds
            if col not in mcols:
                self.db.execute("ALTER TABLE memos ADD COLUMN %s INTEGER" % col)

    def q(self, sql, args=()):
        return self.db.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()

    def audit(self, action, detail):
        self.db.execute("INSERT INTO audit(ts, action, detail) VALUES(?,?,?)", (now(), action, canon(detail)))

    def bulk(self):
        """One transaction for bulk inserts (autocommit per row is slow on mounted folders); rolls back on error."""
        led = self

        class _T:
            def __enter__(self):
                led.db.execute("BEGIN")

            def __exit__(self, et, ev, tb):
                led.db.execute("ROLLBACK" if et else "COMMIT")
        return _T()

    def cfg(self, key, default=None):
        r = self.one("SELECT value FROM config WHERE key=?", (key,))
        return json.loads(r["value"]) if r else default

    def set_cfg(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO config VALUES(?,?)", (key, canon(value)))


# ------------------------------------------------------------------ personal data refusal (CP1 review change 4)
PII_HEADERS = {"email", "e_mail", "first_name", "last_name", "full_name", "name", "phone", "mobile", "linkedin",
               "linkedin_url", "profile_url", "address", "firstname", "lastname", "fullname"}
PII_TOKENS = {"email", "phone", "mobile", "linkedin"}     # never benign inside a header, e.g. work_email
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"^\+?[\d\s().-]{9,}$")


def norm_header(h):
    return re.sub(r"[\s\-]+", "_", h.strip().lower())


def pii_problems(headers, rows, max_rows=None):
    probs = []
    for h in headers:
        n = norm_header(h)
        toks = set(n.split("_"))
        if n in PII_HEADERS or toks & PII_TOKENS:
            probs.append("column '%s' looks like personal data; contacts must be opaque IDs only" % h)
    for i, r in enumerate(rows):
        if max_rows and i >= max_rows:
            break
        for h, v in r.items():
            v = (v or "").strip()
            if not v:
                continue
            if EMAIL_RE.search(v) or "linkedin.com/in/" in v.lower() or \
                    (PHONE_RE.match(v) and sum(ch.isdigit() for ch in v) >= 9):
                probs.append("row %d column '%s' holds a value that looks like an email, phone or profile URL" % (i + 2, h))
                break
        if len(probs) > 10:
            break
    return probs


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        rows = list(rd)
        return rd.fieldnames or [], rows


# ------------------------------------------------------------------ P1 findings (read-only)
def p1_findings(path):
    """Finding IDs from P1's MEMORY.md lines like '- **finding-id** (kind) — ... · review: narrow'."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- \*\*([a-z0-9-]+)\*\* \(([a-z_]+)\)(.*)$", line.strip())
        if m:
            review = re.search(r"review:\s*([a-z_]+)", m.group(3))
            out[m.group(1)] = {"kind": m.group(2), "line": line.strip(), "review": review.group(1) if review else None}
    return out


def active_findings(led):
    f = p1_findings(led.cfg("p1_memory"))
    return {k: v for k, v in f.items() if v.get("review") != "drop"}


# ------------------------------------------------------------------ rules (banned language, taste), append-only
def rules_current(led):
    row = led.one("SELECT MAX(version) v FROM rule_versions")
    if not row or row["v"] is None:
        raise Invalid("No rules yet: run init.")
    v = row["v"]
    path = led.dir / "rules" / ("v%d.json" % v)
    text = path.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode()).hexdigest() != led.one("SELECT sha256 FROM rule_versions WHERE version=?", (v,))["sha256"]:
        raise Invalid("rules/v%d.json does not match the recorded hash; rule files are append-only." % v)
    r = json.loads(text)
    r["_version"] = v
    return r


def write_rules(led, rules, reason):
    v = (led.one("SELECT MAX(version) v FROM rule_versions")["v"] or 0) + 1
    rules = {k: val for k, val in rules.items() if not k.startswith("_")}
    rules["version"] = v
    text = dump(rules)
    path = led.dir / "rules" / ("v%d.json" % v)
    if path.exists():
        raise Invalid("%s already exists; rule files are append-only." % path.name)
    write(path, text)
    led.db.execute("INSERT INTO rule_versions VALUES(?,?,?,?)", (v, hashlib.sha256(text.encode()).hexdigest(), now(), reason))
    log = led.dir / "rules" / "CHANGELOG.md"
    old = log.read_text(encoding="utf-8") if log.exists() else "# Rule versions (append-only)\n"
    write(log, old + "\n## v%d\n\n%s\n" % (v, reason))
    return v


def banned_hits(text, rules):
    t = " ".join(text.lower().split())
    return [b for b in rules.get("banned", []) if b.lower() in t]


# ------------------------------------------------------------------ beliefs, append-only
def beliefs_current(led, version=None):
    row = led.one("SELECT MAX(version) v FROM belief_versions")
    if not row or row["v"] is None:
        raise Invalid("No beliefs yet: run init.")
    v = version or row["v"]
    path = led.dir / "beliefs" / ("v%d.json" % v)
    text = path.read_text(encoding="utf-8")
    rec = led.one("SELECT sha256 FROM belief_versions WHERE version=?", (v,))
    if not rec or hashlib.sha256(text.encode()).hexdigest() != rec["sha256"]:
        raise Invalid("beliefs/v%d.json does not match the recorded hash; belief files are append-only." % v)
    d = json.loads(text)
    d["_version"] = v
    return d


def write_beliefs(led, beliefs, reason, proposal_sha=None):
    v = (led.one("SELECT MAX(version) v FROM belief_versions")["v"] or 0) + 1
    body = {"version": v, "beliefs": beliefs["beliefs"]}
    text = dump(body)
    path = led.dir / "beliefs" / ("v%d.json" % v)
    if path.exists():
        raise Invalid("%s already exists; belief files are append-only." % path.name)
    write(path, text)
    led.db.execute("INSERT INTO belief_versions VALUES(?,?,?,?,?)",
                   (v, hashlib.sha256(text.encode()).hexdigest(), now(), reason, proposal_sha))
    log = led.dir / "beliefs" / "CHANGELOG.md"
    old = log.read_text(encoding="utf-8") if log.exists() else "# Belief versions (append-only)\n"
    write(log, old + "\n## v%d (%s)\n\n%s\n" % (v, today().isoformat(), reason))
    return v


def validate_belief(b, findings):
    p = []
    for k in ("id", "statement", "scope", "status", "qualitative_evidence", "experimental_evidence", "history"):
        if k not in b:
            p.append("belief missing '%s'" % k)
    if p:
        return p
    if b["status"] not in STATUSES:
        p.append("belief %s: status must be one of %s" % (b["id"], ", ".join(STATUSES)))
    for f in b["qualitative_evidence"]:
        if f not in findings:
            p.append("belief %s cites unknown P1 finding '%s'" % (b["id"], f))
    for k in ("segment", "channel", "period"):
        if k not in b["scope"]:
            p.append("belief %s: scope needs %s" % (b["id"], k))
    return p


# ------------------------------------------------------------------ init
def cmd_init(a):
    led = Ledger(a.target, create=True)
    if led.one("SELECT 1 FROM belief_versions"):
        raise Invalid("Workspace %s already initialised." % a.target)
    mem = Path(a.p1_memory).resolve()
    findings = p1_findings(mem)
    if not findings:
        raise Invalid("No finding IDs found in %s" % mem)
    led.set_cfg("p1_memory", str(mem))
    seed = json.loads(Path(a.beliefs).read_text(encoding="utf-8"))
    probs = []
    for b in seed["beliefs"]:
        probs += validate_belief(b, findings)
        if b.get("status") != "hypothesis" or b.get("experimental_evidence"):
            probs.append("seed belief %s must start as a hypothesis with no experimental evidence" % b.get("id"))
    if probs:
        raise Invalid(probs)
    claims = json.loads(Path(a.claims).read_text(encoding="utf-8")) if a.claims else {"claims": []}
    write(led.dir / "claims.json", dump(claims))
    led.set_cfg("claims_sha", sha_file(led.dir / "claims.json"))
    banned = json.loads(Path(a.banned).read_text(encoding="utf-8")) if a.banned else {"banned": [], "taste": []}
    write_rules(led, {"banned": banned.get("banned", []), "taste": banned.get("taste", [])}, "initial banned-language list")
    v = write_beliefs(led, seed, "seed beliefs from P1 findings (all hypotheses)")
    led.audit("init", {"p1_memory": str(mem), "findings": sorted(findings), "beliefs_version": v})
    return {"ok": True, "workspace": str(led.dir), "findings": len(findings), "beliefs_version": v}


# ------------------------------------------------------------------ bets
def bet_dir(led, bet_id):
    return led.dir / "bets" / bet_id


def load_bet(led, bet_id, need_lock=False):
    if not BET_ID_RE.match(bet_id or ""):
        raise Invalid("bad bet id")
    path = bet_dir(led, bet_id) / "bet.json"
    if not path.exists():
        raise Invalid("No bet %s." % bet_id)
    spec = json.loads(path.read_text(encoding="utf-8"))
    sha = digest(spec)
    lock = led.one("SELECT * FROM locks WHERE bet_id=?", (bet_id,))
    if lock and lock["spec_sha"] != sha:
        raise Invalid("bet %s: spec changed after lock (locked %s, now %s). Make a new bet instead." % (bet_id, lock["spec_sha"][:12], sha[:12]))
    if need_lock and not lock:
        raise Invalid("bet %s is not approved/locked yet; nothing can be assigned or imported before the lock." % bet_id)
    return spec, sha, lock


def validate_bet(spec, findings, claims, rules, beliefs):
    p = []
    req = {"bet_id": str, "hypothesis": str, "evidence": list, "belief_id": str, "variants": dict, "channel": str,
           "scope": dict, "unit": str, "primary_metric": str, "guardrails": list, "baseline_rate": (int, float),
           "baseline_source": str, "mde_relative": (int, float), "weekly_volume_per_arm": int, "max_weeks": int,
           "checkpoints": list, "decision_rule": dict, "expected_outcome_lag_days": int, "seed": int}
    for k, t in req.items():
        if k not in spec:
            p.append("missing field '%s'" % k)
        elif not isinstance(spec[k], t) or isinstance(spec[k], bool):
            p.append("field '%s' has the wrong type" % k)
    if p:
        return p
    if not BET_ID_RE.match(spec["bet_id"]):
        p.append("bet_id must be letters, digits, '-' or '_'")
    if not spec["evidence"]:
        p.append("evidence: at least one P1 finding ID is required")
    for f in spec["evidence"]:
        if f not in findings:
            p.append("evidence cites unknown or dropped P1 finding '%s'" % f)
    if spec["belief_id"] not in {b["id"] for b in beliefs["beliefs"]}:
        p.append("belief_id '%s' is not a known belief" % spec["belief_id"])
    if set(spec["variants"]) != {"A", "B"}:
        p.append("variants must be exactly A (control) and B (challenger)")
    if spec["unit"] != "contact":
        p.append("unit must be 'contact'")
    if spec["primary_metric"] not in PRIMARY_METRICS:
        p.append("primary_metric must be one of %s" % ", ".join(PRIMARY_METRICS))
    for g in spec["guardrails"]:
        tol = g.get("max_harm_abs")
        if g.get("metric") not in METRICS or isinstance(tol, bool) or not isinstance(tol, (int, float)) or not 0 < tol < 1:
            p.append("each guardrail needs a known metric and 0 < max_harm_abs < 1 (an absolute rate difference)")
    if not 0 < spec["baseline_rate"] < 1:
        p.append("baseline_rate must be in (0,1)")
    if spec["baseline_source"] not in ("history", "assumed"):
        p.append("baseline_source must be 'history' or 'assumed'")
    if spec["mde_relative"] <= 0 or spec["baseline_rate"] * (1 + spec["mde_relative"]) >= 1:
        p.append("mde_relative must be > 0 and keep the rate below 1")
    if spec["weekly_volume_per_arm"] < 1 or not 1 <= spec["max_weeks"] <= 26:
        p.append("weekly_volume_per_arm >= 1 and 1 <= max_weeks <= 26")
    cp = spec["checkpoints"]
    if not cp or cp[-1] != 1.0 or any(not 0 < x <= 1 for x in cp) or cp != sorted(set(cp)):
        p.append("checkpoints must rise and end at 1.0")
    for k in stats.DEFAULT_RULE:
        if k not in spec["decision_rule"]:
            p.append("decision_rule missing '%s'" % k)
    for k in ("segment", "channel", "period"):
        if k not in spec["scope"]:
            p.append("scope needs %s" % k)
    claim_ids = {c["id"] for c in claims.get("claims", [])}
    for arm, v in spec["variants"].items():
        if not isinstance(v.get("claims_used"), list):
            p.append("variant %s must declare claims_used (a list, empty if it states no product fact); control included" % arm)
        for cid in v.get("claims_used", []):
            if cid not in claim_ids:
                p.append("variant %s declares unknown claim '%s' (claims.json)" % (arm, cid))
        text = " ".join(str(v.get(k, "")) for k in ("subject", "body", "headline"))
        for hit in banned_hits(text, rules):
            p.append("variant %s uses banned language: '%s'" % (arm, hit))
    return p


def cmd_bet_new(led, a):
    spec = json.loads(Path(a.file).read_text(encoding="utf-8"))
    claims = json.loads((led.dir / "claims.json").read_text(encoding="utf-8"))
    probs = validate_bet(spec, active_findings(led), claims, rules_current(led), beliefs_current(led))
    if probs:
        raise Invalid(probs)
    if led.one("SELECT 1 FROM bets WHERE bet_id=?", (spec["bet_id"],)):
        raise Invalid("bet %s already exists; bets are never overwritten. Use a new bet_id." % spec["bet_id"])
    write(bet_dir(led, spec["bet_id"]) / "bet.json", dump(spec))
    sha = digest(spec)
    led.db.execute("INSERT INTO bets VALUES(?,?,?,?,?)", (spec["bet_id"], sha, "draft", now(), 0))
    led.audit("bet-new", {"bet_id": spec["bet_id"], "sha": sha})
    b = next(x for x in beliefs_current(led)["beliefs"] if x["id"] == spec["belief_id"])
    return {"ok": True, "bet_id": spec["bet_id"], "spec_sha": sha, "next": "decidability --bet %s" % spec["bet_id"],
            "tests_belief": {"id": b["id"], "statement": b["statement"], "scope": b["scope"]},
            "check_before_approving": "Does this hypothesis really test that belief? The bet-belief link is your judgement: "
                                      "the verdict will only ever move this belief, within this scope."}


def cmd_decidability(led, a):
    spec, sha, lock = load_bet(led, a.bet)
    rep = simulate.decidability(spec, runs=a.runs)
    rep["spec_sha"] = sha
    write(bet_dir(led, a.bet) / "decidability.json", dump(rep))
    rsha = digest(rep)
    led.db.execute("INSERT OR REPLACE INTO decidability VALUES(?,?,?,?,?,?)",
                   (a.bet, sha, rsha, int(rep["decidable"]), rep["p_answer"], now()))
    rep["report_sha"] = rsha
    rep["approve_with"] = "approve --bet %s --hash %s" % (a.bet, sha) if rep["decidable"] else \
        "refused: chance of an answer %.2f < %.2f. Fix the bet, or approve with --override \"<reason>\" (audited)." % (
            rep["p_answer"], spec["decision_rule"]["decidable_min"])
    return rep


def cmd_approve(led, a):
    spec, sha, lock = load_bet(led, a.bet)
    if lock:
        raise Invalid("bet %s is already locked." % a.bet)
    if a.hash != sha:
        raise Invalid("hash does not match the current spec (%s...). Re-read the bet and approve its hash." % sha[:12])
    d = led.one("SELECT * FROM decidability WHERE bet_id=? AND spec_sha=?", (a.bet, sha))
    if not d:
        raise Invalid("run 'decidability --bet %s' first." % a.bet)
    rep = json.loads((bet_dir(led, a.bet) / "decidability.json").read_text(encoding="utf-8"))
    if digest(rep) != d["report_sha"]:
        raise Invalid("decidability.json changed after it was recorded.")
    if not d["decidable"] and not a.override:
        raise Invalid("refused: the chance this test gives an answer is %.2f, below %.2f. See the suggestions in "
                      "decidability.json, or pass --override \"<reason>\" (audited)." % (d["p_answer"], spec["decision_rule"]["decidable_min"]))
    led.db.execute("INSERT INTO locks VALUES(?,?,?,?,?)", (a.bet, sha, d["report_sha"], a.override, now()))
    led.db.execute("UPDATE bets SET status='locked' WHERE bet_id=?", (a.bet,))
    write(bet_dir(led, a.bet) / "LOCK", sha + "\n")
    led.audit("approve", {"bet_id": a.bet, "spec_sha": sha, "override": a.override})
    return {"ok": True, "locked": sha, "override": a.override}


# ------------------------------------------------------------------ assignment
def arm_for(bet_id, seed, contact_id):
    return "A" if int(hashlib.sha256(("%s|%s|%s" % (bet_id, seed, contact_id)).encode()).hexdigest(), 16) % 2 == 0 else "B"


def cmd_assign(led, a):
    spec, sha, lock = load_bet(led, a.bet, need_lock=True)
    headers, rows = read_csv(a.contacts)
    probs = pii_problems(headers, rows)
    if "contact_id" not in headers:
        probs.append("contacts CSV needs a contact_id column")
    ids = [r["contact_id"].strip() for r in rows] if "contact_id" in headers else []
    bad = [i for i in ids if not ID_RE.match(i)]
    if bad:
        probs.append("%d contact IDs are not opaque IDs (^[A-Za-z0-9_-]{4,64}$), e.g. %s" % (len(bad), bad[:3]))
    if len(set(ids)) != len(ids):
        probs.append("duplicate contact IDs in the contacts file")
    if probs:
        raise Invalid(probs)
    simulated = any((r.get("stamp") or "").startswith("SIMULATED") for r in rows)
    out, n = [], {"A": 0, "B": 0}
    with led.bulk():
        for cid in ids:
            arm = arm_for(spec["bet_id"], spec["seed"], cid)
            prev = led.one("SELECT arm FROM assignments WHERE bet_id=? AND contact_id=?", (a.bet, cid))
            if prev and prev["arm"] != arm:
                raise Invalid("assignment for %s changed between runs (should be impossible)" % cid)
            if not prev:
                led.db.execute("INSERT INTO assignments VALUES(?,?,?)", (a.bet, cid, arm))
            n[arm] += 1
    allrows = led.q("SELECT contact_id, arm FROM assignments WHERE bet_id=? ORDER BY contact_id", (a.bet,))
    lines = ["contact_id,arm"] + ["%s,%s" % (r["contact_id"], r["arm"]) for r in allrows]
    write(bet_dir(led, a.bet) / "assignment.csv", "\n".join(lines) + "\n")
    if simulated:
        led.db.execute("UPDATE bets SET simulated=1 WHERE bet_id=?", (a.bet,))
    tot = {"A": sum(1 for r in allrows if r["arm"] == "A"), "B": sum(1 for r in allrows if r["arm"] == "B")}
    led.audit("assign", {"bet_id": a.bet, "added": n, "total": tot})
    return {"ok": True, "added": n, "total": tot, "balance_srm_p": stats.srm_pvalue(tot["A"], tot["B"]), "seed": spec["seed"],
            "stamp": STAMP if simulated else None}


# ------------------------------------------------------------------ import
def load_mapping(name):
    path = TOOLS / "mappings" / ("%s.json" % name)
    if not path.exists():
        raise Invalid("no mapping '%s' in tools/mappings/" % name)
    return json.loads(path.read_text(encoding="utf-8"))


def _import_rows(led, a, spec, cols, headers, rows, metrics, import_id):
    if a.aggregate:
        need = [cols["arm"], cols["sent"], cols["sent_at"]] + [cols.get(m, m) for m in metrics]
        miss = [c for c in need if c not in headers]
        if miss:
            raise Invalid("aggregate import is missing columns %s" % miss)
        for r in rows:
            arm = r[cols["arm"]].strip()
            if arm not in ("A", "B"):
                raise Invalid("arm must be A or B")
            ev = {m: int(r[cols.get(m, m)]) for m in metrics}
            led.db.execute("INSERT INTO aggregates VALUES(?,?,?,?,?,?)",
                           (a.bet, import_id, arm, int(r[cols["sent"]]), canon(ev), r[cols["sent_at"]].strip()))
    else:
        need = [cols["contact_id"], cols["arm_sent"], cols["sent_at"]] + [cols.get(m, m) for m in metrics]
        miss = [c for c in need if c not in headers]
        if miss:
            raise Invalid("import is missing columns %s (mapping %s)" % (miss, a.mapping))
        for i, r in enumerate(rows):
            arm = r[cols["arm_sent"]].strip()
            if arm not in ("A", "B"):
                raise Invalid("row %d: arm_sent must be A or B" % (i + 2))
            try:
                date.fromisoformat(r[cols["sent_at"]].strip()[:10])
                ev = {m: int(r[cols.get(m, m)]) for m in metrics}
            except ValueError:
                raise Invalid("row %d: sent_at must be an ISO date and metrics 0/1" % (i + 2))
            if any(v not in (0, 1) for v in ev.values()):
                raise Invalid("row %d: per-contact metrics must be 0 or 1" % (i + 2))
            led.db.execute("INSERT INTO sends VALUES(?,?,?,?,?,?,?)",
                           (a.bet, import_id, i, r[cols["contact_id"]].strip(), arm, r[cols["sent_at"]].strip()[:10], canon(ev)))


def cmd_import(led, a):
    spec, sha, lock = load_bet(led, a.bet, need_lock=True)
    mp = load_mapping(a.mapping)
    headers, rows = read_csv(a.file)
    probs = pii_problems(headers, rows)
    if probs:
        raise Invalid(probs)
    fsha = sha_file(a.file)
    if led.one("SELECT 1 FROM imports WHERE bet_id=? AND file_sha=?", (a.bet, fsha)):
        raise Invalid("this exact file was already imported for %s" % a.bet)
    cols = mp["columns"]
    metrics = [spec["primary_metric"]] + [g["metric"] for g in spec["guardrails"]]
    simulated = any((r.get(cols.get("stamp", "stamp")) or "").startswith("SIMULATED") for r in rows)
    import_id = "%s-%03d" % (a.bet, (led.one("SELECT COUNT(*) c FROM imports WHERE bet_id=?", (a.bet,))["c"] + 1))
    with led.bulk():
        _import_rows(led, a, spec, cols, headers, rows, metrics, import_id)
    led.db.execute("INSERT INTO imports VALUES(?,?,?,?,?,?,?,?)",
                   (import_id, a.bet, fsha, a.mapping, int(a.aggregate), len(rows), int(simulated), now()))
    if simulated:
        led.db.execute("UPDATE bets SET simulated=1 WHERE bet_id=?", (a.bet,))
    led.db.execute("UPDATE bets SET status='running' WHERE bet_id=?", (a.bet,))
    led.audit("import", {"bet_id": a.bet, "import_id": import_id, "rows": len(rows), "file_sha": fsha, "mapping": a.mapping,
                         "untested_mapping": mp.get("untested", False)})
    out = {"ok": True, "import_id": import_id, "rows": len(rows), "stamp": STAMP if simulated else None}
    if a.aggregate:
        out["warning"] = "arm-level aggregates: integrity checks limited (no contamination, unknown-ID or duplicate checks)"
    if mp.get("untested"):
        out["warning_mapping"] = "mapping '%s' is an UNTESTED stub" % a.mapping
    return out


# ------------------------------------------------------------------ integrity + sample at a checkpoint
def collect(led, spec):
    """Clean per-contact sends (first send per contact counts) and integrity counts."""
    bet = spec["bet_id"]
    assigned = {r["contact_id"]: r["arm"] for r in led.q("SELECT contact_id, arm FROM assignments WHERE bet_id=?", (bet,))}
    rows = led.q("SELECT * FROM sends WHERE bet_id=? ORDER BY sent_at, import_id, seq", (bet,))
    seen, clean = {}, []
    unknown, contaminated, dups = [], [], []
    for r in rows:
        cid = r["contact_id"]
        if cid not in assigned:
            unknown.append(cid)
            continue
        if cid in seen:
            dups.append({"contact_id": cid, "kept_sent_at": seen[cid], "dropped_sent_at": r["sent_at"]})
            continue
        seen[cid] = r["sent_at"]
        if r["arm_sent"] != assigned[cid]:
            contaminated.append(cid)
            continue
        clean.append({"contact_id": cid, "arm": r["arm_sent"], "sent_at": r["sent_at"], "events": json.loads(r["events"])})
    total = len(rows)
    return clean, {"rows": total, "unknown_ids": len(unknown), "unknown_examples": unknown[:5],
                   "contaminated": len(contaminated), "contamination_rate": (len(contaminated) / max(1, total - len(unknown))),
                   "duplicates": len(dups), "duplicate_rate": len(dups) / max(1, total), "duplicate_examples": dups[:5]}


def planned_sizes(led, spec):
    rep = json.loads((bet_dir(led, spec["bet_id"]) / "decidability.json").read_text(encoding="utf-8"))
    return rep["checkpoint_sizes_per_arm"], rep


def sample_at(clean, size):
    """The first `size` clean sends per arm in send order (deterministic)."""
    out = {"A": [], "B": []}
    for r in clean:
        if len(out[r["arm"]]) < size:
            out[r["arm"]].append(r)
    return out


def counts(sample, metric):
    return {arm: (sum(r["events"][metric] for r in rs), len(rs)) for arm, rs in sample.items()}


def integrity_verdict(ig, n_a, n_b, aggregate_only):
    blocks = []
    if not aggregate_only:
        if ig["unknown_ids"]:
            blocks.append("unknown contact IDs: %d (first: %s)" % (ig["unknown_ids"], ", ".join(ig["unknown_examples"])))
        if ig["contamination_rate"] > INTEGRITY["contamination_max"]:
            blocks.append("contamination %.1f%% > 5%% (arm sent differs from arm assigned)" % (100 * ig["contamination_rate"]))
        if ig["duplicate_rate"] > INTEGRITY["duplicate_max"]:
            blocks.append("duplicate sends %.1f%% > 1%% (first send counts)" % (100 * ig["duplicate_rate"]))
    p = stats.srm_pvalue(n_a, n_b)
    if p < INTEGRITY["srm_p"]:
        blocks.append("sample-ratio mismatch p=%.2g < 0.001" % p)
    return blocks, p


def cmd_status(led, a):
    spec, sha, lock = load_bet(led, a.bet, need_lock=True)
    clean, ig = collect(led, spec)
    sizes, rep = planned_sizes(led, spec)
    sent = {"A": sum(1 for r in clean if r["arm"] == "A"), "B": sum(1 for r in clean if r["arm"] == "B")}
    reached = [i for i, s in enumerate(sizes) if min(sent.values()) >= s]
    return {"bet": a.bet, "state": "interim, no verdict" if not reached else "checkpoint %d reached: run judge" % (max(reached) + 1),
            "sent_per_arm": sent, "checkpoint_sizes_per_arm": sizes,
            "note": "counts only between checkpoints: no rates, no leader"}


def cmd_judge(led, a):
    spec, sha, lock = load_bet(led, a.bet, need_lock=True)
    sizes, rep = planned_sizes(led, spec)
    agg = led.q("SELECT * FROM aggregates WHERE bet_id=?", (a.bet,))
    clean, ig = collect(led, spec)
    done = {r["checkpoint"] for r in led.q("SELECT checkpoint FROM verdicts WHERE bet_id=?", (a.bet,))}
    final_done = led.one("SELECT verdict FROM verdicts WHERE bet_id=? AND verdict IN ('SWITCH','STOP_B','NO_RELIABLE_DIFFERENCE')", (a.bet,))
    if final_done:
        raise Invalid("bet %s already has a final verdict (%s)." % (a.bet, final_done["verdict"]))
    metric = spec["primary_metric"]
    if agg:
        sample = None
        tot = {"A": [0, 0, {}], "B": [0, 0, {}]}
        last_sent = max(r["sent_at"] for r in agg)
        for r in agg:
            ev = json.loads(r["events"])
            tot[r["arm"]][1] += r["sent"]
            for m, v in ev.items():
                tot[r["arm"]][2][m] = tot[r["arm"]][2].get(m, 0) + v
        sent = {k: v[1] for k, v in tot.items()}
    else:
        sent = {"A": sum(1 for r in clean if r["arm"] == "A"), "B": sum(1 for r in clean if r["arm"] == "B")}
    k = None
    for i, s in enumerate(sizes):
        if min(sent.values()) >= s and i not in done:
            k = i
            break
    if k is None:
        return {"bet": a.bet, "state": "interim, no verdict", "sent_per_arm": sent, "checkpoint_sizes_per_arm": sizes,
                "note": "no new checkpoint reached; counts only, no rates, no leader"}
    size = sizes[k]
    final = k == len(sizes) - 1
    if agg:
        ev = {arm: tot[arm][2] for arm in "AB"}
        n = {arm: tot[arm][1] for arm in "AB"}
        prim = (ev["A"][metric], n["A"], ev["B"][metric], n["B"])
        gl = [(g["metric"], ev["A"][g["metric"]], n["A"], ev["B"][g["metric"]], n["B"], g["max_harm_abs"]) for g in spec["guardrails"]]
        sample_last = last_sent
    else:
        sample = sample_at(clean, size)
        c = counts(sample, metric)
        prim = (c["A"][0], c["A"][1], c["B"][0], c["B"][1])
        gl = []
        for g in spec["guardrails"]:
            gc = counts(sample, g["metric"])
            gl.append((g["metric"], gc["A"][0], gc["A"][1], gc["B"][0], gc["B"][1], g["max_harm_abs"]))
        sample_last = max(r["sent_at"] for rs in sample.values() for r in rs)
    blocks, srm_p = integrity_verdict(ig, prim[1], prim[3], bool(agg))
    lag_ok = date.fromisoformat(sample_last) + timedelta(days=spec["expected_outcome_lag_days"]) <= today()
    res = stats.decide(prim, gl, spec["baseline_rate"], spec["decision_rule"], final, integrity_ok=not blocks, lag_ok=lag_ok)
    detail = {"bet_id": a.bet, "checkpoint": k + 1, "of": len(sizes), "final": final, "size_per_arm": size,
              "primary": {"metric": metric, "A": [prim[0], prim[1]], "B": [prim[2], prim[3]]},
              "p_b_better": res["p_b_better"], "p_b_worse": 1 - res["p_b_better"],
              "loss_b": res["loss_b"], "loss_a": res["loss_a"], "el_per_1000_if_b": res["loss_b"] * 1000,
              "guards": res["guards"], "integrity": dict(ig, srm_p=srm_p, blocks=blocks, aggregate_only=bool(agg)),
              "outcome_lag": {"last_send": sample_last, "lag_days": spec["expected_outcome_lag_days"], "elapsed": lag_ok,
                              "today": today().isoformat()},
              "naive_leader": "B" if prim[2] > prim[0] else ("A" if prim[0] > prim[2] else "tie"),
              "verdict": res["verdict"], "why": res.get("why"), "simulated": bool(led.one(
                  "SELECT simulated FROM bets WHERE bet_id=?", (a.bet,))["simulated"]),
              "rule": spec["decision_rule"], "spec_sha": sha}
    if res["verdict"] is None:
        detail["state"] = "no verdict: " + ", ".join(
            (["integrity checks failed"] if blocks else []) + (["outcomes may not have arrived (lag not elapsed)"] if not lag_ok else []))
        return detail
    aA, bA = stats.posterior(prim[0], prim[1])
    aB, bB = stats.posterior(prim[2], prim[3])
    detail["cri90"] = stats.credible_interval_diff(aA, bA, aB, bB, rng=simulate.seeded(spec["seed"], "cri", k))
    gap = abs(prim[2] - prim[0])
    if not final and gap > 0:
        detail["aa_chance_of_gap"] = {"gap": gap, "n_per_arm": prim[1], "baseline": spec["baseline_rate"],
                                      "p": simulate.chance_of_gap(spec["baseline_rate"], prim[1], gap,
                                                                  seed=simulate.hash_seed(spec["seed"], "gap", k)),
                                      "runs": 20000, "stamp": STAMP,
                                      "source": "simulate.chance_of_gap: A/A at the bet's baseline and this checkpoint's size"}
    if res["verdict"] == "KEEP_RUNNING":
        detail["forecast_p_answer_by_final"] = simulate.forecast(prim[0], prim[1], prim[2], prim[3], sizes[-1],
                                                                 spec["baseline_rate"], spec["decision_rule"],
                                                                 seed=simulate.hash_seed(spec["seed"], "forecast", k))
    detail["plain"] = plain_language(detail)
    vsha = digest(detail)
    write(bet_dir(led, a.bet) / "verdicts" / ("checkpoint-%d.json" % (k + 1)), dump(detail))
    led.db.execute("INSERT INTO verdicts VALUES(?,?,?,?,?,?)", (a.bet, k, res["verdict"], canon(detail), vsha, now()))
    if final or res["verdict"] in ("SWITCH", "STOP_B"):
        led.db.execute("UPDATE bets SET status='judged' WHERE bet_id=?", (a.bet,))
    led.audit("judge", {"bet_id": a.bet, "checkpoint": k + 1, "verdict": res["verdict"], "sha": vsha})
    return detail


ACTIONS = {"SWITCH": "Switch to B.", "STOP_B": "Stop B and keep A.",
           "KEEP_RUNNING": "Keep running: not enough evidence yet. No winner is declared.",
           "NO_RELIABLE_DIFFERENCE": "No reliable difference. Choose on cost or brand. The belief stays unresolved."}


def plain_language(d):
    return {"action": ACTIONS[d["verdict"]],
            "chance_b_worse": d["p_b_worse"],
            "cost_of_wrong_per_1000": d["el_per_1000_if_b"],
            "unit": plural(d["primary"]["metric"]) + " per 1,000 contacts"}


# ------------------------------------------------------------------ beliefs: propose / apply / replay
def scope_within(inner, outer):
    return all(inner.get(k) == outer.get(k) for k in ("segment", "channel", "period"))


def final_verdict(led, bet_id):
    r = led.one("SELECT * FROM verdicts WHERE bet_id=? AND verdict IN ('SWITCH','STOP_B','NO_RELIABLE_DIFFERENCE')", (bet_id,))
    return (json.loads(r["detail"]), r["sha"]) if r else (None, None)


def cmd_belief_propose(led, a):
    spec, sha, lock = load_bet(led, a.from_verdict, need_lock=True)
    v, vsha = final_verdict(led, a.from_verdict)
    if not v:
        raise Invalid("refused: bet %s has no judged verdict; a belief can't change without one." % a.from_verdict)
    beliefs = beliefs_current(led)
    b = next((x for x in beliefs["beliefs"] if x["id"] == spec["belief_id"]), None)
    new_status = a.status or VERDICT_TO_STATUS[v["verdict"]]
    scope = json.loads(a.scope) if a.scope else dict(spec["scope"])
    prop = {"belief_id": b["id"], "from_status": b["status"], "to_status": new_status, "bet_id": a.from_verdict,
            "verdict": v["verdict"], "verdict_sha": vsha, "scope": scope, "beliefs_version": beliefs["_version"],
            "statement": b["statement"], "simulated": v.get("simulated", False)}
    check_proposal(prop, spec, v)
    psha = digest(prop)
    write(led.dir / "proposals" / ("belief-%s.json" % psha[:16]), dump(prop))
    led.db.execute("INSERT OR IGNORE INTO belief_proposals VALUES(?,?,?,?,?)", (psha, a.from_verdict, canon(prop), "proposed", now()))
    led.audit("belief-propose", {"sha": psha, "proposal": prop})
    return {"ok": True, "proposal": prop, "sha": psha,
            "apply_with": "belief-apply %s --approve %s" % (led.dir / "proposals" / ("belief-%s.json" % psha[:16]), psha)}


def check_proposal(prop, spec, v):
    probs = []
    if prop["to_status"] not in STATUSES:
        probs.append("unknown status %s" % prop["to_status"])
    if v["verdict"] == "NO_RELIABLE_DIFFERENCE" and prop["to_status"] != "unresolved":
        probs.append("refused: after NO_RELIABLE_DIFFERENCE the only allowed status is 'unresolved'")
    elif v["verdict"] in VERDICT_TO_STATUS and prop["to_status"] != VERDICT_TO_STATUS[v["verdict"]]:
        probs.append("refused: verdict %s allows only '%s'" % (v["verdict"], VERDICT_TO_STATUS[v["verdict"]]))
    if not scope_within(prop["scope"], spec["scope"]):
        probs.append("refused: the scope may not be wider than (or different from) the bet's scope %s" % canon(spec["scope"]))
    if probs:
        raise Invalid(probs)


def cmd_belief_apply(led, a):
    prop = json.loads(Path(a.proposal).read_text(encoding="utf-8"))
    psha = digest(prop)
    if a.approve != psha:
        raise Invalid("approval hash does not match the proposal (%s...)." % psha[:12])
    row = led.one("SELECT status FROM belief_proposals WHERE sha=?", (psha,))
    if not row:
        raise Invalid("unknown proposal (not created by belief-propose).")
    if row["status"] != "proposed":
        raise Invalid("proposal already %s." % row["status"])
    spec, _, _ = load_bet(led, prop["bet_id"], need_lock=True)
    v, vsha = final_verdict(led, prop["bet_id"])
    if not v or vsha != prop["verdict_sha"]:
        raise Invalid("the verdict this proposal rests on is missing or changed.")
    check_proposal(prop, spec, v)
    beliefs = beliefs_current(led)
    if beliefs["_version"] != prop["beliefs_version"]:
        raise Invalid("beliefs changed since the proposal (v%d now); propose again." % beliefs["_version"])
    for b in beliefs["beliefs"]:
        if b["id"] == prop["belief_id"]:
            b["status"] = prop["to_status"]
            b["scope"] = prop["scope"]
            b["experimental_evidence"].append({"bet_id": prop["bet_id"], "verdict": prop["verdict"], "verdict_sha": vsha,
                                               "simulated": prop["simulated"]})
            b["history"].append({"version": beliefs["_version"] + 1, "status": prop["to_status"], "by": "verdict " + prop["bet_id"],
                                 "approved": psha[:16], "at": today().isoformat()})
    reason = "%s: %s -> %s (verdict %s on %s%s, approved %s)" % (prop["belief_id"], prop["from_status"], prop["to_status"],
                                                                prop["verdict"], prop["bet_id"], ", SIMULATED" if prop["simulated"] else "", psha[:12])
    v2 = write_beliefs(led, {"beliefs": [{k: x for k, x in b.items()} for b in beliefs["beliefs"]]}, reason, psha)
    led.db.execute("UPDATE belief_proposals SET status='applied' WHERE sha=?", (psha,))
    led.audit("belief-apply", {"sha": psha, "version": v2})
    return {"ok": True, "beliefs_version": v2, "change": reason}


def cmd_beliefs_replay(led, a):
    """Re-derive statuses from the seed version + applied proposals + stored verdicts; compare with the latest file."""
    seed = beliefs_current(led, 1)
    derived = {b["id"]: b["status"] for b in seed["beliefs"]}
    problems = []
    for r in led.q("SELECT * FROM belief_proposals WHERE status='applied' ORDER BY created_at"):
        prop = json.loads(r["body"])
        v, vsha = final_verdict(led, prop["bet_id"])
        if not v or vsha != prop["verdict_sha"]:
            problems.append("proposal %s rests on a missing or changed verdict" % r["sha"][:12])
            continue
        if VERDICT_TO_STATUS.get(v["verdict"]) != prop["to_status"]:
            problems.append("proposal %s status does not follow from its verdict" % r["sha"][:12])
        derived[prop["belief_id"]] = VERDICT_TO_STATUS.get(v["verdict"])
    latest = beliefs_current(led)
    stored = {b["id"]: b["status"] for b in latest["beliefs"]}
    diffs = [{"belief": k, "stored": stored.get(k), "derived": derived.get(k)} for k in sorted(set(stored) | set(derived))
             if stored.get(k) != derived.get(k)]
    return {"ok": not diffs and not problems, "version": latest["_version"], "differences": diffs, "problems": problems}


def cmd_beliefs(led, a):
    b = beliefs_current(led)
    return {"version": b["_version"], "beliefs": [{k: x[k] for k in ("id", "status", "scope", "statement")} for x in b["beliefs"]]}


# ------------------------------------------------------------------ rejections -> proposed rules
def cmd_reject(led, a):
    load_bet(led, a.bet)
    if a.reason not in REJECT_CODES:
        raise Invalid("reason must be one of %s" % ", ".join(REJECT_CODES))
    if a.reason == "other" and not a.note:
        raise Invalid("'other' needs --note")
    led.db.execute("INSERT INTO rejections(bet_id, reason, note, at) VALUES(?,?,?,?)", (a.bet, a.reason, a.note, now()))
    led.db.execute("UPDATE bets SET status='rejected' WHERE bet_id=? AND status IN ('draft')", (a.bet,))
    led.audit("reject", {"bet_id": a.bet, "reason": a.reason, "note": a.note})
    return {"ok": True, "rejected": a.bet, "reason": a.reason}


def cmd_propose_rules(led, a):
    rows = led.q("SELECT reason, note, bet_id FROM rejections ORDER BY id")
    by = {}
    for r in rows:
        by.setdefault(r["reason"], []).append(r)
    out = []
    for reason, rs in sorted(by.items()):
        if len(rs) < REJECT_REPEAT:
            continue
        notes = [r["note"] for r in rs if r["note"]]
        kind = "banned" if reason == "unsupported_claim" else "taste"
        body = {"kind": kind, "reason": reason, "count": len(rs), "bets": [r["bet_id"] for r in rs], "notes": notes,
                "add": [n.strip().lower() for n in notes if kind == "banned"] if kind == "banned" else notes}
        sha = digest(body)
        write(led.dir / "proposals" / ("rule-%s.json" % sha[:16]), dump(body))
        led.db.execute("INSERT OR IGNORE INTO rule_proposals VALUES(?,?,?,?)", (sha, canon(body), "proposed", now()))
        out.append({"proposal": body, "sha": sha, "apply_with": "apply-rule %s --approve %s" % (
            led.dir / "proposals" / ("rule-%s.json" % sha[:16]), sha)})
    return {"ok": True, "proposals": out, "note": "nothing is applied without approval"}


def cmd_apply_rule(led, a):
    body = json.loads(Path(a.proposal).read_text(encoding="utf-8"))
    sha = digest(body)
    if a.approve != sha:
        raise Invalid("approval hash does not match the proposal.")
    row = led.one("SELECT status FROM rule_proposals WHERE sha=?", (sha,))
    if not row or row["status"] != "proposed":
        raise Invalid("unknown or already-applied proposal.")
    rules = rules_current(led)
    key = body["kind"]
    rules[key] = sorted(set(rules.get(key, [])) | set(body["add"]))
    v = write_rules(led, rules, "%s rule from %d '%s' rejections (approved %s)" % (key, body["count"], body["reason"], sha[:12]))
    led.db.execute("UPDATE rule_proposals SET status='applied' WHERE sha=?", (sha,))
    led.audit("apply-rule", {"sha": sha, "version": v})
    return {"ok": True, "rules_version": v}


# ------------------------------------------------------------------ cost log
def validation_model_cost(prices):
    """API-equivalent $ of the validation study's model calls (validation/hunch/costs.json), so the $4 stop covers all of P3."""
    path = PROJECT / "validation" / "hunch" / "costs.json"
    if not path.exists():
        return 0.0
    share = prices["assumption"]["input_share"]
    tot = 0.0
    for c in json.loads(path.read_text(encoding="utf-8"))["calls"]:
        m = prices["models"][c["model"]]
        tot += c["tokens"] / 1e6 * (share * m["input"] + (1 - share) * m["output"])
    return tot


def cmd_cost(led, a):
    prices = json.loads((TOOLS / "model_prices.json").read_text(encoding="utf-8"))
    m = prices["models"].get(a.model)
    if not m:
        raise Invalid("unknown model %s (model_prices.json)" % a.model)
    share = prices["assumption"]["input_share"]
    usd = a.tokens / 1e6 * (share * m["input"] + (1 - share) * m["output"])
    led.db.execute("INSERT INTO costs(step, model, tokens, overhead_tokens, api_equiv_usd, at) VALUES(?,?,?,?,?,?)",
                   (a.step, a.model, a.tokens, a.overhead_tokens, usd, now()))
    total = (led.one("SELECT SUM(api_equiv_usd) s FROM costs")["s"] or 0) + validation_model_cost(prices)
    out = {"ok": True, "api_equiv_usd": round(usd, 4), "total_api_equiv_usd": round(total, 4),
           "total_includes": "this workspace's ledger + validation/hunch/costs.json (whole Project 3)",
           "note": "API-equivalent only: no API key, no charge (Claude Code subagents on Aryaman's plan)"}
    if total >= 4:
        out["STOP"] = "API-equivalent total has reached $4: stop and tell Aryaman before any further model call."
    return out


# ------------------------------------------------------------------ memo (facts + number guard)
GUARD = json.loads((TOOLS / "guard_words.json").read_text(encoding="utf-8"))
# CP4b: the model writes ONE slot, and only in a week with new market evidence. Headline and belief statements are code.
PROSE_SLOTS = {"market_summary": 400}
FACT_RE = re.compile(r"\{\{fact:([a-z0-9_]+)\}\}")


def guard_prose(slot, text, allowed_keys, no_direction):
    """Number guard for one model-written prose slot (CP1 review change 1). Returns problems."""
    p = []
    if slot not in PROSE_SLOTS:
        return ["unknown prose slot '%s'" % slot]
    if len(text) > PROSE_SLOTS[slot]:
        p.append("%s: longer than %d characters" % (slot, PROSE_SLOTS[slot]))
    if "<<copy>>" in text or "<</copy>>" in text or "<<" in text:
        p.append("%s: copy markers are inserted by code only" % slot)
    for k in FACT_RE.findall(text):
        if k not in allowed_keys:
            p.append("%s: fact key '%s' is not allowed in this slot" % (slot, k))
    bare = FACT_RE.sub(" ", text)
    if "{{" in bare or "}}" in bare:
        p.append("%s: malformed placeholder" % slot)
    if re.search(r"\d", bare):
        p.append("%s: raw digit in model prose (numbers must be {{fact:...}} placeholders)" % slot)
    low = bare.lower()
    for w in GUARD["number_words"]:
        if re.search(r"\b%s\b" % re.escape(w), low):
            p.append("%s: number word '%s' in model prose" % (slot, w))
    for pat in GUARD["number_patterns"]:
        if re.search(pat, low):
            p.append("%s: quantity pattern '%s' in model prose" % (slot, pat))
    if no_direction:
        for w in GUARD["direction_words"]:
            if re.search(r"\b%s\b" % re.escape(w), low):
                p.append("%s: direction word '%s' while there is no verdict for a winner" % (slot, w))
    return p


def resolve(text, facts):
    def sub(m):
        k = m.group(1)
        if k not in facts:
            raise Invalid("unknown fact key '%s'" % k)
        return str(facts[k]["text"])
    return FACT_RE.sub(sub, text)


def one_in(x):
    """'1 in N' for a rate x: N rounded to the nearest whole number below 20, else to the nearest 10."""
    n = 1 / x
    return round(n) if n < 20 else int(round(n / 10.0) * 10)


def fact(value, text, source):
    return {"value": value, "text": text, "source": source}


def pct(x, nd=0):
    return ("%." + str(nd) + "f%%") % (100 * x)


def build_facts(led, memo_date):
    """Every number the memo shows, computed by code, with its source."""
    F = {}
    bets = led.q("SELECT * FROM bets ORDER BY created_at")
    prev = led.one("SELECT * FROM memos WHERE memo_date < ? ORDER BY memo_date DESC LIMIT 1", (memo_date,))
    v_mark = (prev["verdict_rowid"] or 0) if prev else 0
    d_mark = (prev["decid_rowid"] or 0) if prev else 0
    # CP4b fix: 'since the last memo' uses ledger row order; wall-clock seconds collided in a fast scripted run
    new_verdicts = led.q("SELECT rowid AS rid, * FROM verdicts WHERE rowid > ? ORDER BY rowid", (v_mark,))
    finals = [r for r in new_verdicts if r["verdict"] != "KEEP_RUNNING"]
    interims = [r for r in new_verdicts if r["verdict"] == "KEEP_RUNNING"]
    F["n_verdicts"] = fact(len(finals), str(len(finals)), "ledger.verdicts (final, SWITCH or STOP_B) since the last memo")
    F["n_checkpoints"] = fact(len(interims), str(len(interims)), "ledger.verdicts KEEP_RUNNING (interim results) since the last memo")
    imps = led.q("SELECT simulated FROM imports")
    F["outcomes"] = fact(len(imps), "SIMULATED" if any(r["simulated"] for r in imps) else ("real" if imps else "none"),
                         "ledger.imports")
    beliefs = beliefs_current(led)
    prev_v = prev["beliefs_version"] if prev else 1
    changed = [r for r in led.q("SELECT * FROM belief_versions WHERE version > ?", (prev_v,))]
    F["n_belief_changes"] = fact(len(changed), str(len(changed)), "ledger.belief_versions since last memo")
    npend = led.one("SELECT COUNT(*) c FROM belief_proposals WHERE status='proposed'")["c"]
    F["n_belief_proposals"] = fact(npend, str(npend), "ledger.belief_proposals awaiting approval")
    # bets assessed since the last memo and still awaiting a decision (a refused bet is shown once, the week it is assessed)
    ready = [b for b in bets if b["status"] == "draft" and led.one(
        "SELECT decidable FROM decidability WHERE bet_id=? AND spec_sha=? AND rowid > ?", (b["bet_id"], b["spec_sha"], d_mark))]
    ready_ok = [b for b in ready if led.one("SELECT decidable FROM decidability WHERE bet_id=? AND spec_sha=?",
                                            (b["bet_id"], b["spec_sha"]))["decidable"]]
    F["n_bets_ready"] = fact(len(ready_ok), str(len(ready_ok)), "bets in draft with a decidable report")
    cal = json.loads((PROJECT / "validation" / "calibration.json").read_text(encoding="utf-8"))
    tc = next(r for r in cal["ladder_tried"] if r["p_switch"] == cal["t_cal"])
    F["aa_false_switch"] = fact(max(s["false_switch"] for s in tc["sizes"]), pct(max(s["false_switch"] for s in tc["sizes"]), 1),
                                "validation/calibration.json (max over sizes, SIMULATED)")
    F["aa_false_stop"] = fact(max(s["false_stop"] for s in tc["sizes"]), pct(max(s["false_stop"] for s in tc["sizes"]), 1),
                              "validation/calibration.json (max over sizes, SIMULATED)")
    lead = [s["b_leads_interim"] for s in tc["sizes"]]
    F["aa_b_leads_interim"] = fact(min(lead), "%s to %s" % (pct(min(lead)), pct(max(lead))),
                                   "validation/calibration.json b_leads_interim (SIMULATED)")
    F["rule_p_switch"] = fact(cal["t_cal"], pct(cal["t_cal"]), "calibrated threshold t_cal")
    cost = led.one("SELECT SUM(tokens) t, SUM(api_equiv_usd) u FROM costs")
    F["tokens"] = fact(cost["t"] or 0, "{:,}".format(cost["t"] or 0), "ledger.costs")
    F["api_equiv_usd"] = fact(cost["u"] or 0, "$%.2f" % (cost["u"] or 0), "ledger.costs (API-equivalent, not charged)")
    val = PROJECT / "validation" / "final" / "results.json"
    F["validation_status"] = fact(val.exists(), "frozen" if val.exists() else "not run yet", str(val))
    if val.exists():
        row = next(r for r in json.loads(val.read_text(encoding="utf-8"))["fake_winner"]["primary"] if r["n"] == 1000)
        F["val_e"] = fact(row["events_per_arm_median"], str(row["events_per_arm_median"]), "validation/final/results.json n=1000")
        F["val_naive_one_in"] = fact(row["naive_wrong"], "1 time in %d" % one_in(row["naive_wrong"]),
                                     "validation/final/results.json n=1000 naive_wrong, as betdesk.one_in(x)")
        F["val_desk_one_in"] = fact(row["judge_wrong_when_speaks"], "1 time in %d" % one_in(row["judge_wrong_when_speaks"]),
                                    "validation/final/results.json n=1000 judge_wrong_when_speaks, as betdesk.one_in(x)")
    hs = PROJECT / "validation" / "hunch" / "final-scores.json"
    if hs.exists():
        acc = max(m["accuracy"]["rate"] for m in json.loads(hs.read_text(encoding="utf-8"))["models"].values())
        F["hunch_acc"] = fact(acc, "%d in 10" % round(10 * acc), "validation/hunch/final-scores.json (best model)")
    else:
        F["hunch_acc"] = fact(None, "unmeasured", "no hunch study yet")
    return F, new_verdicts, ready, beliefs, changed


def md_to_html(md, title):
    """Tiny converter for the memo's own markdown subset (headings, bullets, bold, tables, details, quotes)."""
    out, in_ul, in_table = [], False, False
    for line in md.splitlines():
        esc = html.escape(line)
        esc = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)
        esc = re.sub(r"`(.+?)`", r"<code>\1</code>", esc)
        if line.startswith("|"):
            cells = [c.strip() for c in esc.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):
                continue
            if not in_table:
                out.append("<table>")
                in_table = True
                out.append("<tr>" + "".join("<th>%s</th>" % c for c in cells) + "</tr>")
            else:
                out.append("<tr>" + "".join("<td>%s</td>" % c for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table>")
            in_table = False
        if line.startswith("- "):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append("<li>%s</li>" % esc[2:])
            continue
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if line.startswith("# "):
            out.append("<h1>%s</h1>" % esc[2:])
        elif line.startswith("## "):
            out.append("<h2>%s</h2>" % esc[3:])
        elif line.startswith("&gt; "):
            out.append("<blockquote>%s</blockquote>" % esc[5:])
        elif line.startswith("<details") or line.startswith("</details") or line.startswith("<summary"):
            out.append(line)
        elif line.strip():
            out.append("<p>%s</p>" % esc)
    if in_ul:
        out.append("</ul>")
    if in_table:
        out.append("</table>")
    css = ("body{font:16px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1d1d1f}"
           "h1{font-size:1.5rem}h2{font-size:1.15rem;margin-top:1.6rem;border-top:1px solid #ddd;padding-top:.8rem}"
           "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:.3rem .5rem;text-align:left;font-size:.9rem}"
           "blockquote{background:#fff8e6;border-left:4px solid #e6a700;margin:1rem 0;padding:.6rem 1rem}"
           "code{background:#f2f2f2;padding:0 .2rem;font-size:.85rem}.sim{color:#a33;font-weight:600}"
           "details{margin-top:1.5rem;background:#f7f7f7;padding:.6rem 1rem}")
    return "<!DOCTYPE html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body>%s</body></html>\n" % (
        html.escape(title), css, "\n".join(out))


MARK_RE = re.compile(r"<<(copy|spec)>>(.*?)<</\1>>", re.S)
CODE_RE = re.compile(r"`[^`]*`")


def template_digits(md):
    """Digits left in the code template once facts, verbatim spec/copy text and code spans are removed."""
    t = FACT_RE.sub(" ", MARK_RE.sub(" ", CODE_RE.sub(" ", md)))
    return re.findall(r".{0,20}\d.{0,20}", t)


def belief_link(beliefs, spec):
    """CP4b review: show which canonical belief a bet tests, so the reader can judge the link."""
    b = next((x for x in beliefs["beliefs"] if x["id"] == spec["belief_id"]), None)
    return "- **Tests belief `%s`:** %s" % (spec["belief_id"], spec_text(b["statement"]) if b else "(unknown belief)")


def pl_word(metric_plural):
    return metric_plural[0].upper() + metric_plural[1:]


def plural(metric):
    return {"reply": "replies", "positive_reply": "positive replies", "negative_reply": "negative replies"}.get(metric, metric + "s")


def spec_text(s):
    return "<<spec>>%s<</spec>>" % s.replace("<<", "‹‹")


def copy_text(s):
    return "<<copy>>%s<</copy>>" % " ".join(s.replace("<<", "‹‹").split())


def unmark(md):
    return MARK_RE.sub(lambda m: ("“%s”" % m.group(2)) if m.group(1) == "copy" else m.group(2), md)


def nearest_validation_bucket(events_per_arm):
    path = PROJECT / "validation" / "final" / "results.json"
    if not path.exists():
        return None
    res = json.loads(path.read_text(encoding="utf-8"))
    rows = res.get("fake_winner", {}).get("primary", [])
    if not rows:
        return None
    return min(rows, key=lambda r: abs(r["events_per_arm_median"] - events_per_arm))


def cmd_memo(led, a):
    memo_date = a.date
    date.fromisoformat(memo_date)
    out_dir = led.dir / "memos" / memo_date
    if (out_dir / "MEMO.md").exists():
        raise Invalid("a memo for %s already exists; memos are not overwritten." % memo_date)
    F, new_verdicts, ready, beliefs, changed = build_facts(led, memo_date)
    F["memo_date"] = fact(memo_date, memo_date, "command argument")
    prose = json.loads(Path(a.prose).read_text(encoding="utf-8")) if a.prose else {}
    if a.context:
        prose = {}
    allowed_keys = set(prose) - {"market_summary"}
    if allowed_keys:
        raise Invalid(["prose slot '%s' is not allowed: the model writes only market_summary (CP4b)" % k for k in sorted(allowed_keys)])
    L = ["# %s growth desk · week of {{fact:memo_date}}" % led.target, ""]
    pl = lambda key, one, many: one if F[key]["value"] == 1 else many  # noqa: E731
    parts = []
    if F["n_checkpoints"]["value"]:
        parts.append("{{fact:n_checkpoints}} %s (keep running)" % pl("n_checkpoints", "checkpoint result", "checkpoint results"))
    parts.append("{{fact:n_verdicts}} %s" % pl("n_verdicts", "verdict", "verdicts"))
    parts.append("{{fact:n_belief_changes}} %s" % pl("n_belief_changes", "belief change", "belief changes"))
    parts.append("{{fact:n_bets_ready}} %s ready for your approval" % pl("n_bets_ready", "bet", "bets"))
    if F["n_belief_proposals"]["value"]:
        parts.append("{{fact:n_belief_proposals}} %s awaiting your approval" % pl("n_belief_proposals", "belief change", "belief changes"))
    L.append("**This week: %s.**" % ", ".join(parts))
    no_dir = True
    vblocks = []
    F["per_contacts"] = fact(1000, "1,000", "unit for cost of being wrong")
    F["cri_level"] = fact(0.9, "90%", "credible interval level")
    for i, r in enumerate(new_verdicts):
        d = json.loads(r["detail"])
        spec, _, _ = load_bet(led, d["bet_id"])
        k = "v%d_" % i
        sim = d.get("simulated")
        m = plural(d["primary"]["metric"])
        if d["verdict"] in ("SWITCH", "STOP_B"):
            no_dir = False
        F[k + "checkpoint"] = fact(d["checkpoint"], str(d["checkpoint"]), "verdict detail")
        F[k + "of"] = fact(d["of"], str(d["of"]), "verdict detail")
        F[k + "p_b_worse"] = fact(d["p_b_worse"], pct(d["p_b_worse"]), "stats.prob_b_beats_a (closed form)")
        F[k + "el_per_1000"] = fact(d["el_per_1000_if_b"], "%.1f" % d["el_per_1000_if_b"], "stats.expected_loss (loss of choosing B) x 1000")
        F[k + "rule_stop"] = fact(1 - d["rule"]["p_stop"], pct(1 - d["rule"]["p_stop"]), "locked decision_rule: 1 - p_stop")
        F[k + "rule_switch"] = fact(d["rule"]["p_switch"], pct(d["rule"]["p_switch"]), "locked decision_rule: p_switch")
        F[k + "a_events"] = fact(d["primary"]["A"][0], str(d["primary"]["A"][0]), "sample counts")
        F[k + "b_events"] = fact(d["primary"]["B"][0], str(d["primary"]["B"][0]), "sample counts")
        F[k + "n_per_arm"] = fact(d["size_per_arm"], "{:,}".format(d["size_per_arm"]), "checkpoint size per arm")
        F[k + "cri_low"] = fact(d["cri90"][0], "%+.2f pp" % (100 * d["cri90"][0]), "stats.credible_interval_diff (seeded)")
        F[k + "cri_high"] = fact(d["cri90"][1], "%+.2f pp" % (100 * d["cri90"][1]), "stats.credible_interval_diff (seeded)")
        F[k + "srm_p"] = fact(d["integrity"]["srm_p"], "%.2f" % d["integrity"]["srm_p"], "stats.srm_pvalue")
        F[k + "contam"] = fact(d["integrity"]["contamination_rate"], pct(d["integrity"]["contamination_rate"], 1), "integrity")
        F[k + "dups"] = fact(d["integrity"]["duplicates"], str(d["integrity"]["duplicates"]), "integrity")
        F[k + "unknown"] = fact(d["integrity"]["unknown_ids"], str(d["integrity"]["unknown_ids"]), "integrity")
        stamp = " · `SIMULATED (truth known)`" if sim else ""
        if d["verdict"] == "KEEP_RUNNING":
            head = "## Checkpoint {{fact:%scheckpoint}} of {{fact:%sof}}: keep running (not a verdict)%s" % (k, k, stamp)
        else:
            head = "## Verdict: %s (checkpoint {{fact:%scheckpoint}} of {{fact:%sof}})%s" % (d["verdict"], k, k, stamp)
        vb = ["", head, "", "**%s**" % spec_text(spec["hypothesis"]), "", belief_link(beliefs, spec), "",
              "- %s" % ACTIONS[d["verdict"]]]
        if d["verdict"] == "KEEP_RUNNING":
            F[k + "forecast"] = fact(d["forecast_p_answer_by_final"], pct(d["forecast_p_answer_by_final"]), "simulate.forecast (seeded)")
            vb.append("- **Chance of an answer by the final checkpoint: {{fact:%sforecast}}.** If that is too low for you, decide "
                      "now whether to extend the test or stop it; the rule itself does not change." % k)
        vb += ["- Chance B is actually worse: {{fact:%sp_b_worse}} (the rule needs {{fact:%srule_stop}} worse-chance to "
               "stop B, or {{fact:%srule_switch}} better-chance to switch)" % (k, k, k),
               "- If you switched to B now, expected loss: about {{fact:%sel_per_1000}} %s per {{fact:per_contacts}} contacts" % (k, m),
               "- Sample at this checkpoint: {{fact:%sn_per_arm}} per arm" % k]
        if d["final"]:
            # CP4b: the two-look line (every checkpoint of this bet, oldest first)
            looks = [json.loads(x["detail"]) for x in led.q("SELECT detail FROM verdicts WHERE bet_id=? ORDER BY checkpoint", (d["bet_id"],))]
            segs = []
            for j, lk in enumerate(looks):
                kk = "%slook%d_" % (k, j)
                a_, b_ = lk["primary"]["A"][0], lk["primary"]["B"][0]
                F[kk + "hi"] = fact(max(a_, b_), str(max(a_, b_)), "verdicts/checkpoint-%d.json" % lk["checkpoint"])
                F[kk + "lo"] = fact(min(a_, b_), str(min(a_, b_)), "verdicts/checkpoint-%d.json" % lk["checkpoint"])
                lead = "B ahead" if b_ > a_ else ("A ahead" if a_ > b_ else "tied")
                label = "Final" if lk["final"] else "Interim"
                segs.append("%s: %s {{fact:%shi}}–{{fact:%slo}}" % (label, lead, kk, kk) if lead != "tied" else
                            "%s: tied {{fact:%shi}}–{{fact:%slo}}" % (label, kk, kk))
            if all(lk["verdict"] in ("KEEP_RUNNING", "NO_RELIABLE_DIFFERENCE") for lk in looks):
                segs.append("no reliable difference at either look" if len(looks) == 2 else "no reliable difference at any look")
            truth = spec.get("demo", {}).get("truth")
            tail = " (`SIMULATED`%s)" % ("; truth: " + truth if truth else "") if sim else ""
            vb += ["", "**Both looks (%s): %s.**%s" % (m, " · ".join(segs), tail)]
        direction = {"SWITCH": "B", "STOP_B": "A"}.get(d["verdict"])
        if d["naive_leader"] != "tie" and d["naive_leader"] != direction:
            epa = (d["primary"]["A"][0] + d["primary"]["B"][0]) / 2
            F[k + "events_per_arm"] = fact(epa, "%.0f" % epa, "mean events per arm at this look")
            said = ACTIONS[d["verdict"]].split(".")[0] + "."
            lead_a, lead_b = ("b", "a") if d["naive_leader"] == "B" else ("a", "b")
            vb += ["", "> **Caught a fake winner.** %s looked ahead, {{fact:%s%s_events}} %s to {{fact:%s%s_events}} for %s. "
                   "The desk said: %s" % (d["naive_leader"], k, lead_a, m, k, lead_b, "A" if d["naive_leader"] == "B" else "B", said)]
            cg = d.get("aa_chance_of_gap")
            gap = abs(d["primary"]["B"][0] - d["primary"]["A"][0])
            if not cg and gap > 0:
                cg = {"p": simulate.chance_of_gap(spec["baseline_rate"], d["primary"]["A"][1], gap,
                                                  seed=simulate.hash_seed(spec["seed"], "gap", d["checkpoint"] - 1)),
                      "source": "simulate.chance_of_gap: A/A at the bet's baseline and this checkpoint's size"}
            if cg:
                F[k + "gap_p"] = fact(cg["p"], pct(cg["p"]), cg["source"] + " (seeded, SIMULATED)")
                vb.append("> A lead this big or bigger happens by chance in {{fact:%sgap_p}} of identical tests with no "
                          "true difference (`SIMULATED`)." % k)
            bucket = nearest_validation_bucket(epa)
            if bucket:
                F[k + "val_events"] = fact(bucket["events_per_arm_median"], "%.0f" % bucket["events_per_arm_median"],
                                           "validation/final/results.json (median clicks per arm)")
                F[k + "val_one_in"] = fact(bucket["naive_wrong"], "1 in %d" % one_in(bucket["naive_wrong"]),
                                           "validation/final/results.json naive_wrong, as betdesk.one_in(x)")
                rel = (", where naive error is lower" if epa > bucket["events_per_arm_median"] * 1.25 else
                       ", where naive error is higher" if epa < bucket["events_per_arm_median"] * 0.75 else "")
                vb.append("> For comparison, on real archive tests with about {{fact:%sval_events}} clicks per version, picking "
                          "the leader was wrong about {{fact:%sval_one_in}}. This look had about {{fact:%sevents_per_arm}} %s per "
                          "version%s." % (k, k, k, m, rel))
            else:
                vb.append("> Archive validation: not run yet.")
            demo = spec.get("demo", {})
            if demo.get("seed_chosen") and not d["final"]:
                F[k + "seeds_tried"] = fact(demo["seeds_tried"], str(demo["seeds_tried"]), "bet.json demo.seeds_tried")
                F[k + "crit_rel"] = fact(demo["criterion_min_relative_lead"], pct(demo["criterion_min_relative_lead"]),
                                         "bet.json demo.criterion_min_relative_lead (pre-declared in demo/choose_seed.py)")
                F[k + "crit_p"] = fact(demo["aa_p_lead_at_least_criterion"], pct(demo["aa_p_lead_at_least_criterion"], 1),
                                       "demo/choose_seed.py aa_probability (SIMULATED, %d runs)" % demo["aa_runs"])
                vb.append("> **Scripted demo:** the outcome seed was chosen from {{fact:%sseeds_tried}} tried so that B led by "
                          "at least {{fact:%scrit_rel}} at this look. With no true difference, a B lead that big happens "
                          "{{fact:%scrit_p}} of the time at this size (`SIMULATED`)." % (k, k, k))
        vblocks += vb
    # market changes
    findings = active_findings(led)
    prev = led.one("SELECT findings FROM memos WHERE memo_date < ? ORDER BY memo_date DESC LIMIT 1", (memo_date,))
    prev_f = json.loads(prev["findings"]) if prev else None
    L += ["", "## What changed in the market"]
    if prev_f is None:
        F["n_findings"] = fact(len(findings), str(len(findings)), "P1 MEMORY.md active findings")
        L.append("First memo: {{fact:n_findings}} active `P1` findings recorded as the starting point.")
        new_evidence = sorted(findings)
    else:
        new_evidence = [f for f in findings if f not in prev_f or prev_f[f] != findings[f]["line"]]
        if not new_evidence:
            L.append("No new market evidence this week.")
        for f in new_evidence:
            L.append("- `%s`: %s" % (f, spec_text(findings[f]["line"])))
    if prose.get("market_summary"):
        if not new_evidence:
            raise Invalid(["market_summary: not allowed in a week with no new market evidence (CP4b)"])
        probs = guard_prose("market_summary", prose["market_summary"], {k for k in {"n_findings"} if k in F}, no_dir)
        if probs:
            raise Invalid(probs)
        L.append("")
        L.append(prose["market_summary"])
    L += ["", "## Last bet's result"]
    L += vblocks if vblocks else ["", "No checkpoint result or verdict this week."]
    # beliefs: statements are always canonical (beliefs/vN.json), rendered by code
    L += ["", "## What we believe now", "", "| Belief | Scope | Status | Changed |", "|---|---|---|---|"]
    changed_ids = set()
    for r in changed:
        changed_ids |= {m for m in re.findall(r"^([A-Za-z0-9-]+):", r["reason"] or "")}
    proposed_ids = {json.loads(r["body"])["belief_id"] for r in led.q("SELECT body FROM belief_proposals WHERE status='proposed'")}
    order = sorted(beliefs["beliefs"], key=lambda b: (b["id"] not in changed_ids and b["id"] not in proposed_ids, b["id"]))
    for b in order:
        sc = b["scope"]
        L.append("| %s | %s | **%s**%s | %s |" % (
            spec_text(b["statement"]), spec_text("%s · %s · %s" % (sc["segment"], sc["channel"], sc["period"])),
            b["status"], " (SIMULATED evidence)" if any(e.get("simulated") for e in b["experimental_evidence"]) else "",
            "this week" if b["id"] in changed_ids else ("change proposed" if b["id"] in proposed_ids else "—")))
    pending = led.q("SELECT * FROM belief_proposals WHERE status='proposed' ORDER BY created_at")
    for i, r in enumerate(pending):
        prop = json.loads(r["body"])
        L += ["", "**Belief change proposed (needs your approval):** `%s` from **%s** to **%s**, from the verdict on `%s`%s." % (
                  prop["belief_id"], prop["from_status"], prop["to_status"], prop["bet_id"],
                  " (`SIMULATED`)" if prop.get("simulated") else ""),
              "- Approve: `betdesk.py --target %s belief-apply proposals/belief-%s.json --approve %s`" % (led.target, r["sha"][:16], r["sha"])]
    # bets for approval
    L += ["", "## This week's bet (needs your approval)"]
    if not ready:
        L.append("No bet drafted this week.")
    for i, b in enumerate(ready):
        spec, sha, _ = load_bet(led, b["bet_id"])
        rep = json.loads((bet_dir(led, b["bet_id"]) / "decidability.json").read_text(encoding="utf-8"))
        k = "b%d_" % i
        F[k + "p_answer"] = fact(rep["p_answer"], pct(rep["p_answer"]), "simulate.decidability (seeded, SIMULATED)")
        F[k + "weeks"] = fact(rep["planned_weeks"], str(rep["planned_weeks"]), "simulate.decidability")
        F[k + "baseline"] = fact(spec["baseline_rate"], pct(spec["baseline_rate"], 1), "bet.json")
        F[k + "classic_n"] = fact(rep["classic_n_per_arm"], "{:,}".format(rep["classic_n_per_arm"]), "stats.sample_size_two_prop")
        assumed = " (**ASSUMED**)" if spec["baseline_source"] == "assumed" else " (history)"
        L += ["", "**%s**" % spec_text(spec["hypothesis"]),
              belief_link(beliefs, spec),
              "- Evidence: %s" % ", ".join("`%s` (`P1`)" % e for e in spec["evidence"]),
              "- A (control): %s" % copy_text(spec["variants"]["A"].get("subject", "") + " / " + spec["variants"]["A"].get("body", "")),
              "- B (challenger): %s" % copy_text(spec["variants"]["B"].get("subject", "") + " / " + spec["variants"]["B"].get("body", ""))]
        if rep["decidable"]:
            L += ["- Chance this test gives an answer: {{fact:%sp_answer}} (`SIMULATED` estimate) · weeks needed: "
                  "{{fact:%sweeks}} · baseline {{fact:%sbaseline}}%s" % (k, k, k, assumed),
                  "- Locked rule: switch only if the chance B is better is at least {{fact:rule_p_switch}}, and every guardrail passes.",
                  "- Approve: `betdesk.py --target %s approve --bet %s --hash %s`" % (led.target, spec["bet_id"], sha)]
        else:
            fixes = rep.get("suggestions", [])
            L += ["- **Refused: undecidable.** Chance of an answer only {{fact:%sp_answer}} in the time and volume available "
                  "(`SIMULATED` estimate)." % k]
            for j, fx in enumerate(fixes[:3]):
                kk = "%sfix%d_" % (k, j)
                if fx["fix"] == "bolder_variant":
                    F[kk + "mde"] = fact(fx["mde_relative"], pct(fx["mde_relative"]), "simulate.suggest_fixes")
                    L.append("- Fix: a bolder variant. Only a lift of {{fact:%smde}} or more is detectable in time." % kk)
                elif fx["fix"] == "higher_volume_metric":
                    F[kk + "p"] = fact(fx["p_answer"], pct(fx["p_answer"]), "simulate.suggest_fixes")
                    L.append("- Fix: measure replies instead (chance of an answer {{fact:%sp}}). Caveat: replies are not meetings." % kk)
                elif fx["fix"] == "longer_window":
                    F[kk + "w"] = fact(fx["weeks_needed_classic"], str(fx["weeks_needed_classic"]), "stats.sample_size_two_prop")
                    L.append("- Fix: run longer, about {{fact:%sw}} weeks at this volume." % kk)
    # how we know
    L += ["", "<details><summary>How we know</summary>", "",
          "- **Statistics:** `Beta(1,1)` prior per arm; the chance B is better is computed in closed form; expected loss in closed form.",
          "- **Rule calibration:** with two looks, the false-switch rate under no true difference is {{fact:aa_false_switch}} and the "
          "false-stop rate is {{fact:aa_false_stop}} (`SIMULATED`, validation/calibration.json)."]
    for i, r in enumerate(new_verdicts):
        k = "v%d_" % i
        L.append("- **Integrity (verdict %s):** SRM p {{fact:%ssrm_p}} · contamination {{fact:%scontam}} · duplicates "
                 "{{fact:%sdups}} · unknown IDs {{fact:%sunknown}} · {{fact:cri_level}} interval of B minus A: {{fact:%scri_low}} to {{fact:%scri_high}}"
                 % (spec_text(json.loads(r["detail"])["bet_id"]), k, k, k, k, k, k))
    if F["validation_status"]["value"]:
        L += ["- **Archive validation (real data):** on real A/B tests at startup-sized samples (about {{fact:val_e}} clicks "
              "per version), picking the leader crowned the wrong winner about {{fact:val_naive_one_in}}. The desk's verdicts "
              "were wrong about {{fact:val_desk_one_in}}, because it says \"not yet\" instead of guessing, and it refuses tests "
              "too small to answer before you run them. On tests with no clear winner, the leader rule always names one. "
              "(Upworthy archive, US consumer media `2013–15`; frozen run, see validation/VALIDATION.md.)"]
    else:
        L += ["- **Archive validation:** {{fact:validation_status}}."]
    L += ["- **AI hunch:** ranking hint only (measured about {{fact:hunch_acc}} on consumer headlines); never used in a verdict.",
          "- **Run cost:** {{fact:tokens}} model tokens ≈ {{fact:api_equiv_usd}} API-equivalent (no charge: Claude Code subagents).",
          "- **Honest limits:** %s; the archive is US consumer media from `2013–15`; no live test; one reviewer." % (
              {"SIMULATED": "outcomes are SIMULATED", "real": "outcomes are from real sends",
               "none": "no outcomes yet"}[F["outcomes"]["text"]]),
          "</details>"]
    if a.context:
        # what the memo-writer subagent is given (CP4b): one slot, and only in a week with new market evidence
        return {"memo_date": memo_date,
                "slots": ({"market_summary": {"max_chars": PROSE_SLOTS["market_summary"],
                                              "allowed_facts": [k for k in ["n_findings"] if k in F],
                                              "scope": "summarise ONLY the new market evidence listed; nothing about tests or beliefs"}}
                          if new_evidence else {}),
                "new_market_evidence": {f: findings[f]["line"] for f in new_evidence},
                "note": "" if new_evidence else "no new market evidence: no model prose this week"}
    md = "\n".join(L) + "\n"
    stray = template_digits(md)
    if stray:
        raise Invalid(["number guard: digits in the memo template outside facts: %s" % stray[:3]])
    md_final = unmark(resolve(md, F))
    facts_json = {k: v for k, v in sorted(F.items())}
    write(out_dir / "facts.json", dump(facts_json))
    write(out_dir / "MEMO.md", md_final)
    write(out_dir / "memo.html", md_to_html(md_final, "%s growth desk %s" % (led.target, memo_date)))
    led.db.execute("INSERT INTO memos(memo_date, facts_sha, memo_sha, findings, beliefs_version, created_at, verdict_rowid, "
                   "decid_rowid) VALUES(?,?,?,?,?,?,?,?)",
                   (memo_date, sha_file(out_dir / "facts.json"), sha_file(out_dir / "MEMO.md"),
                    canon({f: findings[f]["line"] for f in findings}), beliefs["_version"], now(),
                    led.one("SELECT COALESCE(MAX(rowid), 0) m FROM verdicts")["m"],
                    led.one("SELECT COALESCE(MAX(rowid), 0) m FROM decidability")["m"]))
    led.audit("memo", {"date": memo_date})
    return {"ok": True, "memo": str(out_dir / "MEMO.md"), "html": str(out_dir / "memo.html"), "facts": len(F)}


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("--p1-memory", required=True); s.add_argument("--beliefs", required=True)
    s.add_argument("--claims"); s.add_argument("--banned")
    s = sub.add_parser("bet-new"); s.add_argument("file")
    s = sub.add_parser("decidability"); s.add_argument("--bet", required=True); s.add_argument("--runs", type=int, default=2000)
    s = sub.add_parser("approve"); s.add_argument("--bet", required=True); s.add_argument("--hash", required=True); s.add_argument("--override")
    s = sub.add_parser("assign"); s.add_argument("--bet", required=True); s.add_argument("--contacts", required=True)
    s = sub.add_parser("import"); s.add_argument("--bet", required=True); s.add_argument("file")
    s.add_argument("--mapping", default="generic"); s.add_argument("--aggregate", action="store_true")
    s = sub.add_parser("status"); s.add_argument("--bet", required=True)
    s = sub.add_parser("judge"); s.add_argument("--bet", required=True)
    s = sub.add_parser("belief-propose"); s.add_argument("--from-verdict", required=True); s.add_argument("--status")
    s.add_argument("--scope", help="JSON scope; must equal the bet's scope")
    s = sub.add_parser("belief-apply"); s.add_argument("proposal"); s.add_argument("--approve", required=True)
    sub.add_parser("beliefs-replay"); sub.add_parser("beliefs")
    s = sub.add_parser("reject"); s.add_argument("--bet", required=True); s.add_argument("--reason", required=True); s.add_argument("--note")
    sub.add_parser("propose-rules")
    s = sub.add_parser("apply-rule"); s.add_argument("proposal"); s.add_argument("--approve", required=True)
    s = sub.add_parser("memo"); s.add_argument("--date", required=True); s.add_argument("--prose")
    s.add_argument("--context", action="store_true", help="print what the memo writer may use; writes nothing")
    s = sub.add_parser("cost"); s.add_argument("--step", required=True); s.add_argument("--model", required=True)
    s.add_argument("--tokens", type=int, required=True); s.add_argument("--overhead-tokens", type=int, default=0)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "init":
            out = cmd_init(a)
        else:
            led = Ledger(a.target)
            fn = {"bet-new": cmd_bet_new, "decidability": cmd_decidability, "approve": cmd_approve, "assign": cmd_assign,
                  "import": cmd_import, "status": cmd_status, "judge": cmd_judge, "belief-propose": cmd_belief_propose,
                  "belief-apply": cmd_belief_apply, "beliefs-replay": cmd_beliefs_replay, "beliefs": cmd_beliefs,
                  "reject": cmd_reject, "propose-rules": cmd_propose_rules, "apply-rule": cmd_apply_rule, "memo": cmd_memo,
                  "cost": cmd_cost}[a.cmd]
            out = fn(led, a)
    except Invalid as e:
        print(json.dumps({"ok": False, "problems": e.problems}, indent=2, ensure_ascii=False))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
