#!/usr/bin/env python3
"""Signal-to-Pipeline Desk: the gate, scorer and weekly memory.

Python standard library only. No network and no model calls. Claude Code collects
search rows and page snapshots and extracts fields; this tool decides what may be
stored, scores every account the same way every time, and renders the weekly desk:

  * candidate rows are schema-checked (no personal-data fields), domains normalised,
    job-board/press hosts blocked, title false positives dropped with a reason code
  * every quote is checked verbatim against a saved snapshot (>=5 words, negation trap,
    never from a "similar jobs" sidebar), and one quote never counts twice
  * scores are fit (0-40) + decayed signals (0-60), Decimal ROUND_HALF_UP, deterministic
  * the skeptic's verdicts are binding; angles must come from the target's brief
  * CRM writes are a hashed diff that applies only with the matching hash (LocalCRM)
  * human labels -> rule proposals -> new rule version + replay with flip report

Pieces copied from Project 1 (projects/01-customer-intelligence-by-claude/tools/ci.py)
are marked "from ci.py" with what changed. Project 1 itself is not modified.
"""
import argparse
import copy
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crm as crmlib  # noqa: E402

PROJECT = Path(__file__).resolve().parent.parent
SIGNAL_TYPES = ("hiring_outbound", "sales_leader_hiring", "funding")
FIT_RULES = ("b2b_seller", "outbound_motion", "size_small", "size_mid", "multichannel_need",
             "uses_outbound_tooling", "outbound_agency")
LEARNED_FIT_RULES = ("size_large",)   # can only be added through propose-rules / apply-rule
ENTERPRISE_CUSTOMER_RX = re.compile(r"\b(Fortune\s*(100|500|1000)|top 100|Global 2000|FTSE 100|DAX 40|CAC 40)\b", re.I)
# "100+ colleagues", "over 260", "more than 50": a lower bound only. It cannot place a company inside a bounded bracket
# (size_small 1-50, size_mid 51-200); found by the cheaper-extractor trial at CP5 (two real pages, names withheld).
OPEN_COUNT_RX = re.compile(r"(\d[\d.,]*\s*\+|\b(over|more than|at least|upwards of|plus de|mehr als|más de)\s+\d[\d.,]*)", re.I)
BOUNDED_COUNT_RX = re.compile(r"\d[\d.,]*(?!\s*\+)\b")


def bounded_headcount(quote):
    """True when the quote states a headcount that is not just a lower bound."""
    q = OPEN_COUNT_RX.sub(" ", quote or "")
    return bool(BOUNDED_COUNT_RX.search(q))


SHARED_QUOTE_PAIR = frozenset({"outbound_motion", "multichannel_need"})
CLASS_CODES = ("staffing_on_behalf", "competitor_or_adjacent_vendor", "probable_existing_customer", "mentions_lemlist",
               "size_statement")
SKEPTIC_CODES = ("skeptic_not_in_snapshot", "skeptic_wrong_company", "skeptic_repost", "skeptic_stale",
                 "skeptic_competitor_or_vendor", "skeptic_existing_customer", "skeptic_staffing_on_behalf",
                 "skeptic_not_a_sales_role")
EXCLUSION_CODES = ("self", "competitor_or_adjacent_vendor", "known_public_customer", "staffing_on_behalf",
                   "too_large", "not_b2b")
LABEL_REASONS = {"keep": ("good_fit", "right_timing", "agency_fit", "other"),
                 "reject": ("weak_fit", "not_b2b", "too_large", "no_outbound_motion", "staffing_on_behalf",
                            "competitor_or_adjacent_vendor", "known_public_customer", "wrong_company",
                            "stale_or_evergreen", "duplicate", "not_a_sales_role", "repost", "other")}
# Only these reject reasons question the SIGNAL itself; size/fit rejects never lower a signal's weight (CP4 review fix 4).
SIGNAL_REJECT_REASONS = frozenset({"stale_or_evergreen", "wrong_company", "duplicate", "not_a_sales_role", "repost"})
SKEPTIC_SIGNAL_CODES = frozenset({"skeptic_not_in_snapshot", "skeptic_wrong_company", "skeptic_repost", "skeptic_stale",
                                  "skeptic_not_a_sales_role"})
# Employer ATS pages whose header links the employer's own site (wordmark / logo / "Back to ... Job Listings").
ATS_VERIFY_HOSTS = frozenset({"ashbyhq.com", "greenhouse.io", "lever.co", "workable.com"})
PERSONAL_KEYS = {"person", "person_name", "first_name", "last_name", "full_name", "contact", "contact_name",
                 "email", "contact_email", "phone", "mobile", "linkedin", "linkedin_url", "profile_url",
                 "twitter", "address", "hiring_manager", "recruiter", "ceo", "founder"}
ROW_KEYS = {"type", "title", "company", "domain", "domain_source", "country", "location", "source_url",
            "fetch_tool", "fetched_at", "posted_at", "board_status", "source", "remote", "stage", "query", "note"}
DOMAIN_SOURCES = ("board", "provider", "company_page", "inferred_slug", "search")
UNVERIFIED_SOURCES = ("inferred_slug", "search")
# Payroll / HR-suite applicant-tracking hosts: an aggregator row that links here names the ATS vendor, never the employer
# (CP4 review fix 6: run 2026-11-17 mapped one employer's job to adp.com and another's to ultipro.com). Code-level, not a rule.
PAYROLL_ATS_HOSTS = frozenset({"adp.com", "ultipro.com", "paylocity.com", "paycom.com", "paycomonline.net", "paycor.com",
                               "dayforcehcm.com", "ceridian.com", "ukg.com", "workforcenow.adp.com"})
MIN_QUOTE_WORDS = 5
Q1 = Decimal("0.1")

# ---------------------------------------------------------------- helpers (from ci.py)
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


_PUNCT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})


def norm(text):
    """from ci.py, unchanged: matching tolerates whitespace and typographic quote/dash differences only."""
    return " ".join(text.translate(_PUNCT).split())


def words(text):
    """from ci.py, CHANGED: Unicode letters (ci.py used [a-z0-9']), so 'não' and 'jamás' stay whole words."""
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.lower())


def write(path, text):
    """from ci.py, unchanged: atomic write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def connect(path):
    """from ci.py, unchanged: TRUNCATE journaling never deletes files, so the ledger also works on
    synced or mounted folders where deleting the journal fails ('disk I/O error')."""
    db = sqlite3.connect(str(path), isolation_level=None)
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("PRAGMA journal_mode=TRUNCATE")
    db.row_factory = sqlite3.Row
    return db


class Invalid(ValueError):
    """from ci.py, unchanged."""
    def __init__(self, problems):
        self.problems = problems if isinstance(problems, list) else [problems]
        super().__init__("; ".join(self.problems))


# from ci.py, CHANGED: negators extended for Spanish, French, German and Portuguese job posts (CP1 review).
NEGATORS = {"not", "no", "never", "without", "hardly", "barely", "neither", "nor", "cannot",
            "nunca", "sin", "ni", "jamás", "tampoco",
            "pas", "jamais", "sans", "aucun", "aucune",
            "nicht", "kein", "keine", "keinen", "keinem", "nie", "niemals", "ohne",
            "não", "nao", "nem", "sem"}


LINE = "\u2063"  # invisible separator: marks line breaks inside normalised text


def quote_problems(quote, text, label):
    """from ci.py quote_problems, CHANGED: returns problems only; no exact-source shortcut; quotes may still
    span lines, but the one-word look-AHEAD for a negator stops at a sentence end (. ! ? ; :) or a line
    break (CP2 review fix 1), so a list item followed by 'No somos...' on the next line is not a trap."""
    q = norm(quote)
    src = norm(text.replace("\n", " %s " % LINE))
    if len(q.split()) < MIN_QUOTE_WORDS:
        return ["%s: quote '%s' is too short; quote at least %d words." % (label, q, MIN_QUOTE_WORDS)]
    pattern = (r"(?: %s)* " % LINE).join(re.escape(w) for w in q.split(" "))
    matches = list(re.finditer(pattern, src))
    if not matches:
        return ["%s: quote not found verbatim in the snapshot: '%s'" % (label, q[:80])]
    flips = []
    for m in matches:
        clause = re.split(r"[.!?;:,()%s]" % LINE, src[:m.start()])[-1]
        before = words(clause)[-3:]
        after = [] if re.search(r"[.!?;:]\W*$", q) else words(re.split(r"[.!?;:%s]" % LINE, src[m.end():])[0])[:1]
        flips = [w for w in before + after if w in NEGATORS or w.endswith("n't")]
        if not flips:
            return []
    return ["%s: quote sits next to '%s', which may reverse its meaning; include that word in the quote." % (label, flips[0])]


# ---------------------------------------------------------------- new helpers
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONEISH_RE = re.compile(r"\+?\(?\d[\d\s().-]{7,}\d")
SIDEBAR_RE = re.compile(r"^\W*(similar jobs|related jobs|related pages|more jobs like this|other jobs|"
                        r"jobs you may like|you may also like|recommended jobs|see more jobs)", re.I | re.M)


def personal_data_problems(text, label):
    problems = []
    if EMAIL_RE.search(text or ""):
        problems.append("%s: contains an email address; no personal contact details are stored." % label)
    for m in PHONEISH_RE.finditer(text or ""):
        if sum(c.isdigit() for c in m.group()) >= 9:
            problems.append("%s: contains what looks like a phone number; no personal contact details are stored." % label)
            break
    return problems


def quotable(text):
    """The part of a snapshot a quote may come from: everything before a 'similar jobs' style sidebar."""
    m = SIDEBAR_RE.search(text)
    return text[:m.start()] if m else text


def r1(value):
    """Deterministic rounding to 0.1: Decimal, ROUND_HALF_UP (never Python's banker's round())."""
    if isinstance(value, float):
        value = Decimal(repr(value))
    return Decimal(value).quantize(Q1, rounding=ROUND_HALF_UP)


TWO_LEVEL_SUFFIXES = {"co.uk", "org.uk", "ac.uk", "com.au", "net.au", "co.nz", "co.in", "co.jp", "com.br",
                      "com.mx", "com.ar", "co.th", "co.za", "com.sg", "com.tr", "co.il", "com.cn", "com.co"}


def registrable(value):
    """Normalise a URL or host to its registrable domain: strip scheme, www., port, path, query,
    tracking parameters and subdomains (careers.acme.com -> acme.com; shop.lunio.co.th -> lunio.co.th)."""
    if not value:
        return None
    value = value.strip().lower()
    host = urlsplit(value).hostname if "://" in value else re.split(r"[/?#]", value)[0]
    host = (host or "").split(":")[0].strip(".")
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2 or not all(re.fullmatch(r"[a-z0-9-]+", p) for p in parts):
        return None
    if ".".join(parts[-2:]) in TWO_LEVEL_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


TITLE_FALSE_POSITIVES = (
    ("radio_or_telecom_sdr", re.compile(r"\b(dsp|rf|fpga|firmware|software[- ]defined radio)\b", re.I)),
    ("place_name", re.compile(r"\bhilton head\b", re.I)),
    ("enablement_or_trainer", re.compile(r"\b(enablement|trainer|training)\b", re.I)),
    ("sales_operations", re.compile(r"\b(sales operations|revenue operations|revops)\b", re.I)),
    ("retail_store_sales", re.compile(r"\b(sales advisor|store (associate|manager|assistant)|retail associate|in-store)\b", re.I)),
)
INBOUND_ONLY = re.compile(r"\binbound\b", re.I)
OUTBOUND_WORD = re.compile(r"\boutbound\b", re.I)
TYPE_TITLE = {
    "hiring_outbound": re.compile(r"\b(sdr|bdr|sales development|business development rep(resentative)?|"
                                  r"outbound|lead generation|appointment setter)\b", re.I),
    "sales_leader_hiring": re.compile(r"\b(head of sales|vp,? (of )?sales|vice president,? (of )?sales|"
                                      r"sales director|director of sales|founding (ae|account executive)|"
                                      r"first sales hire|head of growth|chief revenue officer)\b", re.I),
}


def classify_title(title, hint, rules=None):
    """Returns (signal_type, None) or (None, false_positive_subcode). Patterns come from rules['titles'] when present."""
    fps, inbound_rule, type_title = title_config(rules)
    for code, rx in fps:
        if rx.search(title):
            return None, code
    if inbound_rule and INBOUND_ONLY.search(title) and not OUTBOUND_WORD.search(title):
        return None, "inbound_only_role"
    order = [hint] + [t for t in type_title if t != hint] if hint in type_title else list(type_title)
    for t in order:
        if type_title[t].search(title):
            return t, None
    return None, "not_a_target_role"


def role_family(title):
    t = re.sub(r"\(.*?\)", " ", (title or "").lower())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())


# ---- Target profiles (CP1b). Every knob below is OPTIONAL in a rules file; absent, behaviour is exactly the lemlist v6
# behaviour (guarded byte-for-byte by tests/test_golden.py). A "custom profile" is a rules file with signals.scored_types.
DEFAULT_KINDS = {"hiring_outbound": "primary", "sales_leader_hiring": "leader", "funding": "funding"}
DEFAULT_LABELS = {"hiring_outbound": "Hiring", "sales_leader_hiring": "Hiring a sales leader", "funding": "Raised"}
SIGNAL_KINDS = ("primary", "leader", "funding")


def leader_min(th):
    """The fit a leader-kind signal needs. Classic: min_fit_for_sales_leader_hiring. A custom profile may name it
    min_fit_for_leader_signal instead (CP1c: a non-sales target has no 'sales leader')."""
    return th["min_fit_for_leader_signal"] if "min_fit_for_leader_signal" in th else th["min_fit_for_sales_leader_hiring"]


def custom_profile(rules):
    return bool(rules and rules.get("signals", {}).get("scored_types"))


def signal_types(rules):
    return tuple(rules["signals"]["scored_types"]) if custom_profile(rules) else SIGNAL_TYPES


def kind_of(rules, t):
    spec = rules["signals"]["types"].get(t, {}) if rules else {}
    return spec.get("kind") or DEFAULT_KINDS.get(t)


def signal_label(t):
    return DEFAULT_LABELS.get(t) or t.replace("_", " ").capitalize()


def fit_rule_ids(rules):
    if not custom_profile(rules):
        return FIT_RULES
    return tuple(r["id"] for r in rules["fit"]["rules"]) + tuple(x["id"] for x in rules["fit"].get("penalties", []))


def class_codes(rules):
    if not rules or not custom_profile(rules):
        return CLASS_CODES   # classes.* belong to custom profiles only (CP14 fix 1)
    c = rules.get("classes", {})
    return CLASS_CODES + tuple(c.get("codes", [])) + tuple(c.get("drop", {}))


def skeptic_codes(rules):
    extra = [c for c in (rules or {}).get("skeptic_reason_codes", []) if c not in SKEPTIC_CODES]
    return SKEPTIC_CODES + tuple(extra)


_TITLE_CACHE = {}


def title_config(rules):
    """(false_positives, inbound_rule, type_patterns) from rules['titles'], or the lemlist defaults."""
    tc = (rules or {}).get("titles") if custom_profile(rules) else None   # classic profile: lemlist defaults (CP14 fix 1)
    if not tc:
        return TITLE_FALSE_POSITIVES, True, TYPE_TITLE
    key = json.dumps(tc, sort_keys=True)
    if key not in _TITLE_CACHE:
        fps = tuple((code, re.compile(rx, re.I)) for code, rx in tc.get("false_positives", []))
        types = {t: re.compile(rx, re.I) for t, rx in tc["types"].items()}
        _TITLE_CACHE[key] = (fps, bool(tc.get("inbound_only_rule")), types)
    return _TITLE_CACHE[key]


def stage_key(stage):
    return re.sub(r"[\s-]+", "_", (stage or "").strip().lower()) or None


_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?\s*(Z|[+-]\d{2}:?\d{2})?)?$")


def parse_posted(posted_at, fetched_at):
    """Returns (posted_date ISO or None, precision: exact|date|approximate|unknown)."""
    s = (posted_at or "").strip()
    if not s:
        return None, "unknown"
    fetched = parse_posted(fetched_at, None)[0] if fetched_at else None
    m = re.fullmatch(r"(\d+)\+?\s+days?\s+ago", s, re.I)
    if m or s.lower() in ("today", "just posted"):
        if not fetched:
            return None, "unknown"
        n = int(m.group(1)) if m else 0
        return (date.fromisoformat(fetched) - timedelta(days=n + 1)).isoformat(), "approximate"
    m = _ISO.match(s)
    if not m:
        return None, "unknown"
    y, mo, d, hh, mi, ss, tz = m.groups()
    if hh is None:
        return date(int(y), int(mo), int(d)).isoformat(), "date"
    dt = datetime(int(y), int(mo), int(d), int(hh), int(mi), int(ss or 0))
    if tz and tz != "Z":
        sign = 1 if tz[0] == "+" else -1
        tz = tz[1:].replace(":", "")
        dt -= sign * timedelta(hours=int(tz[:2]), minutes=int(tz[2:]))
    return dt.date().isoformat(), "exact"


# ---------------------------------------------------------------- ledger
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, run_date TEXT NOT NULL, fixture INTEGER NOT NULL,
  rule_version INTEGER, credits_json TEXT NOT NULL DEFAULT '[]', stopped_at_guard INTEGER NOT NULL DEFAULT 0,
  scrape_budget INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS accounts(domain TEXT PRIMARY KEY, name TEXT, domain_source TEXT, country TEXT, first_run TEXT);
CREATE TABLE IF NOT EXISTS aliases(alias TEXT PRIMARY KEY, domain TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS signals(id TEXT PRIMARY KEY, run_id TEXT, domain TEXT, type TEXT, title TEXT,
  role_family TEXT, source_url TEXT UNIQUE, fetch_tool TEXT, fetched_at TEXT, posted_at TEXT, posted_date TEXT,
  date_precision TEXT, board_status TEXT, stage TEXT, quote TEXT, tools_quote TEXT, tools TEXT, snapshot TEXT);
CREATE TABLE IF NOT EXISTS candidate_drops(run_id TEXT, name TEXT, domain TEXT, title TEXT, reason_code TEXT,
  detail TEXT, source_url TEXT);
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, run_id TEXT, domain TEXT, kind TEXT, code TEXT,
  quote TEXT, snapshot TEXT, source_url TEXT);
CREATE TABLE IF NOT EXISTS evaluations(run_id TEXT, domain TEXT, snapshot TEXT, PRIMARY KEY(run_id, domain, snapshot));
CREATE TABLE IF NOT EXISTS prerank(run_id TEXT, domain TEXT, pre_score TEXT, selected INTEGER, PRIMARY KEY(run_id, domain));
CREATE TABLE IF NOT EXISTS scores(run_id TEXT, domain TEXT, rule_version INTEGER, fit TEXT, signal TEXT, total TEXT,
  status TEXT, reason_code TEXT, rank INTEGER, freshest TEXT, breakdown TEXT, PRIMARY KEY(run_id, domain));
CREATE TABLE IF NOT EXISTS skeptic(run_id TEXT, domain TEXT, verdict TEXT, signal_ids TEXT, reason_code TEXT,
  note TEXT, PRIMARY KEY(run_id, domain));
CREATE TABLE IF NOT EXISTS angles(run_id TEXT, domain TEXT, angle_id TEXT, reason TEXT, PRIMARY KEY(run_id, domain));
CREATE TABLE IF NOT EXISTS labels(id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT, label TEXT, reason_code TEXT,
  note TEXT, synthetic INTEGER, run_id TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS rule_versions(version INTEGER PRIMARY KEY, sha256 TEXT, applied_at TEXT, reason TEXT,
  override_reason TEXT);
CREATE TABLE IF NOT EXISTS crm_proposals(diff_hash TEXT PRIMARY KEY, run_id TEXT, diff_json TEXT, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS crm_writes(diff_hash TEXT, domain TEXT, op TEXT, before_json TEXT, after_json TEXT, applied_at TEXT);
CREATE TABLE IF NOT EXISTS domain_checks(domain TEXT PRIMARY KEY, code TEXT, status TEXT, evidence TEXT, checked_at TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, action TEXT, detail TEXT);
"""


def workspace_root():
    return Path(os.environ.get("DESK_WORKSPACE", PROJECT / "workspace"))


def target_dir(target):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", target or ""):
        raise Invalid("Target slug must be lowercase letters, digits and hyphens.")
    return workspace_root() / target


class Ledger:
    def __init__(self, target):
        self.target = target
        self.dir = target_dir(target)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = connect(self.dir / "ledger.sqlite3")
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(evidence)")}
        if "superseded" not in cols:
            self.db.execute("ALTER TABLE evidence ADD COLUMN superseded INTEGER NOT NULL DEFAULT 0")
        if "value" not in cols:
            self.db.execute("ALTER TABLE evidence ADD COLUMN value TEXT")
        if "basis" not in {r[1] for r in self.db.execute("PRAGMA table_info(skeptic)")}:
            self.db.execute("ALTER TABLE skeptic ADD COLUMN basis TEXT")
        if "approved_credits" not in {r[1] for r in self.db.execute("PRAGMA table_info(runs)")}:
            self.db.execute("ALTER TABLE runs ADD COLUMN approved_credits INTEGER")
        self.db.execute("CREATE TABLE IF NOT EXISTS company_reads(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, domain TEXT, "
                        "snapshot TEXT, url TEXT, result TEXT, read_at TEXT)")
        lcols = {r[1] for r in self.db.execute("PRAGMA table_info(labels)")}
        for col in ("reviewer", "source_url", "page_sha256", "concern_theme"):
            if col not in lcols:
                self.db.execute("ALTER TABLE labels ADD COLUMN %s TEXT" % col)
        self.db.execute("CREATE TABLE IF NOT EXISTS review_skips(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, domain TEXT, "
                        "note TEXT, reviewer TEXT, source_url TEXT, page_sha256 TEXT, created_at TEXT)")
        if "restored_from_chat" not in {r[1] for r in self.db.execute("PRAGMA table_info(review_skips)")}:
            self.db.execute("ALTER TABLE review_skips ADD COLUMN restored_from_chat INTEGER NOT NULL DEFAULT 0")
        self.db.execute("CREATE TABLE IF NOT EXISTS domain_corrections(old TEXT PRIMARY KEY, new TEXT NOT NULL, snapshot TEXT, "
                        "how TEXT, corrected_at TEXT)")
        self.crm = crmlib.LocalCRM(self.db)

    def q(self, sql, args=()):
        return self.db.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()

    def audit(self, action, detail):
        self.db.execute("INSERT INTO audit(ts, action, detail) VALUES(?,?,?)", (now(), action, dump(detail)))

    # rules
    def active_version(self):
        row = self.one("SELECT MAX(version) v FROM rule_versions")
        if not row or row["v"] is None:
            raise Invalid("No rules yet: run 'init --rules <ICP.json>' first.")
        return row["v"]

    def rules(self, version=None):
        version = version or self.active_version()
        path = self.dir / "rules" / ("v%d.json" % version)
        text = path.read_text(encoding="utf-8")
        row = self.one("SELECT sha256 FROM rule_versions WHERE version=?", (version,))
        if not row or hashlib.sha256(text.encode()).hexdigest() != row["sha256"]:
            raise Invalid("rules/v%d.json does not match the recorded version; rule files are append-only." % version)
        rules = json.loads(text)
        rules["_version"] = version
        return rules

    def run(self, run_id):
        row = self.one("SELECT * FROM runs WHERE run_id=?", (run_id,))
        if not row:
            raise Invalid("Unknown run %s: start it with run-start." % run_id)
        return row

    def ordered_runs(self):
        """Runs in order: UTC run_date, then creation time, then insertion order (same-day runs keep their order)."""
        return [dict(r) for r in self.q("SELECT rowid AS _n, * FROM runs ORDER BY run_date, created_at, rowid")]

    def previous_run(self, run_id):
        r = self.run(run_id)
        scored = {x["run_id"] for x in self.q("SELECT DISTINCT run_id FROM scores")}
        prior = [x for x in self.runs_before(run_id, ids=False) if x["fixture"] == r["fixture"] and x["run_id"] in scored]
        return self.run(prior[0]["run_id"]) if prior else None

    def runs_upto(self, run_date, created_at=None, run_id=None):
        if run_id is None:
            return [r["run_id"] for r in self.q("SELECT run_id FROM runs WHERE run_date <= ?", (run_date,))]
        out = []
        for x in self.ordered_runs():
            out.append(x["run_id"])
            if x["run_id"] == run_id:
                return out
        return out

    def runs_before(self, run_id, ids=True):
        order = self.ordered_runs()
        i = [x["run_id"] for x in order].index(run_id)
        prior = list(reversed(order[:i]))
        return [x["run_id"] for x in prior] if ids else prior

    def run_dir(self, run_id):
        return self.dir / "runs" / run_id


# ---------------------------------------------------------------- scoring (pure: data + rules -> results)
def contribution(weight, half_life, age, undated, mult):
    """weight x 0.5^(age/half_life) x multipliers, rounded ROUND_HALF_UP to 0.1. Undated: 0.5 x weight, no decay."""
    if undated:
        value = Decimal(str(weight)) * Decimal("0.5") * mult
    else:
        value = Decimal(str(weight)) * Decimal(repr(0.5 ** (age / half_life))) * mult
    return r1(value)


def competitor_tools(rules):
    return [t for t in rules["signals"]["types"]["tool_named"]["tools"] if "lemlist" not in t.lower()]


def known_customer_domains(rules):
    for e in rules["exclusions_before_scoring"]:
        if e["code"] == "known_public_customer":
            return {d["domain"]: d.get("status", "confirmed") for d in e["domains"]}
    return {}


def named_competitor_domains(rules):
    for e in rules["exclusions_before_scoring"]:
        if e["code"] == "competitor_or_adjacent_vendor":
            return set(e.get("named_domains", []))
    return set()


def blocked_hosts(rules):
    return {registrable(h) for h in rules["domains"]["blocked_hosts"]} - {None}


def load_state(led, run_id):
    """Everything scoring needs, read once. Only data from runs dated on/before this run."""
    run = led.run(run_id)
    upto = led.runs_upto(run["run_date"], run_id=run_id)
    marks = ",".join("?" * len(upto))
    st = {"run": dict(run), "accounts": {}, "signals": {}, "evidence": {}, "evaluated": set(),
          "skeptic": {}, "prerank": {}, "first_fetch": {},
          "checks": {c["domain"]: c["status"] for c in led.q("SELECT * FROM domain_checks")}}
    for a in led.q("SELECT * FROM accounts WHERE first_run IN (%s)" % marks, upto):
        st["accounts"][a["domain"]] = dict(a)
    for s in led.q("SELECT * FROM signals WHERE run_id IN (%s) ORDER BY id" % marks, upto):
        st["signals"].setdefault(s["domain"], []).append(dict(s))
        key = (s["domain"], s["type"], s["role_family"])
        f = (s["fetched_at"] or "")[:10]
        if f and (key not in st["first_fetch"] or f < st["first_fetch"][key]):
            st["first_fetch"][key] = f
    for e in led.q("SELECT * FROM evidence WHERE superseded=0 AND run_id IN (%s) ORDER BY id" % marks, upto):
        st["evidence"].setdefault(e["domain"], []).append(dict(e))
    for e in led.q("SELECT domain FROM evaluations WHERE run_id IN (%s)" % marks, upto):
        st["evaluated"].add(e["domain"])
    for k in led.q("SELECT * FROM skeptic WHERE run_id=?", (run_id,)):
        st["skeptic"][k["domain"]] = dict(k)
    for d in st["accounts"]:
        if d in st["skeptic"]:
            continue
        cf = carried_verdict(led, run_id, d)
        if cf:
            st["skeptic"][d] = cf
    for p in led.q("SELECT * FROM prerank WHERE run_id=?", (run_id,)):
        st["prerank"][p["domain"]] = dict(p)
    return st


def snapshot_sha(led, rel):
    if not rel:
        return None
    f = full_page_snapshots(led).get(rel)
    if f:
        return f["cleaned_sha256"]
    path = led.dir / rel
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def posting_basis(led, domain):
    """What a skeptic verdict was made on: each verified posting URL with the sha256 of the cleaned page it was read from."""
    return sorted([s["source_url"], snapshot_sha(led, s["snapshot"])]
                  for s in led.q("SELECT source_url, snapshot FROM signals WHERE domain=? AND quote IS NOT NULL", (domain,)))


def carried_verdict(led, run_id, domain):
    """CP4 review fix 5: an earlier run's verdict carries forward while the same posting URLs are read from pages with the
    same cleaned sha256. Any new posting or changed page means a fresh review."""
    basis = posting_basis(led, domain)
    if not basis:
        return None
    for rid in led.runs_before(run_id):
        k = led.one("SELECT * FROM skeptic WHERE run_id=? AND domain=?", (rid, domain))
        if not k:
            continue
        if k["basis"] and json.loads(k["basis"]) == basis:
            return dict(k, carried_from=rid)
        return None  # the most recent verdict no longer matches: re-review
    return None


def signal_rows(st, domain, rules, run_date, skeptic_downgrade=()):
    """Per-signal state and value before gates. Dedupe: one per (type, role family); a verified posting is kept
    over unverified twins, then the freshest."""
    out, seen = [], set()
    sigs = sorted(st["signals"].get(domain, []),
                  key=lambda s: (s["type"], s["role_family"] or "", not s["quote"], -(date.fromisoformat(s["posted_date"]).toordinal()
                                                                       if s["posted_date"] else 0), s["id"]))
    types, mults = rules["signals"]["types"], rules["signals"]["multipliers"]
    rdate = date.fromisoformat(run_date)
    upgrades = {}
    if custom_profile(rules):
        for e in st["evidence"].get(domain, []):
            if e["kind"] == "class":
                upgrades.setdefault(e["code"], set()).add(e["source_url"])
    for s in sigs:
        stype, upgraded = s["type"], None
        spec0 = types[stype]
        if spec0.get("upgrade_to") and s["source_url"] in upgrades.get(spec0.get("upgrade_class"), set()):
            stype, upgraded = spec0["upgrade_to"], s["type"]
        t = types[stype]
        row = {"id": s["id"], "type": stype, "title": s["title"], "source_url": s["source_url"],
               "posted_date": s["posted_date"], "precision": s["date_precision"], "board_status": s["board_status"],
               "verified": bool(s["quote"]), "quote": s["quote"], "tools": json.loads(s["tools"] or "[]"),
               "value": Decimal("0.0"), "tool_value": Decimal("0.0"), "state": "live", "notes": []}
        if upgraded:
            row["notes"].append("upgraded from %s: the description quotes GTM-engineering work (%s)" % (
                upgraded, spec0["upgrade_class"]))
        key = (stype, s["role_family"])
        if key in seen:
            row["state"] = "duplicate"
            row["notes"].append("same role family already counted (merged)")
            out.append(row)
            continue
        seen.add(key)
        undated = not s["posted_date"]
        age = None if undated else max(0, (rdate - date.fromisoformat(s["posted_date"])).days)
        row["age_days"] = age
        first = st["first_fetch"].get((domain, s["type"], s["role_family"]))
        if not undated and age > 365 and s["board_status"] == "open":
            row["state"] = "stale"
            row["notes"].append("posted %d days ago yet still listed open (evergreen)" % age)
        elif first and (rdate - date.fromisoformat(first)).days > t["max_age_days"]:
            row["state"] = "stale"
            row["notes"].append("same company and role seen since %s, longer than %d days" % (first, t["max_age_days"]))
        elif not undated and age > t["max_age_days"]:
            row["state"] = "expired"
            row["notes"].append("%d days old > max age %d" % (age, t["max_age_days"]))
        mult = Decimal(str(mults["board_status_open"] if s["board_status"] == "open" else mults["board_status_unverified"]))
        if s["id"] in skeptic_downgrade:
            mult *= Decimal(str(mults["skeptic_downgrade"]))
            row["notes"].append("skeptic downgrade x%s" % mults["skeptic_downgrade"])
        row["mult"] = str(mult)
        if undated:
            row["notes"].append("undated: 50% of weight, no decay")
        if s["date_precision"] == "approximate":
            row["notes"].append("approximate date (relative, +1 day)")
        weight = t["weight"]
        if t.get("stage_weight") and custom_profile(rules):
            sk = stage_key(s["stage"] if "stage" in s.keys() else None)
            if sk in t["stage_weight"]:
                weight = t["stage_weight"][sk]
                row["notes"].append("stage %s: weight %s" % (sk, weight))
            else:
                row["notes"].append("stage unknown: default weight %s" % weight)
        if row["state"] == "live":
            row["value"] = contribution(weight, t["half_life_days"], age, undated, mult)
            named = [y.lower() for y in row["tools"]]
            tn = types.get("tool_named")
            if tn is None:
                out.append(row)
                continue
            tiers = tn.get("tiers")
            if tiers:
                hits = [x for x in tiers["smb"] if x.lower() in named]
                ent_hits = [x for x in tiers["enterprise"] if x.lower() in named]
                if ent_hits and s["type"] == "hiring_outbound":
                    row["enterprise_stack"] = ent_hits
                    if hits and tn.get("evidence_strength", {}).get("enterprise_list_zeroes_smb"):
                        row["notes"].append("enterprise_stack: %s named in the same list as %s, so the SMB bonus is 0" % (
                            ", ".join(ent_hits), ", ".join(hits)))
                        row["smb_zeroed"] = hits
                        hits = []
                    else:
                        row["notes"].append("enterprise_stack: %s (0 points)" % ", ".join(ent_hits))
            else:
                hits = [x for x in competitor_tools(rules) if x.lower() in named]
            if s["type"] == "hiring_outbound" and hits:
                factor, strength = tool_strength(tn, s.get("tools_quote") or "")
                row["tool_strength"] = strength
                if factor != 1:
                    row["notes"].append("tools line reads as %s: tool bonus x%s" % (strength, factor))
                row["tool_value"] = contribution(Decimal(str(tn["weight"])) * Decimal(str(factor)), tn["half_life_days"], age, undated, mult)
                row["tool_hits"] = hits
        out.append(row)
    return out


def tool_strength(tn, tools_quote):
    """(factor, label) for a tools line. Rules v4+: full bonus only when the line shows company use ('we use',
    'you'll use', 'our stack'); a candidate-requirement line ('experience with', 'proficient in', 'a plus') gets the
    requirement factor. A line matching neither is treated as a requirement (conservative). Requirement wins ties."""
    es = tn.get("evidence_strength")
    if not es:
        return 1, "company_use (no strength rule in this version)"
    if any(re.search(p, tools_quote, re.I) for p in es["requirement_patterns"]):
        return es["requirement_factor"], "candidate_requirement"
    if any(re.search(p, tools_quote, re.I) for p in es["company_use_patterns"]):
        return 1, "company_use"
    return es["requirement_factor"], "unclear (treated as candidate_requirement)"


def capped(rows, rules, fit, inferred):
    """Gates and caps on live, verified rows. Returns (signal_score, notes)."""
    types, notes = rules["signals"]["types"], []
    th = rules["fit"]["thresholds"]
    stypes = signal_types(rules)
    kinds = {t: kind_of(rules, t) for t in stypes}
    by_type = {t: Decimal("0.0") for t in stypes}
    tool = Decimal("0.0")
    for r in rows:
        if r["state"] != "live":
            continue
        if not r["verified"]:
            r["counted"] = Decimal("0.0")
            r["notes"].append("found, not verified (no quote from a snapshot): not counted")
            continue
        if kinds.get(r["type"]) == "leader" and fit < leader_min(th):
            r["counted"] = Decimal("0.0")
            r["notes"].append("gated: fit %s < %s" % (fit, leader_min(th)))
            continue
        r["counted"] = r["value"]
        by_type[r["type"]] += r["value"]
        tool += r["tool_value"]
    fund = [t for t in stypes if kinds[t] == "funding"]
    other = [t for t in stypes if kinds[t] in ("primary", "leader")]
    if any(by_type[t] for t in fund) and not any(by_type[t] for t in other) \
            and fit < th["min_fit_for_funding_without_other_signal"]:
        notes.append("funding is a bonus only: no live hiring/leader signal and fit < %s" % th["min_fit_for_funding_without_other_signal"])
        for r in rows:
            if kinds.get(r["type"]) == "funding" and r.get("counted"):
                r["counted"] = Decimal("0.0")
        for t in fund:
            by_type[t] = Decimal("0.0")
    total = Decimal("0.0")
    for t in stypes:
        cap = Decimal(str(types[t]["type_cap"]))
        if by_type[t] > cap:
            notes.append("%s capped at %s (was %s)" % (t, cap, by_type[t]))
        total += min(by_type[t], cap)
    if "tool_named" in types:
        tcap = Decimal(str(types["tool_named"]["type_cap"]))
        if tool > tcap:
            notes.append("tool_named capped at %s" % tcap)
        total += min(tool, tcap)
    if total > Decimal(str(rules["signals"]["max_points"])):
        notes.append("signal score capped at %s" % rules["signals"]["max_points"])
        total = Decimal(str(rules["signals"]["max_points"]))
    if inferred and total > Decimal("30"):
        notes.append("domain inferred from a board slug: signal score capped at 30 until verified")
        total = Decimal("30.0")
    return r1(total), notes


def fit_score(st, domain, rules, rows):
    points = {r["id"]: r["points"] for r in rules["fit"]["rules"]}
    points.update({x["id"]: x["points"] for x in rules["fit"].get("penalties", [])})
    tool_posts = {r["source_url"] for r in rows if (r.get("tool_hits") or r.get("enterprise_stack"))
                  and r["state"] == "live" and r["verified"]}
    items, counted = [], {}
    for e in st["evidence"].get(domain, []):
        if e["kind"] != "fit":
            continue
        item = {"rule": e["code"], "points": points[e["code"]], "quote": e["quote"], "source_url": e["source_url"], "counted": False}
        if e["code"] == "uses_outbound_tooling" and e["source_url"] in tool_posts:
            item["note"] = "not counted: same post's tools line is already used by tool_named or enterprise_stack (one line counts once)"
        elif e["code"] in ("size_small", "size_mid") and not bounded_headcount(e["quote"]):
            item["note"] = "not counted: an open-ended count ('N+', 'over N') is a lower bound and cannot place the company in this bracket"
        elif e["code"] in counted:
            item["note"] = "rule already counted"
        else:
            item["counted"] = True
            counted[e["code"]] = points[e["code"]]
        items.append(item)
    if "size_small" in counted and "size_mid" in counted:
        counted.pop("size_mid")
        for i in items:
            if i["rule"] == "size_mid":
                i["counted"], i["note"] = False, "size_small already counted"
    if custom_profile(rules):
        exclusive_and_grouped(rules, counted, items)
    size_rule = next((r for r in rules["fit"]["rules"] if r["id"] == "size_large"), None)
    if size_rule:
        for e in st["evidence"].get(domain, []):
            if e["kind"] != "class" or e["code"] != "size_statement" or "size_large" in counted:
                continue
            v = json.loads(e.get("value") or "{}")
            hit = (v.get("headcount_min") or 0) >= size_rule["min_headcount"] or \
                (size_rule.get("enterprise_customers") and v.get("enterprise_customers"))
            if hit:
                counted["size_large"] = size_rule["points"]
                items.append({"rule": "size_large", "points": size_rule["points"], "quote": e["quote"],
                              "source_url": e["source_url"], "counted": True,
                              "note": "learned rule: page states a large company (%s)" % (
                                  "%d+ staff" % v["headcount_min"] if v.get("headcount_min") else "enterprise-scale customers")})
    fit = max(0, min(sum(counted.values()), rules["fit"]["max_points"]))
    return fit, items


def exclusive_and_grouped(rules, counted, items):
    """Custom profiles: of rules marked exclusive_with each other only the highest counts (ties: the earlier rule);
    of penalties sharing a group only the largest counts. Changes `counted` and marks the items."""
    order = {r["id"]: i for i, r in enumerate(rules["fit"]["rules"] + rules["fit"].get("penalties", []))}
    drop = {}
    for r in rules["fit"]["rules"]:
        if r["id"] not in counted:
            continue
        for o in r.get("exclusive_with", []):
            if o in counted and o not in drop and r["id"] not in drop:
                lose = o if (counted[r["id"]], -order[r["id"]]) > (counted[o], -order[o]) else r["id"]
                win = r["id"] if lose == o else o
                drop[lose] = "not counted: %s already counts (they exclude each other)" % win
    groups = {}
    for x in rules["fit"].get("penalties", []):
        if x["id"] in counted and x.get("group"):
            groups.setdefault(x["group"], []).append(x["id"])
    for g, ids in groups.items():
        keep = min(ids, key=lambda i: (counted[i], order[i]))     # most negative
        for i in ids:
            if i != keep:
                drop[i] = "not counted: %s is the larger %s penalty" % (keep, g)
    for i, why in drop.items():
        counted.pop(i, None)
        for it in items:
            if it["rule"] == i and it["counted"]:
                it["counted"], it["note"] = False, why


def score_account(st, domain, rules):
    acct, run = st["accounts"][domain], st["run"]
    sk = st["skeptic"].get(domain)
    downgrade = set(json.loads(sk["signal_ids"] or "[]")) if sk and sk["verdict"] == "downgrade" else set()
    rows = signal_rows(st, domain, rules, run["run_date"], downgrade)
    ev = st["evidence"].get(domain, [])
    classes = {e["code"] for e in ev if e["kind"] == "class"}
    res = {"domain": domain, "name": acct["name"], "domain_source": acct["domain_source"], "country": acct["country"],
           "fit": Decimal("0"), "signal": Decimal("0.0"), "status": None, "reason": None, "notes": [],
           "mentions_lemlist": "mentions_lemlist" in classes, "signals": rows, "fit_items": [], "freshest": None}

    def done(status, reason, note=None):
        res["status"], res["reason"] = status, reason
        if note:
            res["notes"].append(note)
        res["total"] = r1(Decimal(res["fit"]) + res["signal"])
        return res

    # 1. company-level exclusions
    if rules.get("target_domain") and (domain == rules["target_domain"] or domain.endswith("." + rules["target_domain"])):
        return done("dropped", "self")
    if domain in named_competitor_domains(rules) or "competitor_or_adjacent_vendor" in classes:
        return done("dropped", "competitor_or_adjacent_vendor")
    kc = known_customer_domains(rules)
    if domain in kc and st["checks"].get(domain) != "wrong":
        return done("dropped", "known_public_customer", "on lemlist's customer list (%s)" % st["checks"].get(domain, kc[domain]))
    if "staffing_on_behalf" in classes:
        return done("dropped", "staffing_on_behalf", "posts for an unnamed client; the real buyer is unknown")
    for code, why in (rules.get("classes", {}).get("drop", {}) if custom_profile(rules) else {}).items():
        if code in classes:
            q = next((e["quote"] for e in ev if e["kind"] == "class" and e["code"] == code), "")
            return done("dropped", code, "%s: \"%s\"" % (why, q))
    if domain in rules.get("exclusions_by_domain", {}):
        return done("dropped", rules["exclusions_by_domain"][domain], "excluded by a rule version after human labels")
    if domain in PAYROLL_ATS_HOSTS:
        return done("dropped", "blocked_domain_host", "%s is a payroll/ATS vendor host, not the employer" % domain)
    sx = rules["fit"].get("size_exclusion")
    if sx:
        for e in ev:
            v = json.loads(e.get("value") or "{}") if e["kind"] == "class" and e["code"] == "size_statement" else {}
            if (v.get("headcount_min") or 0) >= sx["min_headcount"]:
                return done("dropped", sx["reason_code"], "page states %d+ staff (>= %d): \"%s\"" % (
                    v["headcount_min"], sx["min_headcount"], e["quote"]))
    # 2. binding skeptic drop
    if sk and sk["verdict"] == "drop":
        return done("dropped", sk["reason_code"], "skeptic%s: %s" % (
            " (carried from run %s)" % sk["carried_from"] if sk.get("carried_from") else "", sk["note"]))
    # 3. existing customer
    if "probable_existing_customer" in classes:
        return done("existing_customer", "probable_existing_customer")
    # 4. any live signal at all?
    live = [r for r in rows if r["state"] == "live"]
    if not live:
        stale = [r for r in rows if r["state"] == "stale"]
        if not rows:
            return done("dropped", "no_verified_signal", "no signal on record")
        why = (stale or [r for r in rows if r["state"] == "expired"] or rows)[0]
        return done("dropped", "stale_or_evergreen" if stale else "signal_expired",
                    "%s '%s': %s" % (why["type"], why["title"], "; ".join(why["notes"])))
    funding_only = all(kind_of(rules, r["type"]) == "funding" for r in live)
    if funding_only and domain not in st["evaluated"]:
        return done("watch", "funding_only_watch", "funding is the only signal; not scraped (bonus-only rule)")
    # 5. evaluated?
    if domain not in st["evaluated"]:
        return done("not_evaluated", "not_evaluated_budget")
    # 6. fit and signals
    fit, items = fit_score(st, domain, rules, rows)
    res["fit"], res["fit_items"] = fit, items
    signal, notes = capped(rows, rules, fit, acct["domain_source"] == "inferred_slug")
    res["signal"] = signal
    res["notes"] += notes
    counted = [r for r in rows if r.get("counted")]
    res["freshest"] = max([r["posted_date"] for r in counted if r["posted_date"]], default=None)
    th = rules["fit"]["thresholds"]
    if funding_only and fit < th["min_fit_for_funding_without_other_signal"]:
        return done("watch", "funding_only_watch")
    if fit < th["min_fit_to_rank"]:
        return done("dropped", "below_fit_threshold", "fit %s < %s%s" % (fit, th["min_fit_to_rank"], "; sales-leader signal gated (fit < %s)"
                    % leader_min(th) if any(kind_of(rules, r["type"]) == "leader" for r in live) else ""))
    if signal == 0 and any(kind_of(rules, r["type"]) == "leader" and r["verified"] for r in live) \
            and fit < leader_min(th):
        return done("dropped", "below_fit_threshold", "sales-leader signal gated: fit %s < %s" % (fit, leader_min(th)))
    if signal == 0:
        return done("dropped", "no_verified_signal")
    if sk and sk["verdict"] == "downgrade":
        res["notes"].append("skeptic%s: %s" % (" (carried from run %s: same posting, same page)" % sk["carried_from"]
                                                if sk.get("carried_from") else "", sk["note"]))
    return done("ranked", None)


def evaluate(led, run_id, rules):
    st = load_state(led, run_id)
    results = {d: score_account(st, d, rules) for d in sorted(st["accounts"])}
    ranked = sorted([r for r in results.values() if r["status"] == "ranked"],
                    key=lambda r: (-r["total"], -(date.fromisoformat(r["freshest"]).toordinal() if r["freshest"] else 0), r["domain"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return results


def why_line(res):
    parts = []
    counted = sorted([r for r in res["signals"] if r.get("counted")], key=lambda r: (-r["counted"], r["id"]))
    for r in counted[:2]:
        when = "undated" if not r["posted_date"] else ("posted %d d ago" % r["age_days"])
        label = signal_label(r["type"])
        what = r["title"] if r["type"] != "funding" else (r["title"] or "a round")
        line = "%s: %s, %s" % (label, what, when)
        if r.get("tool_hits"):
            line += "; post names " + ", ".join(r["tool_hits"])
        parts.append(line)
    text = " · ".join(parts) or "-"
    if res["mentions_lemlist"]:
        text += " · mentions lemlist"
    return text


def top_signal(res):
    counted = sorted([r for r in res["signals"] if r.get("counted")], key=lambda r: (-r["counted"], r["id"]))
    return counted[0] if counted else None


def required_reviews(results, rules):
    sc = rules["score"]
    ranked = sorted([r for r in results.values() if r["status"] == "ranked"], key=lambda r: r["rank"])
    need = {r["domain"] for r in ranked[:15]}
    need |= {r["domain"] for r in ranked if Decimal("40") <= r["total"] <= Decimal("55")}
    return sorted(need)


def breakdown_json(res):
    def clean(v):
        if isinstance(v, Decimal):
            return str(v)
        if isinstance(v, dict):
            return {k: clean(x) for k, x in v.items() if k != "quote"}
        if isinstance(v, list):
            return [clean(x) for x in v]
        return v
    return clean({"fit_items": res["fit_items"], "signals": res["signals"], "notes": res["notes"],
                  "mentions_lemlist": res["mentions_lemlist"], "domain_source": res["domain_source"]})


# ---------------------------------------------------------------- commands
CUSTOM_TOP_KEYS = {"target", "target_domain", "status", "drafted_from", "product_summary", "fit", "signals", "score", "angles",
                   "exclusions_before_scoring", "after_scoring_outcomes", "skeptic_reason_codes", "domains", "run_limits",
                   "personal_data", "titles", "classes", "regions", "gates_before_scoring", "quick_review", "collection_plan", "collection_plan_v1",
                   "source_tracking", "flags", "prerank", "exclusions_by_domain", "geography", "version", "_private"}
CUSTOM_FIT_KEYS = {"max_points", "unknown_scores_zero", "evidence_required", "rules", "penalties", "penalties_decided",
                   "rule_sum_note", "thresholds", "one_quote_one_rule", "size_exclusion"}
CUSTOM_TYPE_KEYS = {"kind", "weight", "stage_weight", "half_life_days", "max_age_days", "type_cap", "titles", "upgrade_to",
                    "upgrade_class", "upgrade_from_adjacent", "gate", "storage", "sources", "note"}
CUSTOM_RULE_KEYS = {"id", "points", "test", "exclusive_with", "group"}


def validate_custom(rules):
    """Extra checks for a custom profile (signals.scored_types): unknown keys are refused, never silently ignored."""
    p = []
    p += ["unknown top-level key '%s'" % k for k in sorted(set(rules) - CUSTOM_TOP_KEYS)]
    p += ["unknown fit key '%s'" % k for k in sorted(set(rules["fit"]) - CUSTOM_FIT_KEYS)]
    types = rules["signals"]["types"]
    for t in rules["signals"]["scored_types"]:
        spec = types.get(t)
        if not spec:
            p.append("scored type %s has no spec in signals.types" % t)
            continue
        p += ["signal type %s: unknown key '%s'" % (t, k) for k in sorted(set(spec) - CUSTOM_TYPE_KEYS)]
        if spec.get("kind") not in SIGNAL_KINDS:
            p.append("signal type %s: kind must be one of %s" % (t, ", ".join(SIGNAL_KINDS)))
        if spec.get("upgrade_to") and spec["upgrade_to"] not in rules["signals"]["scored_types"]:
            p.append("signal type %s: upgrade_to %s is not a scored type" % (t, spec["upgrade_to"]))
        if spec.get("upgrade_to") and spec.get("upgrade_class") not in rules.get("classes", {}).get("codes", []):
            p.append("signal type %s: upgrade_class must be listed in classes.codes" % t)
    ids = [r["id"] for r in rules["fit"]["rules"]] + [x["id"] for x in rules["fit"].get("penalties", [])]
    if len(ids) != len(set(ids)):
        p.append("fit rule and penalty ids must be unique")
    for r in rules["fit"]["rules"]:
        p += ["fit rule %s: unknown key '%s'" % (r.get("id"), k) for k in sorted(set(r) - CUSTOM_RULE_KEYS)]
        if not isinstance(r.get("points"), int) or r["points"] <= 0:
            p.append("fit rule %s: points must be a positive whole number" % r.get("id"))
        for o in r.get("exclusive_with", []):
            if o not in ids:
                p.append("fit rule %s: exclusive_with names unknown rule %s" % (r["id"], o))
    for x in rules["fit"].get("penalties", []):
        p += ["penalty %s: unknown key '%s'" % (x.get("id"), k) for k in sorted(set(x) - CUSTOM_RULE_KEYS)]
        if not isinstance(x.get("points"), int) or x["points"] >= 0:
            p.append("penalty %s: points must be a negative whole number" % x.get("id"))
    tc = rules.get("titles")
    if tc:
        p += ["titles: unknown key '%s'" % k for k in sorted(set(tc) - {"types", "false_positives", "inbound_only_rule"})]
        for t, rx in tc.get("types", {}).items():
            if t not in rules["signals"]["scored_types"]:
                p.append("titles.types.%s is not a scored type" % t)
            try:
                re.compile(rx)
            except re.error as e:
                p.append("titles.types.%s: bad regex (%s)" % (t, e))
        for item in tc.get("false_positives", []):
            try:
                re.compile(item[1])
            except (re.error, IndexError, TypeError) as e:
                p.append("titles.false_positives %s: bad entry (%s)" % (item, e))
    tiers = rules["score"].get("tiers")
    if tiers is not None and not isinstance(tiers.get("look_threshold"), (int, float)):
        p.append("score.tiers needs a numeric look_threshold (the 'worth a look' line)")
    c = rules.get("classes", {})
    p += ["classes: unknown key '%s'" % k for k in sorted(set(c) - {"codes", "drop"})]
    clash = (set(c.get("codes", [])) | set(c.get("drop", {}))) & set(CLASS_CODES)
    if clash:
        p.append("classes may not redefine built-in codes: %s" % ", ".join(sorted(clash)))
    th = rules["fit"].get("thresholds") or {}
    p += ["fit.thresholds: unknown key '%s'" % k for k in sorted(set(th) - {"min_fit_to_rank", "min_fit_for_sales_leader_hiring",
          "min_fit_for_leader_signal", "min_fit_for_funding_without_other_signal"})]
    for k in ("min_fit_to_rank", "min_fit_for_funding_without_other_signal"):
        if not isinstance(th.get(k), (int, float)):
            p.append("fit.thresholds.%s is required (a number)" % k)
    if any((types.get(t) or {}).get("kind") == "leader" for t in rules["signals"]["scored_types"]) and not any(
            isinstance(th.get(k), (int, float)) for k in ("min_fit_for_leader_signal", "min_fit_for_sales_leader_hiring")):
        p.append("fit.thresholds.min_fit_for_leader_signal is required when a signal type has kind 'leader'")
    p += validate_quick_review(rules.get("quick_review"), rules)
    p += validate_collection_plan(rules.get("collection_plan"), rules)
    return p


CARD_LINE_KEYS = ("why", "tools", "signal", "company", "fit")
QR_KEYS = {"replies", "label_reasons", "note_themes", "card_lines", "aliases", "note_required", "note"}
PLAN_KEYS = {"steps", "posting_checks", "note", "order"}
PLAN_STEP_KEYS = {"id", "signal_type", "tool", "queries", "params", "max_credits", "credits_per_call", "note", "save"}


def validate_quick_review(qr, rules=None):
    """CP1c: a custom profile's quick review. Absent = the lemlist defaults (only valid for a classic-looking label set)."""
    if qr is None:
        return []
    if not isinstance(qr, dict):
        return ["quick_review must be an object"]
    p = ["quick_review: unknown key '%s'" % k for k in sorted(set(qr) - QR_KEYS)]
    if "note" in qr and isinstance(qr["note"], str) and len(qr) == 1:
        return p
    reasons = qr.get("label_reasons")
    if not isinstance(reasons, dict) or set(reasons) != {"keep", "reject"} or \
            not all(isinstance(v, list) and v and all(isinstance(x, str) for x in v) for v in reasons.values()):
        return p + ["quick_review.label_reasons must map keep and reject to non-empty lists of reason codes"]
    replies = qr.get("replies")
    if not isinstance(replies, dict) or not replies:
        return p + ["quick_review.replies must map each reply to [label, reason] (or null for 'not sure')"]
    for reply, v in replies.items():
        if reply == "stop":
            p.append("quick_review.replies: 'stop' is built in")
        elif v is None:
            continue
        elif not (isinstance(v, list) and len(v) == 2 and v[0] in reasons and v[1] in reasons[v[0]]):
            p.append("quick_review.replies['%s']: %s is not a [label, reason] from label_reasons" % (reply, v))
    for theme, t in (qr.get("note_themes") or {}).items():
        if theme == "other":
            p.append("quick_review.note_themes: 'other' is built in")
            continue
        if not (isinstance(t, dict) and {"pattern", "hint"} <= set(t) <= {"pattern", "hint", "penalties"}):
            p.append("quick_review.note_themes.%s needs pattern and hint (and optional penalties)" % theme)
            continue
        pen_ids = {x["id"] for x in (rules or {}).get("fit", {}).get("penalties", [])}
        for pid in t.get("penalties") or []:
            if pid not in pen_ids:
                p.append("quick_review.note_themes.%s: penalty %s is not in fit.penalties" % (theme, pid))
        try:
            re.compile(t["pattern"])
        except re.error as e:
            p.append("quick_review.note_themes.%s: bad regex (%s)" % (theme, e))
    cl = qr.get("card_lines", list(CARD_LINE_KEYS[:4]))
    bad = [x for x in cl if x not in CARD_LINE_KEYS] if isinstance(cl, list) else [str(cl)]
    if bad:
        p.append("quick_review.card_lines: unknown line(s) %s (allowed: %s)" % (", ".join(bad), ", ".join(CARD_LINE_KEYS)))
    elif len(cl) > 5:
        p.append("quick_review.card_lines: at most 5 (the header is always first)")
    for r in qr.get("note_required", []):
        if r not in replies:
            p.append("quick_review.note_required: %s is not a reply" % r)
    for k, v in (qr.get("aliases") or {}).items():
        if v not in replies and v != "stop":
            p.append("quick_review.aliases.%s: %s is not a reply" % (k, v))
    return p


def validate_collection_plan(plan, rules):
    """CP1c: what to collect and the most it may cost. Every step names its tool, queries and a max_credits cap."""
    if plan is None:
        return []
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list) or not plan["steps"]:
        return ["collection_plan needs a non-empty steps list"]
    p = ["collection_plan: unknown key '%s'" % k for k in sorted(set(plan) - PLAN_KEYS)]
    ids = []
    for i, st in enumerate(plan["steps"]):
        sid = st.get("id") or "#%d" % (i + 1)
        ids.append(sid)
        p += ["collection_plan step %s: unknown key '%s'" % (sid, k) for k in sorted(set(st) - PLAN_STEP_KEYS)]
        for k in ("id", "tool"):
            if not isinstance(st.get(k), str) or not st.get(k):
                p.append("collection_plan step %s: needs %s" % (sid, k))
        if not isinstance(st.get("max_credits"), int) or st["max_credits"] < 0:
            p.append("collection_plan step %s: needs max_credits (a whole number, 0 or more)" % sid)
        if not isinstance(st.get("queries"), list) or not st["queries"]:
            p.append("collection_plan step %s: needs a non-empty queries list" % sid)
        if st.get("signal_type") and st["signal_type"] not in rules["signals"].get("scored_types", []):
            p.append("collection_plan step %s: signal_type %s is not a scored type" % (sid, st["signal_type"]))
    if len(ids) != len(set(ids)):
        p.append("collection_plan step ids must be unique")
    pc = plan.get("posting_checks")
    if pc is not None and not (isinstance(pc, dict) and isinstance(pc.get("max_credits"), int) and pc.get("tool")):
        p.append("collection_plan.posting_checks needs tool and max_credits")
    return p


def validate_rules(rules):
    problems = []
    required = ("target", "target_domain", "fit", "signals", "score", "angles", "exclusions_before_scoring", "domains", "run_limits")
    if custom_profile(rules):
        required = tuple(k for k in required if k != "target_domain")
    for key in required:
        if key not in rules:
            problems.append("rules missing '%s'" % key)
    if problems:
        raise Invalid(problems)
    if custom_profile(rules):
        problems += validate_custom(rules)
        if problems:
            raise Invalid(problems)
    else:
        # CP14 fix 1: these knobs only take effect in a custom profile; in a classic file they would change behaviour unvalidated
        for k in ("titles", "classes"):
            if k in rules:
                problems.append("'%s' is only allowed in a custom profile (set signals.scored_types); a classic rules file "
                                "cannot use it" % k)
        for t, spec in rules["signals"].get("types", {}).items():
            if isinstance(spec, dict) and "stage_weight" in spec:
                problems.append("signals.types.%s.stage_weight is only allowed in a custom profile (set signals.scored_types)" % t)
        if problems:
            raise Invalid(problems)
    ids = {r["id"] for r in rules["fit"]["rules"]}
    if not custom_profile(rules) and not set(FIT_RULES) <= ids <= set(FIT_RULES) | set(LEARNED_FIT_RULES):
        problems.append("fit rules must be: %s (plus learned: %s)" % (", ".join(FIT_RULES), ", ".join(LEARNED_FIT_RULES)))
    for t in (signal_types(rules) if custom_profile(rules) else SIGNAL_TYPES + ("tool_named",)):
        spec = rules["signals"]["types"].get(t)
        if not spec or not all(k in spec for k in ("weight", "half_life_days", "max_age_days", "type_cap")):
            problems.append("signal type %s needs weight, half_life_days, max_age_days, type_cap" % t)
    if not rules["angles"].get("allowed_ids"):
        problems.append("angles.allowed_ids is empty")
    if problems:
        raise Invalid(problems)


def save_rules(led, rules, reason, override=None):
    version = (led.one("SELECT MAX(version) v FROM rule_versions")["v"] or 0) + 1
    rules = {k: v for k, v in rules.items() if not k.startswith("_")}
    rules["version"] = version
    validate_rules(rules)
    text = dump(rules) + "\n"
    path = led.dir / "rules" / ("v%d.json" % version)
    if path.exists():
        raise Invalid("%s already exists; rule files are append-only." % path.name)
    write(path, text)
    led.db.execute("INSERT INTO rule_versions VALUES(?,?,?,?,?)",
                   (version, hashlib.sha256(text.encode()).hexdigest(), now(), reason, override))
    log = led.dir / "rules" / "CHANGELOG.md"
    old = log.read_text(encoding="utf-8") if log.exists() else "# Rule versions (append-only)\n"
    write(log, old + "\n## v%d\n\n%s%s\n" % (version, reason, ("\n\nOverride: " + override) if override else ""))
    led.audit("rules", {"version": version, "reason": reason, "override": override})
    return version


def cmd_init(led, a):
    if led.one("SELECT 1 FROM rule_versions"):
        raise Invalid("Rules already exist for %s; change them with propose-rules / apply-rule." % led.target)
    rules = json.loads(Path(a.rules).read_text(encoding="utf-8"))
    validate_rules(rules)
    v = save_rules(led, rules, "v1: ICP confirmed by Aryaman (from %s)." % Path(a.rules).name)
    return {"target": led.target, "rules_version": v, "path": str(led.dir / "rules" / "v1.json")}


def cmd_run_start(led, a):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", a.run):
        raise Invalid("Run id must be lowercase letters, digits and hyphens (e.g. 2026-11-23).")
    date.fromisoformat(a.date)
    utc_today = datetime.now(timezone.utc).date().isoformat()
    if not a.fixture and a.date != utc_today and not a.backfill_reason:
        raise Invalid("Run dates are UTC calendar dates: today is %s in UTC, not %s. Pass --backfill-reason to record another date."
                      % (utc_today, a.date))
    if led.one("SELECT 1 FROM runs WHERE run_id=?", (a.run,)):
        raise Invalid("Run %s already exists." % a.run)
    rules = led.rules()
    approved = getattr(a, "approved_credits", None)
    if not a.fixture and (approved is None or approved <= 0):
        raise Invalid("A paid run needs --approved-credits <N>: the credits the user said yes to after seeing the estimate. "
                      "A request to review, show, explain or label uses the latest existing run and spends nothing (CP10 fix 3).")
    budget = a.budget if a.budget is not None else rules["run_limits"]["scrape_budget"]
    led.db.execute("INSERT INTO runs(run_id, run_date, fixture, rule_version, scrape_budget, created_at, approved_credits) "
                   "VALUES(?,?,?,?,?,?,?)",
                   (a.run, a.date, 1 if a.fixture else 0, rules["_version"], budget, now(), approved))
    led.audit("run-start", {"run": a.run, "date": a.date, "fixture": bool(a.fixture), "approved_credits": approved})
    return {"run": a.run, "rule_version": rules["_version"], "scrape_budget": budget,
            "credit_guard": credit_guard(rules, approved), "approved_credits": approved}


def credit_guard(rules, approved):
    """The run's credit guard: the lower of the credits the user approved and the rules' guard (300 for lemlist)."""
    g = rules["run_limits"]["credit_guard"]
    return min(g, approved) if approved else g


def cost_totals(entries):
    toks = [e.get("tokens") for e in entries]
    return {"credits": sum(e["credits"] for e in entries), "firecrawl_calls": sum(e["calls"] for e in entries),
            "model_calls": sum(e["model_calls"] for e in entries),
            "tokens": sum(t for t in toks if t), "tokens_unrecorded": sum(1 for e in entries if e["model_calls"] and not e.get("tokens") and not e.get("tokens_see"))}


def model_prices():
    """List prices per million tokens, with source and check date (tools/model_prices.json). Used for an ESTIMATE only."""
    return json.loads((Path(__file__).resolve().parent / "model_prices.json").read_text(encoding="utf-8"))


def est_model_cost(tokens, model, prices=None):
    """Blended estimate: tokens x (input_share x input price + (1 - input_share) x output price). None if unknown."""
    prices = prices or model_prices()
    m = prices["models"].get(model or "")
    if not tokens or not m:
        return None
    share = Decimal(str(prices["assumption"]["input_share"]))
    per_m = share * Decimal(str(m["input"])) + (1 - share) * Decimal(str(m["output"]))
    return (Decimal(tokens) * per_m / Decimal(1000000)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cmd_cost(led, a):
    run = led.run(a.run)
    if run["stopped_at_guard"]:
        raise Invalid("Run %s already stopped at the credit guard; score what you have." % a.run)
    entries = json.loads(run["credits_json"])
    if a.model and a.model not in model_prices()["models"]:
        raise Invalid("Unknown model %s: add it to tools/model_prices.json with a sourced price first." % a.model)
    entries.append({"step": a.step, "credits": a.credits, "calls": a.calls, "model_calls": a.model_calls,
                    "note": a.note or "", "tokens": a.tokens, "model": a.model})
    tot = cost_totals(entries)
    rules = led.rules()
    lim = rules["run_limits"]
    guard = credit_guard(rules, run["approved_credits"])
    stop = []
    if tot["credits"] >= guard:
        stop.append("credits %d >= guard %d%s" % (tot["credits"], guard, " (approved)" if guard != lim["credit_guard"] else ""))
    if tot["firecrawl_calls"] >= lim["firecrawl_calls_max"]:
        stop.append("Firecrawl calls %d >= %d" % (tot["firecrawl_calls"], lim["firecrawl_calls_max"]))
    if tot["model_calls"] >= lim["model_extractions_max"]:
        stop.append("model calls %d >= %d" % (tot["model_calls"], lim["model_extractions_max"]))
    led.db.execute("UPDATE runs SET credits_json=?, stopped_at_guard=? WHERE run_id=?",
                   (json.dumps(entries), 1 if stop else 0, a.run))
    out = dict(tot)
    if stop:
        out["stop"] = "stopped at credit guard (%s): stop collecting, score what you have." % "; ".join(stop)
    return out


def check_row(row, i, rules=None):
    p = []
    label = "row %d" % i
    if not isinstance(row, dict):
        return [label + ": must be an object"]
    personal = sorted(k for k in row if k.lower() in PERSONAL_KEYS)
    if personal:
        p.append("%s: personal-data field(s) %s are not accepted; store company-level data only." % (label, ", ".join(personal)))
    unknown = sorted(set(row) - ROW_KEYS - set(personal))
    if unknown:
        p.append("%s: unknown field(s) %s" % (label, ", ".join(unknown)))
    for k in ("type", "source_url", "fetch_tool", "fetched_at"):
        if not row.get(k):
            p.append("%s: '%s' is required" % (label, k))
    allowed = signal_types(rules) if rules else SIGNAL_TYPES
    if row.get("type") and row["type"] not in allowed:
        p.append("%s: type must be one of %s" % (label, ", ".join(allowed)))
    if row.get("domain") and row.get("domain_source") not in DOMAIN_SOURCES:
        p.append("%s: domain_source must be one of %s" % (label, ", ".join(DOMAIN_SOURCES)))
    for k, v in row.items():
        if isinstance(v, str) and k not in ("source_url",):
            p += personal_data_problems(v, "%s.%s" % (label, k))
    return p


def cmd_ingest(led, a):
    run = led.run(a.run)
    rules = led.rules()
    rows = json.loads(Path(a.file).read_text(encoding="utf-8"))["rows"]
    problems = [x for i, r in enumerate(rows) for x in check_row(r, i, rules)]
    if problems:
        raise Invalid(problems)
    blocked = blocked_hosts(rules)
    added, drops = [], []

    def drop(row, code, detail, domain=None):
        drops.append({"name": row.get("company"), "title": row.get("title"), "reason_code": code, "detail": detail})
        led.db.execute("INSERT INTO candidate_drops VALUES(?,?,?,?,?,?,?)",
                       (a.run, row.get("company"), domain, row.get("title"), code, detail, row["source_url"]))

    for row in rows:
        existing = led.one("SELECT id, domain, run_id FROM signals WHERE source_url=?", (row["source_url"],))
        if existing:
            if existing["run_id"] != a.run:
                # seen in an earlier run: memory, not a new row. A board-verified posting stays verified for 7 days;
                # a fresh board read upgrades it (CP3 review Q4).
                old = led.one("SELECT board_status, fetched_at FROM signals WHERE id=?", (existing["id"],))
                if row.get("board_status") == "open":
                    led.db.execute("UPDATE signals SET board_status='open', fetched_at=? WHERE id=?", (row["fetched_at"], existing["id"]))
                elif old["board_status"] == "open":
                    days = (date.fromisoformat(row["fetched_at"][:10]) - date.fromisoformat(old["fetched_at"][:10])).days
                    if days > 7:
                        led.db.execute("UPDATE signals SET board_status='unverified' WHERE id=?", (existing["id"],))
                continue
            drop(row, "duplicate_merged", "same posting URL as %s" % existing["domain"], existing["domain"])
            continue
        stype = row["type"]
        if kind_of(rules, stype) != "funding":
            stype, fp = classify_title(row.get("title") or "", row["type"], rules)
            if fp:
                drop(row, "title_false_positive", fp)
                continue
        domain = registrable(row.get("domain"))
        corr = led.one("SELECT new FROM domain_corrections WHERE old=?", (domain,)) if domain else None
        if corr:
            domain = corr["new"]
        if row.get("domain") and domain in blocked:
            drop(row, "blocked_domain_host", "%s is a press/aggregator/job-board host" % domain, domain)
            continue
        if domain in PAYROLL_ATS_HOSTS:
            drop(row, "blocked_domain_host", "%s is a payroll/ATS vendor host, not the employer" % domain, domain)
            continue
        if not domain:
            drop(row, "company_unresolved", "no usable company domain")
            continue
        if not led.one("SELECT 1 FROM accounts WHERE domain=?", (domain,)):
            led.db.execute("INSERT INTO accounts VALUES(?,?,?,?,?)",
                           (domain, row.get("company") or domain, row["domain_source"], row.get("country"), a.run))
            led.audit("domain-source", {"domain": domain, "domain_source": row["domain_source"], "run": a.run,
                                        "source_url": row["source_url"], "transcribed": not a.coded_rows,
                                        "how": ("corrected from %s; " % registrable(row.get("domain")) if corr else "")
                                        + (row.get("note") or "from the row's %s field" % row["domain_source"])})
        else:
            acct = led.one("SELECT * FROM accounts WHERE domain=?", (domain,))
            order = {s: i for i, s in enumerate(("inferred_slug", "search", "board", "provider", "company_page"))}
            if order[row["domain_source"]] > order.get(acct["domain_source"], -1):
                led.db.execute("UPDATE accounts SET domain_source=? WHERE domain=?", (row["domain_source"], domain))
        if row.get("company"):
            led.db.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)", (row["company"].strip().lower(), domain))
        posted, precision = parse_posted(row.get("posted_at"), row["fetched_at"])
        sid = "sig_" + digest([domain, stype, row["source_url"]])[:12]
        led.db.execute("INSERT INTO signals(id, run_id, domain, type, title, role_family, source_url, fetch_tool, fetched_at,"
                       " posted_at, posted_date, date_precision, board_status, stage) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (sid, a.run, domain, stype, row.get("title"), role_family(row.get("title") or row.get("stage")),
                        row["source_url"], row["fetch_tool"], row["fetched_at"], row.get("posted_at"), posted, precision,
                        row.get("board_status") or "unverified", row.get("stage")))
        added.append(sid)
    led.audit("ingest", {"run": a.run, "added": len(added), "dropped": len(drops)})
    return {"added": len(added), "dropped": drops}


def prerank_rows(led, run_id, rules):
    st = load_state(led, run_id)
    pre = []
    for d in sorted(st["accounts"]):
        if d in st["evaluated"]:
            continue
        rows = [r for r in signal_rows(st, d, rules, st["run"]["run_date"]) if r["state"] == "live"]
        if not rows or all(kind_of(rules, r["type"]) == "funding" for r in rows):
            continue
        by_type = {}
        for r in rows:
            by_type[r["type"]] = by_type.get(r["type"], Decimal("0.0")) + r["value"] + r["tool_value"]
        score = sum(min(v, Decimal(str(rules["signals"]["types"][t]["type_cap"]))) for t, v in by_type.items())
        if st["accounts"][d]["domain_source"] == "inferred_slug":
            score = min(score, Decimal("30.0"))
        fresh = max([r["posted_date"] for r in rows if r["posted_date"]], default=None)
        pre.append((r1(score), fresh, d, rows))
    pre.sort(key=lambda x: (-x[0], -(date.fromisoformat(x[1]).toordinal() if x[1] else 0), x[2]))
    return pre


def cmd_prerank(led, a):
    run = led.run(a.run)
    rules = led.rules()
    pre = prerank_rows(led, a.run, rules)
    budget = run["scrape_budget"]
    led.db.execute("DELETE FROM prerank WHERE run_id=?", (a.run,))
    plan = []
    for i, (score, fresh, d, rows) in enumerate(pre):
        sel = i < budget
        led.db.execute("INSERT INTO prerank VALUES(?,?,?,?)", (a.run, d, str(score), 1 if sel else 0))
        if sel:
            plan.append({"domain": d, "pre_score": str(score), "scrape": sorted({r["source_url"] for r in rows})})
    out = {"run": a.run, "scrape_budget": budget, "selected": plan, "not_evaluated_budget": max(0, len(pre) - budget)}
    write(led.run_dir(a.run) / "prerank.json", dump(out))
    return out


def full_page_snapshots(led):
    path = led.dir / "evidence" / "manifest.json"
    if not path.exists():
        return {}
    return {"evidence/" + f["file"]: f for f in json.loads(path.read_text(encoding="utf-8"))["files"] if f.get("kind") == "full_page"}


def snapshot_text(led, rel):
    path = (led.dir / rel).resolve()
    if not str(path).startswith(str((led.dir / "evidence").resolve())) or not path.is_file():
        raise Invalid("snapshot %s must be a saved file under workspace/%s/evidence/" % (rel, led.target))
    return path.read_text(encoding="utf-8")


def gate_quote(quote, text, label):
    """Quote gate + sidebar rule + personal-data screen."""
    p = personal_data_problems(quote, label)
    body = quotable(text)
    found = quote_problems(quote, body, label)
    if found and not quote_problems(quote, text, label):
        return p + ["%s: quote is in a 'similar jobs'/related block of the page, which describes OTHER companies." % label]
    return p + found


def linked_company_domains(led, text, snapshot_rel, rules):
    """Domains a saved page itself links as the employer's site: 'Visit website' / 'Home page' lines anywhere, and on an
    employer ATS page (Ashby, Greenhouse, Lever, Workable) the header's wordmark/logo link (CP4 review fix 6)."""
    blocked = blocked_hosts(rules) | ATS_VERIFY_HOSTS | PAYROLL_ATS_HOSTS
    body = quotable(text)
    out = {}
    for l in body.splitlines():
        if re.search(r"visit website|home page|company website", l, re.I):
            for u in re.findall(r"https?://[^\s)\]>\"']+", l):
                out.setdefault(registrable(u), "link line: " + l.strip()[:120])
    meta = full_page_snapshots(led).get(snapshot_rel) or {}
    url = meta.get("url") or (re.search(r"url (\S+)", text.split("\n", 1)[0]) or [None, None])[1]
    if url and registrable(url) in ATS_VERIFY_HOSTS:
        lines = [l for l in body.splitlines() if l.strip() and not l.startswith(("FULL PAGE SNAPSHOT", "raw sha256"))]
        for l in lines[:6]:
            if l.lstrip("-* ").startswith("#"):
                break  # header ends at the job title
            for label, u in re.findall(r"\[([^\]]*)\]\((https?://[^)\s]+)\)", l):
                d = registrable(u)
                if d and d not in blocked and not re.search(r"privacy|security|cookie|apply", label, re.I):
                    out.setdefault(d, "ATS page header link (%s): %s" % (registrable(url), l.strip()[:160]))
    return {d: how for d, how in out.items() if d and d not in blocked}


LEGAL_SUFFIXES = r"(inc|ltd|llc|gmbh|sas|sa|bv|ag|plc|co|corp|corporation|limited|srl|oy|ab|as|pty|pvt)"


def page_body(text):
    """The page text without the snapshot header (which carries the fetched URL, so a domain would 'name' itself)."""
    return "\n".join(l for l in text.splitlines() if not l.startswith(("FULL PAGE SNAPSHOT", "raw sha256")))


def name_on_page(name, text):
    """The account's company name (minus legal suffixes) appears in the page body as a word."""
    text = page_body(text)
    core = re.sub(r"[,.]?\s+%s\.?$" % LEGAL_SUFFIXES, "", (name or "").strip(), flags=re.I).strip()
    return bool(core) and re.search(r"(?<![\w])%s(?![\w])" % re.escape(core), text, re.I) is not None


def company_page_links(led, snapshot_rel, text, name, rules):
    """A saved company homepage/about page (fetch.py clean --page company_home) counts as evidence for its own domain when
    the page names the company. Weaker than a link from the job post, so the audit row says exactly what it rests on."""
    meta = full_page_snapshots(led).get(snapshot_rel) or {}
    if meta.get("page") != "company_home" or not meta.get("url"):
        return {}
    d = registrable(meta["url"])
    if not d or d in blocked_hosts(rules) | ATS_VERIFY_HOSTS | PAYROLL_ATS_HOSTS or not name_on_page(name, quotable(text)):
        return {}
    return {d: "company homepage %s names '%s'" % (meta["url"], name)}


def domain_trail(led, domain):
    """How the account's domain was established, from the audit log (CP4 review fix 6: every domain_source has a row)."""
    rows = [json.loads(r["detail"]) for r in led.q("SELECT detail FROM audit WHERE action IN ('domain-source', 'domain-verified', "
                                                    "'domain-corrected') ORDER BY id")]
    rows = [r for r in rows if r.get("domain") == domain]
    if not rows:
        return {"how": "no audit row", "transcribed_only": False, "missing": True}
    last = rows[-1]
    verified = any(r.get("verified") or r.get("how", "").startswith(("snapshot", "ATS", "link line")) for r in rows)
    return {"how": last.get("how", ""), "transcribed_only": bool(last.get("transcribed")) and not verified, "missing": False}


def cmd_evidence(led, a):
    run = led.run(a.run)
    rules = led.rules()
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    problems, saves = [], []
    full = full_page_snapshots(led)
    for i, ent in enumerate(data.get("accounts", [])):
        lab = "account %d (%s)" % (i, ent.get("domain"))
        domain = registrable(ent.get("domain"))
        if not domain or not led.one("SELECT 1 FROM accounts WHERE domain=?", (domain,)):
            problems.append(lab + ": unknown account; ingest its rows first")
            continue
        try:
            text = snapshot_text(led, ent.get("snapshot") or "")
        except Invalid as e:
            problems += [lab + ": " + x for x in e.problems]
            continue
        if not run["fixture"] and ent.get("snapshot") not in full:
            problems.append(lab + ": %s is not a full-page snapshot made by tools/fetch.py clean; excerpts are display-only "
                                  "and cannot feed the gate (CP3 review must-fix 1)." % ent.get("snapshot"))
            continue
        used = {}
        for e in led.q("SELECT code, quote FROM evidence WHERE domain=? AND kind='fit' AND superseded=0 AND snapshot=?",
                       (domain, ent.get("snapshot"))):
            used.setdefault(norm(e["quote"]), set()).add(e["code"])
        for j, f in enumerate(ent.get("fit", [])):
            fl = "%s fit[%d] %s" % (lab, j, f.get("rule"))
            if f.get("rule") not in fit_rule_ids(rules):
                problems.append(fl + ": unknown fit rule")
                continue
            pr = gate_quote(f.get("quote") or "", text, fl)
            if f["rule"] in ("size_small", "size_mid") and not bounded_headcount(f.get("quote") or ""):
                pr.append(fl + ": an open-ended count ('100+', 'over 50') is a lower bound; it cannot support a bounded size bracket. "
                               "Record it as a size_statement instead.")
            others = used.get(norm(f.get("quote") or ""), set()) - {f["rule"]}
            if others and not ({f["rule"]} | others) <= SHARED_QUOTE_PAIR:
                pr.append(fl + ": this quote already supports %s; one quote counts toward one fit rule "
                               "(only outbound_motion + multichannel_need may share)." % ", ".join(sorted(others)))
            used.setdefault(norm(f.get("quote") or ""), set()).add(f["rule"])
            problems += pr
            saves.append(("fit", domain, f["rule"], f.get("quote"), ent["snapshot"], ent.get("source_url")))
        for j, c in enumerate(ent.get("classes", [])):
            cl = "%s class[%d] %s" % (lab, j, c.get("code"))
            if c.get("code") not in class_codes(rules):
                problems.append(cl + ": unknown class code")
                continue
            pr = gate_quote(c.get("quote") or "", text, cl)
            if c["code"] in ("probable_existing_customer", "mentions_lemlist") and "lemlist" not in (c.get("quote") or "").lower():
                pr.append(cl + ": the quote must contain 'lemlist'")
            value = None
            if c["code"] == "size_statement":
                hc, ent_c = c.get("headcount_min"), bool(c.get("enterprise_customers"))
                if hc is None and not ent_c:
                    pr.append(cl + ": a size_statement needs headcount_min and/or enterprise_customers")
                digits = re.sub(r"(?<=\d)[.,\u00a0\u202f ](?=\d{3}\b)", "", c.get("quote") or "")  # 11,000 / 11.000 / 11 000
                if hc is not None and (not isinstance(hc, int) or str(hc) not in digits):
                    pr.append(cl + ": headcount_min must be a whole number that appears in the quote")
                if ent_c and not ENTERPRISE_CUSTOMER_RX.search(c.get("quote") or ""):
                    pr.append(cl + ": enterprise_customers needs a quote naming Fortune 100/500, top 100, Global 2000 or similar")
                value = json.dumps({"headcount_min": hc, "enterprise_customers": ent_c}, sort_keys=True)
            if c["code"] == "probable_existing_customer" and re.search(
                    r"\b(or|o|ou|oder|ou) (similar|similares|similaire|similaires|ähnlich|ähnliche|semelhante)", c.get("quote") or "", re.I):
                pr.append(cl + ": lemlist is one option in an 'or similar' list; use mentions_lemlist instead.")
            problems += pr
            saves.append(("class", domain, c["code"], c.get("quote"), ent["snapshot"], ent.get("source_url"), value))
        if ent.get("hook"):
            hl = lab + " hook"
            pr = gate_quote(ent["hook"], text, hl)
            if len(norm(ent["hook"]).split()) > 12:
                pr.append(hl + ": the fit hook must be 12 words or fewer")
            problems += pr
            saves.append(("hook", domain, "hook", ent["hook"], ent["snapshot"], ent.get("source_url")))
        sig_updates = []
        for j, s in enumerate(ent.get("signals", [])):
            sl = "%s signal[%d]" % (lab, j)
            sig = led.one("SELECT * FROM signals WHERE domain=? AND (id=? OR source_url=?)",
                          (domain, s.get("signal_id"), s.get("source_url")))
            if not sig:
                problems.append(sl + ": no such signal on this account")
                continue
            pr = gate_quote(s.get("quote") or "", text, sl)
            tools = s.get("tools") or []
            if any(t.lower() == "outreach" for t in tools) and not re.search(
                    r"\bOutreach\b(?!\s+(campaigns?|sequences?|efforts?|strateg\w*|activit\w*|messag\w*))", s.get("tools_quote") or ""):
                pr.append(sl + ": 'Outreach' counts as the tool only when capitalised and not followed by campaign/sequence words")
            if tools:
                pr += gate_quote(s.get("tools_quote") or "", text, sl + " tools_quote")
                missing = [t for t in tools if t.lower() not in (s.get("tools_quote") or "").lower()]
                if missing:
                    pr.append(sl + ": tool(s) %s are not in tools_quote" % ", ".join(missing))
            problems += pr
            sig_updates.append((s.get("quote"), s.get("tools_quote"), json.dumps(sorted(tools)), ent["snapshot"], sig["id"]))
        acct = led.one("SELECT domain_source FROM accounts WHERE domain=?", (domain,))
        linked = linked_company_domains(led, text, ent.get("snapshot"), rules)
        if domain in linked and (acct["domain_source"] in UNVERIFIED_SOURCES or domain_trail(led, domain)["transcribed_only"]):
            saves.append(("verify_domain", domain, linked[domain], None, ent["snapshot"], None))
        if not problems:
            if ent.get("snapshot") in full:
                saves.insert(0, ("supersede", domain, None, None, ent["snapshot"], None))
            saves.append(("evaluated", domain, None, None, ent["snapshot"], None))
            saves += [("signal",) + u for u in sig_updates]
    if getattr(a, "dry_run", False):
        return {"dry_run": True, "problems": problems, "would_save": len(saves),
                "items": [{"kind": x[0], "domain": x[1], "code": x[2], "quote": x[3]} for x in saves
                          if x[0] in ("fit", "class", "hook", "signal")]}
    if problems:
        raise Invalid(problems)
    for s in saves:
        if s[0] == "supersede":
            led.db.execute("UPDATE evidence SET superseded=1 WHERE domain=? AND snapshot<>? AND kind<>'company'", (s[1], s[4]))
            continue
        if s[0] == "verify_domain":
            led.db.execute("UPDATE accounts SET domain_source='company_page' WHERE domain=?", (s[1],))
            led.audit("domain-verified", {"domain": s[1], "snapshot": s[4], "verified": True,
                                          "how": "snapshot links to the domain (%s)" % s[2]})
        elif s[0] == "evaluated":
            led.db.execute("INSERT OR IGNORE INTO evaluations VALUES(?,?,?)", (a.run, s[1], s[4]))
        elif s[0] == "signal":
            led.db.execute("UPDATE signals SET quote=?, tools_quote=?, tools=?, snapshot=? WHERE id=?", s[1:])
        else:
            kind, domain, code, quote, snap, url = s[:6]
            value = s[6] if len(s) > 6 else None
            eid = "ev_" + digest([domain, kind, code, norm(quote), snap])[:12]
            led.db.execute("INSERT OR IGNORE INTO evidence(id, run_id, domain, kind, code, quote, snapshot, source_url, value) "
                           "VALUES(?,?,?,?,?,?,?,?,?)", (eid, a.run, domain, kind, code, quote, snap, url, value))
    led.audit("evidence", {"run": a.run, "accounts": len(data.get("accounts", []))})
    return {"saved": len(saves)}


def persist_scores(led, run_id, rules, results):
    led.db.execute("DELETE FROM scores WHERE run_id=?", (run_id,))
    for d, r in sorted(results.items()):
        led.db.execute("INSERT INTO scores VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (run_id, d, rules["_version"], str(r["fit"]), str(r["signal"]), str(r["total"]), r["status"],
                        r["reason"], r.get("rank"), r["freshest"], json.dumps(breakdown_json(r), sort_keys=True)))
    led.db.execute("UPDATE runs SET rule_version=? WHERE run_id=?", (rules["_version"], run_id))


def cmd_score(led, a):
    led.run(a.run)
    rules = led.rules()
    results = evaluate(led, a.run, rules)
    persist_scores(led, a.run, rules, results)
    counts = {}
    for r in results.values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    need = required_reviews(results, rules)
    st = load_state(led, a.run)
    have = set(st["skeptic"])
    return {"run": a.run, "rule_version": rules["_version"], "counts": counts,
            "skeptic_carried_forward": sorted(d for d, k in st["skeptic"].items() if k.get("carried_from")),
            "ranked": [(r["rank"], r["domain"], str(r["total"])) for r in sorted(
                [x for x in results.values() if x["status"] == "ranked"], key=lambda x: x["rank"])],
            "skeptic_required": need, "skeptic_missing": [d for d in need if d not in have]}


def cmd_skeptic_packet(led, a):
    """What the fresh-context skeptic needs, and nothing else: required accounts, their quoted evidence,
    snapshot paths and the reason codes. No scores' reasoning, no drafts."""
    rules = led.rules()
    results = evaluate(led, a.run, rules)
    st = load_state(led, a.run)
    carried = sorted(d for d, k in st["skeptic"].items() if k.get("carried_from"))
    need = [d for d in required_reviews(results, rules) if d not in carried]
    accts = []
    for d in need:
        r = results[d]
        ev = led.q("SELECT kind, code, quote, snapshot, source_url FROM evidence WHERE domain=? AND superseded=0 ORDER BY id", (d,))
        accts.append({"domain": d, "name": r["name"], "domain_source": r["domain_source"], "score": str(r["total"]),
                      "signals": [{"signal_id": s["id"], "type": s["type"], "title": s["title"], "posted_date": s["posted_date"],
                                   "date_precision": s["precision"], "board_status": s["board_status"], "source_url": s["source_url"],
                                   "quote": s["quote"], "tools": s["tools"]}
                                  for s in r["signals"] if s["state"] == "live"],
                      "evidence": [dict(e) for e in ev],
                      "snapshots": sorted({e["snapshot"] for e in ev})})
    packet = {"run": a.run, "target": rules["target"], "reason_codes": list(SKEPTIC_CODES), "accounts": accts,
              "output_format": {"reviews": [{"domain": "...", "verdict": "keep|downgrade|drop", "signal_ids": ["for downgrade"],
                                             "reason_code": "required for drop", "note": "1-3 sentences citing the snapshot"}]}}
    path = led.run_dir(a.run) / "skeptic_packet.json"
    write(path, dump(packet))
    return {"packet": str(path), "accounts": need, "carried_forward": carried}


def cmd_skeptic(led, a):
    led.run(a.run)
    rules = led.rules()
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    scored = {r["domain"] for r in led.q("SELECT domain FROM scores WHERE run_id=?", (a.run,))}
    problems, rows = [], []
    for i, rv in enumerate(data.get("reviews", [])):
        lab = "review %d (%s)" % (i, rv.get("domain"))
        d = rv.get("domain")
        if d not in scored:
            problems.append(lab + ": not an account scored in this run")
        if rv.get("verdict") not in ("keep", "downgrade", "drop"):
            problems.append(lab + ": verdict must be keep, downgrade or drop")
        if not (rv.get("note") or "").strip():
            problems.append(lab + ": a note is required")
        codes = skeptic_codes(rules)
        if rv.get("verdict") == "drop" and rv.get("reason_code") not in codes:
            problems.append(lab + ": a drop needs a reason_code from: " + ", ".join(codes))
        ids = rv.get("signal_ids") or []
        if rv.get("verdict") == "downgrade":
            own = {s["id"] for s in led.q("SELECT id FROM signals WHERE domain=?", (d,))}
            if not ids or not set(ids) <= own:
                problems.append(lab + ": a downgrade must name this account's signal_ids")
        problems += personal_data_problems(rv.get("note") or "", lab)
        rows.append((a.run, d, rv.get("verdict"), json.dumps(sorted(ids)), rv.get("reason_code"), rv.get("note"),
                     json.dumps(posting_basis(led, d)) if d else None))
    if problems:
        raise Invalid(problems)
    for r in rows:
        led.db.execute("INSERT OR REPLACE INTO skeptic(run_id, domain, verdict, signal_ids, reason_code, note, basis) "
                       "VALUES(?,?,?,?,?,?,?)", r)
    led.audit("skeptic", {"run": a.run, "reviews": len(rows)})
    return {"saved": len(rows), "next": "run 'score' again: verdicts are binding"}


def cmd_angles(led, a):
    rules = led.rules()
    allowed = set(rules["angles"]["allowed_ids"]) | {"no_angle"}
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    ranked = {r["domain"] for r in led.q("SELECT domain FROM scores WHERE run_id=? AND status='ranked'", (a.run,))}
    problems, rows = [], []
    for i, an in enumerate(data.get("angles", [])):
        lab = "angle %d (%s)" % (i, an.get("domain"))
        if an.get("domain") not in ranked:
            problems.append(lab + ": not a ranked account in this run")
        if an.get("angle_id") not in allowed:
            problems.append(lab + ": angle '%s' is not in the target's brief; use one of %s or no_angle"
                            % (an.get("angle_id"), ", ".join(sorted(allowed - {"no_angle"}))))
        reason = (an.get("reason") or "").strip()
        if not reason or len(reason) > 240:
            problems.append(lab + ": reason must be one line (1-240 characters)")
        problems += personal_data_problems(reason, lab)
        rows.append((a.run, an.get("domain"), an.get("angle_id"), reason))
    if problems:
        raise Invalid(problems)
    for r in rows:
        led.db.execute("INSERT OR REPLACE INTO angles VALUES(?,?,?,?)", r)
    return {"saved": len(rows)}


def stored(led, run_id):
    rows = led.q("SELECT * FROM scores WHERE run_id=?", (run_id,))
    if not rows:
        raise Invalid("Run %s has no scores yet: run 'score'." % run_id)
    return {r["domain"]: dict(r, breakdown=json.loads(r["breakdown"])) for r in rows}


def render_gate(led, run_id, rules):
    sc = stored(led, run_id)
    results = {d: {"status": r["status"], "rank": r["rank"], "total": Decimal(r["total"]), "domain": d} for d, r in sc.items()}
    need = required_reviews(results, rules)
    have = set(load_state(led, run_id)["skeptic"])
    problems = ["%s needs a skeptic verdict before the desk can be rendered" % d for d in need if d not in have]
    angled = {k["domain"] for k in led.q("SELECT domain FROM angles WHERE run_id=?", (run_id,))}
    problems += ["%s needs an angle (or no_angle) before the desk can be rendered" % d
                 for d, r in sorted(sc.items()) if r["status"] == "ranked" and d not in angled]
    hooked = {k["domain"] for k in led.q("SELECT domain FROM evidence WHERE kind='hook' AND superseded=0")}
    problems += ["%s needs a fit hook (a verbatim quote of 5-12 words, via 'evidence') before the desk can be rendered" % d
                 for d, r in sorted(sc.items()) if r["status"] == "ranked" and d not in hooked]
    if problems:
        raise Invalid(problems)
    return sc


# ---------------------------------------------------------------- CRM (approval-gated)
def human_verdicts(led):
    """Latest HUMAN label per account, and the latest 'not sure' note per account that no later human label has resolved."""
    hum = {d: l for d, l in latest_labels(led).items() if not l["synthetic"]}
    notes = {}
    for r in led.q("SELECT * FROM review_skips ORDER BY id"):
        notes[r["domain"]] = dict(r)
    for d in list(notes):
        if d in hum and hum[d]["created_at"] >= notes[d]["created_at"]:
            del notes[d]
    return hum, notes


def tier_of(status, total, domain, rules, hum):
    """attention (>= attention line) / look (>= look line, rules with tiers) / rejected_by_reviewer (a human reject that would
    otherwise be in a tier; tiers rule with exclude_human_rejects) / below / None (not ranked)."""
    if status != "ranked":
        return None
    total = Decimal(str(total))
    thr = Decimal(str(rules["score"]["attention_threshold"]))
    t = rules["score"].get("tiers")
    low = Decimal(str(t["look_threshold"])) if t else thr
    if t and t.get("exclude_human_rejects") and domain in hum and hum[domain]["label"] == "reject":
        return "rejected_by_reviewer" if total >= low else "below"
    if total >= thr:
        return "attention"
    if t and total >= low:
        return "look"
    return "below"


TIER_TEXT = {"attention": "worth attention", "look": "worth a look", "rejected_by_reviewer": "rejected by reviewer",
             "below": "below the tiers", None: "not ranked"}


def crm_props(led, run_id, rules, sc):
    angles = {r["domain"]: r["angle_id"] for r in led.q("SELECT * FROM angles WHERE run_id=?", (run_id,))}
    labels = latest_labels(led)
    hum, doubts = human_verdicts(led)
    desired, excluded = {}, []
    for d, r in sc.items():
        tier = tier_of(r["status"], r["total"], d, rules, hum)
        if tier not in ("attention", "look"):
            continue
        if rules["score"].get("tiers") and d in doubts:
            excluded.append({"domain": d, "score": r["total"], "why": "reviewer not sure (%s): %s" % (doubts[d]["reviewer"], doubts[d]["note"])})
            continue  # an open doubt is not written to a CRM until a later human label resolves it (CP8 review)
        if tier == "look" and not (d in hum and hum[d]["label"] == "keep"):
            excluded.append({"domain": d, "score": r["total"], "why": "worth a look, not yet kept by a person"})
            continue  # look-tier accounts reach the CRM only after a human keep
        src = led.one("SELECT domain_source FROM accounts WHERE domain=?", (d,))["domain_source"]
        if src in UNVERIFIED_SOURCES:
            excluded.append({"domain": d, "score": r["total"], "why": "domain unverified (%s)" % src})
            continue  # never propose a guessed domain to the CRM (CP3 review must-fix 3)
        trail = domain_trail(led, d)
        if trail.get("transcribed_only"):
            excluded.append({"domain": d, "score": r["total"], "why": "domain has no code trail (transcribed row only): %s" % trail["how"]})
            continue
        lab = labels.get(d)
        if lab and lab["label"] == "reject":
            excluded.append({"domain": d, "score": r["total"], "why": "reject label: %s (%s)" % (
                lab["reason_code"], "synthetic label, role-played from evidence; not a human review" if lab["synthetic"] else "human label")})
            continue  # CP4 review fix 3
        sigs = [s for s in r["breakdown"]["signals"] if Decimal(s.get("counted", "0") or "0") > 0]
        top = sorted(sigs, key=lambda s: (-Decimal(s["counted"]), s["id"]))[0]
        name = led.one("SELECT name FROM accounts WHERE domain=?", (d,))["name"]
        desired[d] = {"name": name, "signal_desk_score": r["total"], "signal_desk_top_signal": "%s: %s" % (top["type"], top["title"]),
                      "signal_desk_signal_date": top["posted_date"] or "undated", "signal_desk_angle_id": angles.get(d, "no_angle"),
                      "signal_desk_evidence_url": top["source_url"], "signal_desk_rule_version": "v%d" % r["rule_version"],
                      "signal_desk_run_id": run_id}
    return desired, sorted(excluded, key=lambda x: x["domain"])


def cmd_crm_propose(led, a):
    rules = led.rules()
    sc = render_gate(led, a.run, rules)
    desired, excluded = crm_props(led, a.run, rules, sc)
    diff = crmlib.build_diff(led.crm, a.run, desired, excluded)
    write(led.run_dir(a.run) / "crm_diff.json", dump(diff))
    led.db.execute("UPDATE crm_proposals SET status='superseded' WHERE run_id=? AND status='proposed' AND diff_hash<>?",
                   (a.run, diff["diff_hash"]))
    led.db.execute("INSERT OR IGNORE INTO crm_proposals VALUES(?,?,?,?,?)",
                   (diff["diff_hash"], a.run, crmlib.canonical(diff), "proposed", now()))
    led.audit("crm-propose", {"run": a.run, "diff_hash": diff["diff_hash"], "ops": len(diff["ops"])})
    return {"diff_hash": diff["diff_hash"], "ops": len(diff["ops"]), "excluded": excluded, "file": str(led.run_dir(a.run) / "crm_diff.json"),
            "next": "review the diff; apply only with: crm-apply --run %s --approve %s" % (a.run, diff["diff_hash"])}


def cmd_crm_apply(led, a):
    path = led.run_dir(a.run) / "crm_diff.json"
    if not path.exists():
        raise Invalid("No crm_diff.json for run %s: run crm-propose first." % a.run)
    diff = json.loads(path.read_text(encoding="utf-8"))
    if crmlib.diff_hash(diff) != diff.get("diff_hash"):
        raise Invalid("crm_diff.json was edited after it was proposed; re-run crm-propose.")
    if a.approve != diff["diff_hash"]:
        raise Invalid("Approval hash %s does not match the reviewed diff (%s). Nothing written." % (a.approve, diff["diff_hash"]))
    prop = led.one("SELECT * FROM crm_proposals WHERE diff_hash=?", (a.approve,))
    if not prop or prop["run_id"] != a.run:
        raise Invalid("No proposal %s for run %s." % (a.approve, a.run))
    try:
        applied, skipped = crmlib.apply_diff(led.crm, diff)
    except crmlib.CRMError as e:
        raise Invalid(str(e))
    for op in applied:
        led.db.execute("INSERT INTO crm_writes VALUES(?,?,?,?,?,?)", (a.approve, op["domain"], op["op"],
                       json.dumps(op["before"]), json.dumps(op["after"]), now()))
    led.db.execute("UPDATE crm_proposals SET status='applied' WHERE diff_hash=?", (a.approve,))
    led.audit("crm-apply", {"run": a.run, "diff_hash": a.approve, "applied": [o["domain"] for o in applied], "skipped": skipped})
    return {"backend": "local", "applied": len(applied), "already_applied": len(skipped)}


# ---------------------------------------------------------------- labels and the learning loop
def feedback_md(led):
    lines = ["# Feedback — %s" % led.target, "", "Generated by tools/desk.py from human labels. Do not edit.", "",
             "A human label overrides a synthetic one for learning; the synthetic one stays here as history.", "",
             "| Domain | Label | Reason | Synthetic | Reviewer | Run | Note |", "|---|---|---|---|---|---|---|"]
    for r in led.q("SELECT * FROM labels ORDER BY id"):
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["domain"], r["label"], r["reason_code"], "yes (role-played)" if r["synthetic"] else "no",
            r["reviewer"] or ("-" if r["synthetic"] else "unknown"), r["run_id"] or "-",
            ("concern (%s): " % r["concern_theme"] if r["concern_theme"] else "") + (r["note"] or "").replace("|", "/")))
    skips = led.q("SELECT * FROM review_skips ORDER BY id")
    lines += ["", "## Not sure (skips, not labels)", ""]
    if skips:
        lines += ["| Domain | Run | Reviewer | Note | Source |", "|---|---|---|---|---|"]
        for r in skips:
            lines.append("| %s | %s | %s | %s | %s |" % (r["domain"], r["run_id"], r["reviewer"], (r["note"] or "").replace("|", "/"),
                                                      "restored from chat" if r["restored_from_chat"] else "quick review"))
    else:
        lines.append("- none")
    write(led.dir / "FEEDBACK.md", "\n".join(lines) + "\n")


def cmd_label(led, a):
    domain = registrable(a.domain)
    if not domain or not led.one("SELECT 1 FROM accounts WHERE domain=?", (domain,)):
        raise Invalid("Unknown account %s." % a.domain)
    reasons = review_config(active_rules(led))["reasons"]
    if a.reason not in reasons[a.label]:
        raise Invalid("%s reasons: %s" % (a.label, ", ".join(reasons[a.label])))
    return record_label(led, domain, a.label, a.reason, a.note, bool(a.synthetic), getattr(a, "reviewer", None),
                        getattr(a, "run", None))


def check_reviewer(name):
    """A reviewer is a short display name and nothing else (no email, phone or URL)."""
    name = (name or "").strip()
    p = []
    if not name:
        p.append("a human label needs --reviewer <name> (asked once per review session)")
    elif len(name) > 60 or re.search(r"https?://|@|\d{6,}", name):
        p.append("reviewer must be a short name only: no email, phone number or URL")
    return name, p


def record_label(led, domain, label, reason, note, synthetic, reviewer=None, run_id=None, concern_theme=None):
    reasons = review_config(active_rules(led))["reasons"]
    if reason not in reasons[label]:
        raise Invalid("%s reasons: %s" % (label, ", ".join(reasons[label])))
    problems = personal_data_problems(note or "", "note")
    if not synthetic:
        reviewer, rp = check_reviewer(reviewer)
        problems += rp
    if problems:
        raise Invalid(problems)
    if run_id:
        led.run(run_id)
    else:
        scored = {r["run_id"] for r in led.q("SELECT run_id FROM scores WHERE domain=?", (domain,))}
        runs = [r["run_id"] for r in led.ordered_runs() if r["run_id"] in scored]
        run_id = runs[-1] if runs else None
    post = posting_for(led, run_id, domain) if run_id else {}
    if concern_theme and (label != "keep" or synthetic or not note):
        raise Invalid("a concern theme goes only with a human keep that has a one-line concern")
    led.db.execute("INSERT INTO labels(domain, label, reason_code, note, synthetic, run_id, created_at, reviewer, source_url, page_sha256, "
                   "concern_theme) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (domain, label, reason, note, 1 if synthetic else 0, run_id, now(),
                                                   None if synthetic else reviewer, post.get("source_url"), post.get("page_sha256"),
                                                   concern_theme))
    feedback_md(led)
    led.audit("label", {"domain": domain, "label": label, "reason": reason, "synthetic": synthetic, "run": run_id,
                        "reviewer": None if synthetic else reviewer, "source_url": post.get("source_url"),
                        "page_sha256": post.get("page_sha256"), **({"concern_theme": concern_theme} if concern_theme else {})})
    return {"domain": domain, "label": label, "reason": reason, "synthetic": synthetic, "run": run_id,
            **({"concern_theme": concern_theme} if concern_theme else {}),
            "reviewer": None if synthetic else reviewer, "source_url": post.get("source_url"), "page_sha256": post.get("page_sha256")}


def latest_labels(led):
    """One label per account for learning: the latest HUMAN label if there is one, else the latest synthetic one.
    A later synthetic label never overrides a human one; every label stays in the table and FEEDBACK.md as history."""
    out = {}
    for r in led.q("SELECT * FROM labels ORDER BY id"):
        cur = out.get(r["domain"])
        if cur and not cur["synthetic"] and r["synthetic"]:
            continue
        out[r["domain"]] = dict(r)
    return out


def latest_score(led, domain):
    """The account's score row in the most recent run that scored it (runs in UTC order, same-day runs by creation)."""
    rows = {r["run_id"]: r for r in led.q("SELECT * FROM scores WHERE domain=?", (domain,))}
    for r in reversed(led.ordered_runs()):
        if r["run_id"] in rows:
            return rows[r["run_id"]]
    return None


# Repeated themes in "not sure" / reject notes, shown to a human as HINTS only (never proposals, never applied).
NOTE_THEMES = {
    "phone_first": (r"\bphone\b|cold[- ]call|calling", "Outbound is phone-led: consider a fit rule or penalty for phone-first teams "
                                                       "(lemlist's strength is multichannel sequences)."),
    "no_email_sequences": (r"no (email )?sequences|not sequences|no email", "Notes say the team doesn't run email sequences: consider "
                                                                          "requiring email/sequence evidence for outbound_motion."),
    "size_unknown": (r"size unknown|unknown size|team size", "Size was the open question: consider a size lookup before review."),
    "social_selling": (r"\bsocial\b", "Social-led outreach mentioned: check multichannel_need covers it."),
    "sdr_supports_aes": (r"support(ing)? (the )?aes?|sdr team", "SDR team feeding AEs: an established sales team (possibly larger than 2-20 sellers)."),
}


def note_hints(led):
    notes = [(r["domain"], r["note"], "not sure") for r in led.q("SELECT domain, note FROM review_skips WHERE note IS NOT NULL ORDER BY id")]
    notes += [(r["domain"], r["note"], "reject " + r["reason_code"]) for r in led.q(
        "SELECT domain, note, reason_code FROM labels WHERE synthetic=0 AND label='reject' AND note IS NOT NULL ORDER BY id")]
    hints = []
    for theme, (rx, text) in review_config(active_rules(led))["themes"].items():
        hit = [(d, n, k) for d, n, k in notes if re.search(rx, n or "", re.I)]
        if len({d for d, _, _ in hit}) >= 2:
            hints.append({"theme": theme, "candidate_rule": text, "domains": sorted({d for d, _, _ in hit}),
                          "notes": ["%s (%s): %s" % (d, k, n) for d, n, k in hit]})
    return hints


def cmd_propose_rules(led, a):
    """Proposals from labels. Human labels outrank synthetic ones (latest_labels). Every proposal records how many human and
    synthetic labels it rests on; mostly-synthetic ones are low_confidence and listed separately. A proposal whose preview
    replay would drop a labelled keep is withheld (never offered). One that would lift a labelled reject over the attention
    line is offered with a warning, and apply-rule refuses it unless a person passes --override."""
    rules = led.rules()
    labels = latest_labels(led)
    thr = Decimal(str(rules["score"]["attention_threshold"]))
    min_n = 2
    proposals = []
    rejects = {}
    for d, l in labels.items():
        if l["label"] == "reject":
            rejects.setdefault(l["reason_code"], []).append(d)
    big = []
    for d in rejects.get("too_large", []):
        for e in led.q("SELECT value, quote FROM evidence WHERE domain=? AND kind='class' AND code='size_statement' AND superseded=0", (d,)):
            big.append((d, json.loads(e["value"] or "{}")))
    big_domains = sorted({d for d, _ in big})
    if len(big_domains) >= min_n and not any(r["id"] == "size_large" for r in rules["fit"]["rules"]):
        totals = []
        for d in big_domains:
            row = latest_score(led, d)
            if row and row["status"] == "ranked":
                totals.append(Decimal(row["total"]))
        over = max([t - thr for t in totals], default=Decimal(0))
        points = -max(10, int(over.to_integral_value(rounding=ROUND_HALF_UP)) + 1)
        proposals.append({"change": "add_fit_rule", "basis": big_domains, "rule": {"id": "size_large", "points": points, "min_headcount": 201,
                          "enterprise_customers": True,
                          "test": "Page states more than 200 staff, or names Fortune/top-100-style customers (size_statement evidence)."},
                          "why": "%d accounts rejected as too_large have a quoted size statement (%s); the smallest penalty that takes "
                                 "every one of them below the %s line is %d (minimum 10)" % (
                                     len(big_domains), ", ".join(big_domains), rules["score"]["attention_threshold"], points)})
    for code in ("staffing_on_behalf", "competitor_or_adjacent_vendor", "known_public_customer", "too_large", "not_b2b"):
        if code == "too_large" and big_domains:
            continue  # a general size rule is proposed instead of a domain list
        ds = sorted(d for d in rejects.get(code, []) if d not in rules.get("exclusions_by_domain", {}))
        if len(ds) >= min_n:
            proposals.append({"change": "add_exclusion_domains", "code": code, "domains": ds, "basis": ds,
                              "why": "%d accounts rejected as %s" % (len(ds), code)})
    weak = rejects.get("weak_fit", [])
    keeps = [d for d, l in labels.items() if l["label"] == "keep"]
    if len(weak) >= min_n:
        fits = [Decimal(latest_score(led, d)["fit"]) for d in weak if latest_score(led, d)]
        new = min(int(max(fits)) + 1, rules["fit"]["max_points"])
        if new > rules["fit"]["thresholds"]["min_fit_to_rank"]:
            proposals.append({"change": "set_threshold", "key": "min_fit_to_rank", "from": rules["fit"]["thresholds"]["min_fit_to_rank"],
                              "to": new, "basis": sorted(weak), "why": "%d accounts rejected as weak_fit had fit <= %s" % (len(weak), max(fits))})
    # keep-driven: human keeps below the attention line say the line is too strict (CP6 review)
    run_id = latest_scored_run(led)
    below = []
    for d, l in labels.items():
        if l["label"] != "keep" or l["synthetic"]:
            continue
        row = led.one("SELECT * FROM scores WHERE run_id=? AND domain=?", (run_id, d))
        if row and row["status"] == "ranked" and Decimal(row["total"]) < thr:
            below.append((Decimal(row["total"]), d))
    if len(below) >= 3:
        low = min(t for t, _ in below)
        to = int(low) if Decimal(int(low)) < low else int(low) - 1   # just below the lowest kept score
        proposals.append({"change": "set_attention", "from": int(thr) if thr == int(thr) else str(thr), "to": to,
                          "basis": sorted(d for _, d in below),
                          "why": "%d human keeps sit below the %s line in run %s (lowest %s: %s); lowering the line to %d puts them all above it"
                                 % (len(below), thr, run_id, low, ", ".join("%s %s" % (d, t) for t, d in sorted(below, reverse=True)), to)})
    by_type, ignored = {}, {}
    for d, l in labels.items():
        row = latest_score(led, d)
        if not row:
            continue
        if l["label"] == "reject" and l["reason_code"] not in SIGNAL_REJECT_REASONS:
            sk = led.one("SELECT k.reason_code FROM skeptic k JOIN runs r USING(run_id) WHERE k.domain=? AND k.reason_code IS NOT NULL "
                         "ORDER BY r.run_date DESC, r.created_at DESC LIMIT 1", (d,))
            if not (sk and sk["reason_code"] in SKEPTIC_SIGNAL_CODES):
                ignored[d] = l["reason_code"]
                continue  # a size/fit reject says nothing about the signal (CP4 review fix 4)
        types = {s["type"] for s in json.loads(row["breakdown"])["signals"] if Decimal(s.get("counted") or "0") > 0}
        for t in types:
            by_type.setdefault(t, []).append((l["label"], d))
    rates = {}
    for t, ls in sorted(by_type.items()):
        keep = sum(1 for x, _ in ls if x == "keep")
        rates[t] = {"labelled": len(ls), "keep": keep}
        w = rules["signals"]["types"][t]["weight"]
        if len(ls) >= 3 and keep / len(ls) < 0.5:
            new = max(1, int(r1(Decimal(w) * Decimal(keep) / Decimal(len(ls))).to_integral_value(rounding=ROUND_HALF_UP)))
            if new != w:
                proposals.append({"change": "set_weight", "signal_type": t, "from": w, "to": new, "basis": sorted(d for _, d in ls),
                                  "why": "%d of %d labelled accounts with this signal were kept" % (keep, len(ls))})
    proposals += softening_proposals(led, rules, labels, min_n)
    saved, low_conf, withheld = [], [], []
    for p in proposals:
        hum = sum(1 for d in p["basis"] if d in labels and not labels[d]["synthetic"])
        syn = sum(1 for d in p["basis"] if d in labels and labels[d]["synthetic"])
        p["labels_basis"] = "based on %d human / %d synthetic label%s" % (hum, syn, "" if hum + syn == 1 else "s")
        p["human_labels"], p["synthetic_labels"] = hum, syn
        p["low_confidence"] = syn > hum
        new = apply_change(rules, dict(p, id="preview"))
        flips, violations = replay(led, run_id, rules, new)
        drops = [v for v in violations if "would be lifted" not in v]
        lifts = [v for v in violations if "would be lifted" in v]
        p["preview"] = {"run": run_id, "flips": flips, "violations": violations}
        if drops:
            withheld.append({"change": p["change"], "why": p["why"], "labels_basis": p["labels_basis"], "would_drop_keeps": drops})
            continue  # never offered: it would drop a labelled keep (keep check before proposing; the guard stays as 2nd line)
        if lifts:
            p["warnings"] = lifts   # offered, but apply-rule refuses it unless --override "<reason>" (a person decides)
        p["id"] = "p_" + digest([rules["_version"], {k: v for k, v in p.items() if k != "preview"}])[:8]
        p["base_version"] = rules["_version"]
        p["status"] = "proposed"
        write(led.dir / "proposals" / (p["id"] + ".json"), dump(p))
        (low_conf if p["low_confidence"] else saved).append(p)
    return {"proposals": saved, "low_confidence": low_conf, "withheld": withheld, "hints_from_notes": note_hints(led),
            "confirmation_rates": rates, "rejects_not_counted_against_signals": ignored,
            "note": "proposals are never applied automatically; human labels outrank synthetic ones; hints are for a human to "
                    "consider and are never applied"}


def penalty_points(rules, pid):
    for x in rules["fit"].get("penalties", []) + [r for r in rules["fit"]["rules"] if r.get("points", 0) < 0]:
        if x["id"] == pid:
            return x["points"]
    return None


def softening_proposals(led, rules, labels, min_n=2):
    """'keep but' learning: when >= 2 accounts kept by a person carry the same concern theme, and that theme is tied to a
    penalty (quick_review.note_themes.<theme>.penalties, or a penalty whose id or group is the theme's name) that fired on at
    least one of them, propose halving that penalty. A proposal only: replayed, never applied without apply-rule."""
    cfg = review_config(rules)
    pens = rules["fit"].get("penalties", []) + [r for r in rules["fit"]["rules"] if r.get("points", 0) < 0]
    by_theme = {}
    for d, l in labels.items():
        if l["label"] == "keep" and not l["synthetic"] and l.get("concern_theme") and l["concern_theme"] != "other":
            by_theme.setdefault(l["concern_theme"], []).append(d)
    out = []
    for theme, ds in sorted(by_theme.items()):
        if len(ds) < min_n:
            continue
        linked = set(cfg["theme_penalties"].get(theme, [])) | {x["id"] for x in pens if theme in (x["id"], x.get("group"))}
        for x in pens:
            if x["id"] not in linked or x["points"] >= -1:
                continue
            fired = []
            for d in ds:
                row = latest_score(led, d)
                items = json.loads(row["breakdown"]).get("fit_items", []) if row else []
                if any(i.get("rule") == x["id"] and i.get("counted", True) for i in items):
                    fired.append(d)
            if not fired:
                continue
            to = -max(1, abs(x["points"]) // 2)
            out.append({"change": "soften_penalty", "penalty": x["id"], "from": x["points"], "to": to, "theme": theme,
                        "basis": sorted(ds), "penalty_fired_on": sorted(fired),
                        "why": "%d accounts were kept by a person with the concern '%s' (%s); %s fired on %s. Halving it (%d -> %d) "
                               "keeps the penalty but weighs it less" % (len(ds), theme, ", ".join(sorted(ds)), x["id"],
                                                                         ", ".join(sorted(fired)), x["points"], to)})
    return out


def cmd_supersede(led, a):
    """Mark proposals superseded so they cannot be approved by mistake (apply-rule refuses them). Files are kept."""
    done = []
    for pid in a.ids:
        path = led.dir / "proposals" / (pid + ".json")
        if not path.exists():
            raise Invalid("No proposal %s." % pid)
        p = json.loads(path.read_text(encoding="utf-8"))
        if p.get("applied_as"):
            raise Invalid("%s was applied as v%s; it cannot be superseded." % (pid, p["applied_as"]))
        p["status"], p["superseded_reason"], p["superseded_at"] = "superseded", a.reason, now()
        write(path, dump(p))
        done.append(pid)
    led.audit("proposals-superseded", {"ids": done, "reason": a.reason})
    return {"superseded": done}


def cmd_propose(led, a):
    """Record a requested rule change (e.g. from a reviewer) as a proposal; it is applied only via apply-rule + replay."""
    rules = led.rules()
    p = json.loads(Path(a.file).read_text(encoding="utf-8"))
    if p.get("change") not in ("tool_tiers", "set_weight", "set_threshold", "add_exclusion_domains", "add_fit_rule",
                               "tool_evidence", "size_exclusion", "set_attention", "set_tiers", "soften_penalty"):
        raise Invalid("Unknown change type.")
    for k in ("why", "requested_by"):
        if not (p.get(k) or "").strip():
            raise Invalid("A requested change needs '%s'." % k)
    if p["change"] == "tool_tiers":
        known = {t.lower() for t in competitor_tools(rules)}
        if not p.get("smb") or not p.get("enterprise") or {t.lower() for t in p["smb"] + p["enterprise"]} - known - {"reply.io"}:
            raise Invalid("tool_tiers needs smb and enterprise lists drawn from the current tool list.")
    apply_change(rules, dict(p, id="check"))
    p["base_version"] = rules["_version"]
    p["id"] = "p_" + digest([rules["_version"], {k: v for k, v in p.items() if k != "id"}])[:8]
    write(led.dir / "proposals" / (p["id"] + ".json"), dump(p))
    return {"proposal": p["id"], "note": "apply with: apply-rule %s (runs a replay first)" % p["id"]}


def apply_change(rules, p):
    new = copy.deepcopy({k: v for k, v in rules.items() if not k.startswith("_")})
    if p["change"] == "add_exclusion_domains":
        new.setdefault("exclusions_by_domain", {}).update({d: p["code"] for d in p["domains"]})
    elif p["change"] == "set_threshold":
        new["fit"]["thresholds"][p["key"]] = p["to"]
    elif p["change"] == "set_weight":
        new["signals"]["types"][p["signal_type"]]["weight"] = p["to"]
    elif p["change"] == "add_fit_rule":
        if p["rule"]["id"] not in LEARNED_FIT_RULES:
            raise Invalid("Only learned fit rules (%s) can be added." % ", ".join(LEARNED_FIT_RULES))
        new["fit"]["rules"] = [r for r in new["fit"]["rules"] if r["id"] != p["rule"]["id"]] + [p["rule"]]
    elif p["change"] == "tool_evidence":
        tn = new["signals"]["types"]["tool_named"]
        es = p["evidence_strength"]
        for k in ("company_use_patterns", "requirement_patterns"):
            if not es.get(k):
                raise Invalid("tool_evidence needs %s" % k)
            for pat in es[k]:
                re.compile(pat)
        if not 0 <= es.get("requirement_factor", -1) <= 1:
            raise Invalid("requirement_factor must be between 0 and 1")
        tn["evidence_strength"] = es
        for t in p.get("add_smb", []):
            if t not in tn["tiers"]["smb"]:
                tn["tiers"]["smb"].append(t)
            if t not in tn["tools"]:
                tn["tools"].append(t)
        dom = [x for x in new["exclusions_before_scoring"] if x["code"] == "competitor_or_adjacent_vendor"][0]
        for d in p.get("add_competitor_domains", []):
            if d not in dom["named_domains"]:
                dom["named_domains"].append(d)
        tn["rule"] = tn.get("rule", "") + (" Evidence strength (%s): full bonus only when the tools line shows company use; "
                                           "a candidate-requirement line gives x%s; a list that names an enterprise suite gives "
                                           "0 SMB bonus and enterprise_stack." % (p["id"], es["requirement_factor"]))
    elif p["change"] == "set_tiers":
        thr = Decimal(str(new["score"]["attention_threshold"]))
        if not (0 < Decimal(str(p["look_threshold"])) < thr):
            raise Invalid("look_threshold must be below the attention line (%s)" % thr)
        new["score"]["tiers"] = {"look_threshold": p["look_threshold"], "exclude_human_rejects": bool(p.get("exclude_human_rejects", True)),
                                 "show_not_sure_notes": bool(p.get("show_not_sure_notes", True)),
                                 "crm": "worth attention + human-kept worth-a-look accounts; verified domains only; any reject label excluded",
                                 "from": p["id"]}
    elif p["change"] == "set_attention":
        new["score"]["attention_threshold"] = p["to"]
    elif p["change"] == "soften_penalty":
        cur = penalty_points(new, p.get("penalty"))
        if cur is None:
            raise Invalid("soften_penalty: no penalty %s in the active rules" % p.get("penalty"))
        if not isinstance(p.get("to"), int) or not cur < p["to"] < 0:
            raise Invalid("soften_penalty: 'to' must be a negative whole number smaller in size than %d" % cur)
        for x in new["fit"].get("penalties", []) + new["fit"]["rules"]:
            if x["id"] == p["penalty"]:
                x["points"] = p["to"]
    elif p["change"] == "size_exclusion":
        if not isinstance(p.get("min_headcount"), int) or p["min_headcount"] < 201:
            raise Invalid("size_exclusion needs an integer min_headcount above the size_large threshold")
        new["fit"]["size_exclusion"] = {"min_headcount": p["min_headcount"], "reason_code": "too_large",
                                        "test": "Page states at least %d staff (size_statement evidence): dropped as too_large." % p["min_headcount"],
                                        "from": p["id"]}
    elif p["change"] == "tool_tiers":
        tn = new["signals"]["types"]["tool_named"]
        tn["tiers"] = {"smb": p["smb"], "enterprise": p["enterprise"]}
        tn["tools"] = p["smb"] + p["enterprise"]
        tn["rule"] = tn.get("rule", "") + " Tiered (%s): SMB tools add the bonus; enterprise suites add 0 and an enterprise_stack note." % p["id"]
    else:
        raise Invalid("Unknown change type %s" % p["change"])
    return new


def replay(led, run_id, old, new):
    a, b = evaluate(led, run_id, old), evaluate(led, run_id, new)
    labels = latest_labels(led)
    thr = Decimal(str(new["score"]["attention_threshold"]))
    thr0 = Decimal(str(old["score"]["attention_threshold"]))   # the line itself can move (set_attention)
    flips, violations = [], []

    hum, _ = human_verdicts(led)
    tiered = bool(old["score"].get("tiers") or new["score"].get("tiers"))

    def side(r, t, rules_):   # when the line moves or tiers exist, say where the account sits
        if r["status"] != "ranked":
            return ""
        if tiered:
            return " · " + TIER_TEXT[tier_of(r["status"], r["total"], r["domain"], rules_, hum)]
        return "" if thr0 == thr else (" (above the %s line)" % t if r["total"] >= t else " (below the %s line)" % t)

    def tiers_differ(x, y):
        return tier_of(x["status"], x["total"], x["domain"], old, hum) != tier_of(y["status"], y["total"], y["domain"], new, hum)
    for d in sorted(set(labels) & set(a)):
        x, y = a[d], b[d]
        crossed = (x["status"] == "ranked" and y["status"] == "ranked" and ((x["total"] >= thr0) != (y["total"] >= thr) or tiers_differ(x, y)))
        if x["status"] != y["status"] or crossed or x["total"] != y["total"]:
            f = {"domain": d, "label": labels[d]["label"], "synthetic": bool(labels[d]["synthetic"]),
                 "before": "%s %s%s%s" % (x["status"], x["total"], " (" + x["reason"] + ")" if x["reason"] else "", side(x, thr0, old)),
                 "after": "%s %s%s%s" % (y["status"], y["total"], " (" + y["reason"] + ")" if y["reason"] else "", side(y, thr, new)),
                 "flip": x["status"] != y["status"] or crossed}
            flips.append(f)
            tag = " (synthetic label)" if labels[d]["synthetic"] else " (human label)"
            if labels[d]["label"] == "keep" and x["status"] == "ranked" and y["status"] != "ranked":
                violations.append(d + tag)
            tx = tier_of(x["status"], x["total"], d, old, hum)
            ty = tier_of(y["status"], y["total"], d, new, hum)
            if labels[d]["label"] == "reject" and ty == "attention" and tx != "attention":
                violations.append(d + tag + ": a reject would be lifted above the line")
            elif labels[d]["label"] == "reject" and ty == "look" and tx not in ("attention", "look"):
                violations.append(d + tag + ": a reject would be lifted into worth a look")
    for d in sorted(set(a) - set(labels)):
        x, y = a[d], b[d]
        crossed = (x["status"] == "ranked" and y["status"] == "ranked" and ((x["total"] >= thr0) != (y["total"] >= thr) or tiers_differ(x, y)))
        near = x["total"] != y["total"] and max(x["total"], y["total"]) >= thr - 10 and "ranked" in (x["status"], y["status"])
        if x["status"] != y["status"] or crossed or near:
            flips.append({"domain": d, "label": "(unlabelled)", "synthetic": False, "unlabelled": True,
                          "before": "%s %s%s%s" % (x["status"], x["total"], " (" + x["reason"] + ")" if x["reason"] else "", side(x, thr0, old)),
                          "after": "%s %s%s%s" % (y["status"], y["total"], " (" + y["reason"] + ")" if y["reason"] else "", side(y, thr, new)),
                          "flip": x["status"] != y["status"] or crossed, "why": "; ".join(n for r in y["signals"] for n in r["notes"] if "tool" in n or "enterprise" in n)
                          or "; ".join(y["notes"][:1])})
    return flips, violations


def flip_table(flips):
    """Labelled accounts first (the guard reads these), then unlabelled accounts whose status or 50-line side changes."""
    out = ["| Account | Label | Before | After | Flip |", "|---|---|---|---|---|"]
    lab = [f for f in flips if not f.get("unlabelled")]
    for f in lab:
        out.append("| %s | %s%s | %s | %s | %s |" % (f["domain"], f["label"], " (synthetic)" if f["synthetic"] else "", f["before"],
                                                  f["after"], "**yes**" if f["flip"] else "score only"))
    if not lab:
        out.append("| (no labelled account changes) | | | | |")
    unl = [f for f in flips if f.get("unlabelled")]
    out += ["", "Unlabelled accounts that change status, cross the attention line, or move within 10 points of it "
                "(not used by the refusal guard):", ""]
    if unl:
        out += ["| Account | Before | After | Flip | Why |", "|---|---|---|---|---|"]
        out += ["| %s | %s | %s | %s | %s |" % (f["domain"], f["before"], f["after"], "**yes**" if f["flip"] else "score only",
                                              (f.get("why") or "").replace("|", "/")) for f in unl]
    else:
        out.append("- none")
    return out


def latest_scored_run(led):
    scored = {r["run_id"] for r in led.q("SELECT DISTINCT run_id FROM scores")}
    runs = [r for r in led.ordered_runs() if r["run_id"] in scored]
    live = [r for r in runs if not r["fixture"]] or runs
    if not live:
        raise Invalid("No scored run to replay.")
    return live[-1]["run_id"]


def cmd_skeptic_basis(led, a):
    """One-off backfill for verdicts saved before CP5: record the posting URLs and cleaned-page sha256 a verdict was made on,
    only where every page it covers was saved in that run or earlier (so the verdict really was made on that page)."""
    man = full_page_snapshots(led)
    order = [r["run_id"] for r in led.ordered_runs()]
    done, skipped = [], []
    for k in led.q("SELECT * FROM skeptic WHERE basis IS NULL ORDER BY run_id, domain"):
        snaps = {s["snapshot"] for s in led.q("SELECT snapshot FROM signals WHERE domain=? AND quote IS NOT NULL", (k["domain"],))}
        runs = [man[x]["run"] for x in snaps if x in man]
        ok = snaps and len(runs) == len(snaps) and all(r in order and order.index(r) <= order.index(k["run_id"]) for r in runs)
        if not ok:
            skipped.append(k["domain"] + "@" + k["run_id"])
            continue
        led.db.execute("UPDATE skeptic SET basis=? WHERE run_id=? AND domain=?", (json.dumps(posting_basis(led, k["domain"])), k["run_id"], k["domain"]))
        done.append(k["domain"] + "@" + k["run_id"])
    led.audit("skeptic-basis-backfill", {"set": done, "skipped": skipped})
    return {"set": len(done), "skipped": skipped}


def cmd_replay(led, a):
    """Re-check a recorded version change (no rules are written): replay vFROM vs vTO on the latest scored run."""
    old, new = led.rules(a.from_v), led.rules(a.to_v)
    run = a.run or latest_scored_run(led)
    flips, violations = replay(led, run, old, new)
    lines = ["# Replay re-check: v%d -> v%d on run %s (no rules written)" % (a.from_v, a.to_v, run), "",
             "Reason for re-check: %s" % a.reason, ""]
    if any(l["synthetic"] for l in latest_labels(led).values()):
        lines += ["**Labels used here are synthetic labels (role-played from evidence); not a human review.**", ""]
    lines += flip_table(flips)
    path = led.run_dir(run) / ("replay-v%d-v%d-recheck.md" % (a.from_v, a.to_v))
    write(path, "\n".join(lines) + "\n")
    return {"report": str(path), "flips": flips, "would_drop_confirmed_keeps": violations}


def cmd_replay_proposal(led, a):
    """Replay a proposal without applying it: flips and guard result, written to runs/<run>/replay-preview-<id>.md."""
    path = led.dir / "proposals" / (a.proposal + ".json")
    if not path.exists():
        raise Invalid("No proposal %s." % a.proposal)
    p = json.loads(path.read_text(encoding="utf-8"))
    old = led.rules()
    if p.get("base_version") != old["_version"]:
        raise Invalid("Proposal was made against v%s but v%d is active." % (p.get("base_version"), old["_version"]))
    run_id = a.run or latest_scored_run(led)
    new = apply_change(old, p)
    flips, violations = replay(led, run_id, old, new)
    L = ["# Replay preview: proposal %s (%s) on run %s" % (a.proposal, p["change"], run_id), "",
         "**Preview only: no rules written, nothing applied.** Status: %s." % p.get("status", "proposed"), "",
         "Why: %s." % p["why"], "", "Requested by: %s." % p.get("requested_by", "propose-rules (from labels)"), ""]
    if any(l["synthetic"] for l in latest_labels(led).values()):
        L += ["Labels include synthetic labels (role-played from evidence); human labels outrank them.", ""]
    L += ["Guard: %s." % ("; ".join(violations) if violations else "nothing dropped or lifted; apply-rule would not refuse"), ""]
    L += flip_table(flips)
    out = led.run_dir(run_id) / ("replay-preview-%s.md" % a.proposal)
    write(out, "\n".join(L) + "\n")
    return {"proposal": a.proposal, "run": run_id, "flips": flips, "would_drop_or_lift": violations, "report": str(out), "applied": False}


def cmd_apply_rule(led, a):
    path = led.dir / "proposals" / (a.proposal + ".json")
    if not path.exists():
        raise Invalid("No proposal %s." % a.proposal)
    p = json.loads(path.read_text(encoding="utf-8"))
    if p.get("status") in ("superseded", "withheld"):
        raise Invalid("Proposal %s is %s (%s); it cannot be applied." % (a.proposal, p["status"], p.get("superseded_reason", "")))
    old = led.rules()
    if p["base_version"] != old["_version"]:
        raise Invalid("Proposal was made against v%d but v%d is active; run propose-rules again." % (p["base_version"], old["_version"]))
    run_id = latest_scored_run(led)
    new = apply_change(old, p)
    new["_version"] = old["_version"] + 1
    flips, violations = replay(led, run_id, old, new)
    report = ["# Replay: v%d -> v%d on run %s" % (old["_version"], new["_version"], run_id), "",
              "Change: `%s`. Why: %s." % (json.dumps({k: v for k, v in p.items() if k in ("change", "code", "domains", "key", "signal_type", "from",
                                                                                         "to", "rule", "smb", "enterprise",
                                                                                         "evidence_strength", "add_smb",
                                                                                         "add_competitor_domains", "min_headcount", "penalty", "theme")}, ensure_ascii=False), p["why"]), "",
              "Requested by: %s." % p.get("requested_by", "propose-rules (from labels)"), ""] + (
              ["**Labels used here are synthetic labels (role-played from evidence); not a human review.**", ""]
              if any(l["synthetic"] for l in latest_labels(led).values()) else []) + flip_table(flips)
    if violations and not a.override:
        report += ["", "**Refused:** this change would drop confirmed keep(s): %s. Use --override \"<reason>\" to apply anyway." % ", ".join(violations)]
        write(led.run_dir(run_id) / ("replay-v%d-v%d-refused.md" % (old["_version"], new["_version"])), "\n".join(report) + "\n")
        raise Invalid("Refused: v%d would drop confirmed keep(s) %s. Re-run with --override \"<reason>\" if intended."
                      % (new["_version"], ", ".join(violations)))
    if violations:
        report += ["", "Override: %s (drops confirmed keep(s): %s)" % (a.override, ", ".join(violations))]
    v = save_rules(led, new, "From proposal %s: %s" % (a.proposal, p["why"]), a.override if violations else None)
    write(led.run_dir(run_id) / ("replay-v%d-v%d.md" % (old["_version"], v)), "\n".join(report) + "\n")
    p["applied_as"] = v
    write(path, dump(p))
    return {"rules_version": v, "flips": flips, "report": str(led.run_dir(run_id) / ("replay-v%d-v%d.md" % (old["_version"], v)))}


# ---------------------------------------------------------------- weekly diff and rendering
def changes_since(led, run_id, rules):
    prev = led.previous_run(run_id)
    cur = stored(led, run_id)
    if not prev:
        return {"previous": None, "items": [], "unchanged": 0}
    old = stored(led, prev["run_id"])
    thr = Decimal(str(rules["score"]["attention_threshold"]))
    new_sigs = {s["domain"] for s in led.q("SELECT domain FROM signals WHERE run_id=?", (run_id,))}
    items, unchanged = [], 0
    for d in sorted(cur):
        c, o = cur[d], old.get(d)
        ct = Decimal(c["total"])
        if o is None:
            if c["status"] == "ranked":
                items.append(("new_account", d, "new account, score %s" % c["total"]))
            else:
                unchanged += 1
            continue
        ot = Decimal(o["total"])
        if c["status"] == "ranked" and o["status"] == "ranked" and (ot >= thr) != (ct >= thr):
            items.append(("crossed_threshold", d, "score %s -> %s (%s the %s line)" % (o["total"], c["total"], "above" if ct >= thr else "below", thr)))
        elif o["status"] == "ranked" and c["reason_code"] in ("signal_expired", "stale_or_evergreen"):
            items.append(("signal_expired", d, "was ranked (%s); now %s" % (o["total"], c["reason_code"])))
        elif o["status"] == "not_evaluated" and c["status"] != "not_evaluated":
            items.append(("checked_now", d, "%s%s" % (c["status"], " (" + c["reason_code"] + ")" if c["reason_code"] else " " + c["total"])))
        elif o["status"] != c["status"]:
            items.append(("status_changed", d, "%s -> %s%s" % (o["status"], c["status"], " (" + c["reason_code"] + ")" if c["reason_code"] else "")))
        elif d in new_sigs and c["status"] == "ranked":
            items.append(("new_signal", d, "new signal on a known account; score %s -> %s" % (o["total"], c["total"])))
        else:
            unchanged += 1
    return {"previous": prev["run_id"], "items": items, "unchanged": unchanged}


REASON_TEXT = {
    "self": "lemlist itself", "competitor_or_adjacent_vendor": "competitor or sells outbound/sales-data tooling",
    "known_public_customer": "already a public lemlist customer", "staffing_on_behalf": "staffing firm posting for an unnamed client",
    "title_false_positive": "job title is not a sales role", "blocked_domain_host": "only domain is a press/job-board host",
    "company_unresolved": "no identifiable company", "stale_or_evergreen": "evergreen or very old posting",
    "signal_expired": "every signal is older than its max age", "below_fit_threshold": "fit too low (or leader-only below the gate)",
    "no_verified_signal": "no signal with a verified quote", "duplicate_merged": "same posting seen twice (merged)",
    "too_large": "too large (human label)", "not_b2b": "not B2B (human label)",
}


def desk_data(led, run_id, rules=None):
    rules = rules or led.rules(led.run(run_id)["rule_version"])
    sc = render_gate(led, run_id, rules)
    run = led.run(run_id)
    accts = {r["domain"]: dict(r) for r in led.q("SELECT * FROM accounts")}
    angles = {r["domain"]: dict(r) for r in led.q("SELECT * FROM angles WHERE run_id=?", (run_id,))}
    skept = load_state(led, run_id)["skeptic"]
    drops = [dict(r) for r in led.q("SELECT * FROM candidate_drops WHERE run_id=? ORDER BY reason_code, name, title", (run_id,))]
    entries = json.loads(run["credits_json"])
    prop = led.one("SELECT * FROM crm_proposals WHERE run_id=? ORDER BY created_at DESC LIMIT 1", (run_id,))
    return rules, sc, run, accts, angles, skept, drops, entries, prop


def account_view(d, r, accts, angles, hooks):
    bd = r["breakdown"]
    sigs = [s for s in bd["signals"] if Decimal(s.get("counted") or "0") > 0]
    top = sorted(sigs, key=lambda s: (-Decimal(s["counted"]), s["id"]))
    parts = []
    for s in top[:2]:
        when = "undated" if not s["posted_date"] else ("posted today" if s["age_days"] == 0 else "posted %s d ago" % s["age_days"])
        label = signal_label(s["type"])
        line = "%s: %s, %s" % (label, s["title"] or s["type"], when)
        if s.get("tool_hits"):
            line += "; names " + ", ".join(s["tool_hits"])
        if s.get("enterprise_stack"):
            line += "; enterprise stack: " + ", ".join(s["enterprise_stack"])
        parts.append(line)
    why = " · ".join(parts) or "-"
    if bd.get("mentions_lemlist"):
        why += " · mentions lemlist"
    a = angles.get(d, {})
    hook = hooks.get(d)
    if hook:
        why = "\u201c%s\u201d \u00b7 %s" % (norm(hook), why)
    return {"domain": d, "name": accts[d]["name"], "score": r["total"], "fit": r["fit"], "signal": r["signal"], "why": why,
            "fresh": r["freshest"] or "undated", "angle": a.get("angle_id", "-"), "angle_reason": a.get("reason", ""),
            "evidence": top[0]["source_url"] if top else "", "bd": bd, "rank": r["rank"], "domain_source": accts[d]["domain_source"]}


def breakdown_lines(v):
    order = FIT_RULES + LEARNED_FIT_RULES
    items = sorted(v["bd"]["fit_items"], key=lambda i: order.index(i["rule"]) if i["rule"] in order else len(order))
    out = ["fit %s = %s" % (v["fit"], " + ".join("%s %s" % (i["rule"], i["points"]) for i in items if i["counted"]) or "0")]
    for i in items:
        if not i["counted"]:
            out.append("%s: %s" % (i["rule"], i.get("note", "not counted")))
    for s in v["bd"]["signals"]:
        val = s.get("counted") or "0.0"
        bits = ["%s '%s'" % (s["type"], s["title"]), "date %s (%s)" % (s["posted_date"] or "unknown", s["precision"]),
                "state %s" % s["state"], "points %s" % val]
        if Decimal(s.get("tool_value") or "0") > 0 and Decimal(val) > 0:
            bits.append("tool_named +%s (%s)" % (s["tool_value"], ", ".join(s.get("tool_hits", []))))
        if s["notes"]:
            bits.append("; ".join(s["notes"]))
        out.append(" · ".join(bits))
    out += v["bd"]["notes"]
    out.append("signal %s · domain source: %s" % (v["signal"], v["domain_source"]))
    return out


def render_markdown(led, run_id, rules=None, preview=None):
    rules, sc, run, accts, angles, skept, drops, entries, prop = desk_data(led, run_id, rules)
    thr = Decimal(str(rules["score"]["attention_threshold"]))
    tiers = rules["score"].get("tiers")
    hum, doubts = human_verdicts(led)
    hooks = {}
    for h in led.q("SELECT domain, quote FROM evidence WHERE kind='hook' AND superseded=0 ORDER BY run_id, id"):
        hooks[h["domain"]] = h["quote"]
    views = [account_view(d, r, accts, angles, hooks) for d, r in sc.items() if r["status"] == "ranked"]
    views.sort(key=lambda v: v["rank"])
    for v in views:
        v["tier"] = tier_of("ranked", v["score"], v["domain"], rules, hum)
        if tiers and tiers.get("show_not_sure_notes") and v["domain"] in doubts:
            n = doubts[v["domain"]]
            v["why"] += " · **not sure** (%s): \u201c%s\u201d" % (n["reviewer"], n["note"])
        if v["domain"] in hum and hum[v["domain"]]["label"] == "keep" and hum[v["domain"]]["concern_theme"]:
            h = hum[v["domain"]]
            v["why"] += " · **kept, but** (%s, %s): \u201c%s\u201d" % (h["reviewer"] or "reviewer", h["concern_theme"],
                                                                     (h["note"] or "").replace("|", "/"))
    top = [v for v in views if v["tier"] == "attention"]
    look = [v for v in views if v["tier"] == "look"]
    rejected = [v for v in views if v["tier"] == "rejected_by_reviewer"]
    below = [v for v in views if v["tier"] == "below"]
    dropped = sorted([(d, r) for d, r in sc.items() if r["status"] == "dropped"], key=lambda x: (x[1]["reason_code"], x[0]))
    real_drops = [x for x in drops if x["reason_code"] != "duplicate_merged"]
    merged = [x for x in drops if x["reason_code"] == "duplicate_merged"]
    merged_sigs = sum(1 for r in sc.values() for s in r["breakdown"]["signals"] if s["state"] == "duplicate")
    found = len(sc) + len(real_drops)
    k = len(dropped) + len(real_drops)
    L = []
    n_eval = sum(1 for r in sc.values() if r["status"] not in ("not_evaluated", "watch") and
                 r["reason_code"] not in ("signal_expired", "stale_or_evergreen"))
    n_not = sum(1 for r in sc.values() if r["status"] == "not_evaluated")
    if preview:
        L.append("> **PREVIEW of proposal `%s` (not applied).** Rendered with the proposed rules from the stored scores of this run; "
                 "the live DESK.md is unchanged." % preview)
        L.append("")
    if tiers:
        L.append("# This week: %d account%s worth attention (+%d worth a look) for %s" % (
            len(top), "" if len(top) == 1 else "s", len(look), rules["target"]))
        L.append("")
        L.append("**%d companies found · %d checked · %d ranked · %d worth attention · %d worth a look · %d not checked (budget)**" %
                 (len(sc), n_eval, len(views), len(top), len(look), n_not))
    else:
        L.append("# This week: %d account%s worth attention for %s" % (len(top), "" if len(top) == 1 else "s", rules["target"]))
        L.append("")
        L.append("**%d companies found · %d checked · %d ranked · %d worth attention · %d not checked (budget)**" %
                 (len(sc), n_eval, len(views), len(top), n_not))
    L.append("")
    if run["fixture"]:
        L.append("> **FIXTURE RUN.** Built from real rows saved during the 16 Nov 2026 feasibility check (`workspace/_feasibility/`) and "
                 "real page excerpts. Skeptic verdicts and angles were written by hand for the test, not by a live skeptic run. "
                 "Not a weekly result.")
        L.append("")
    L.append("Run `%s` · run date %s (UTC) · rules v%d · score = fit (0-40) + decayed signals (0-60)" % (run_id, run["run_date"], run["rule_version"]))
    L.append("")
    def table(vs):
        L.append("| # | Account | Score | Why (one line) | Freshest signal | Angle | Evidence |")
        L.append("|---|---|---|---|---|---|---|")
        for v in vs:
            dom = v["domain"] + (", domain unverified" if v["domain_source"] in UNVERIFIED_SOURCES else "")
            L.append("| %d | **%s** (%s) | %s | %s | %s | `%s` | [post](%s) |" % (v["rank"], v["name"], dom, v["score"], v["why"],
                                                                       v["fresh"], v["angle"], v["evidence"]))
    if top:
        table(top)
    else:
        L.append("_No account crossed the %s line this week._" % thr)
    L.append("")
    if tiers:
        L.append("## Worth a look (%s to %s)" % (tiers["look_threshold"], thr))
        L.append("")
        if look:
            table(look)
        else:
            L.append("_None this week._")
        L.append("")
        if rejected:
            L.append("Rejected by reviewer (not shown in either tier): " + "; ".join(
                "%s (%s, %s) %s: %s%s" % (v["name"], v["domain"], v["score"], hum[v["domain"]]["reviewer"] or "reviewer",
                                          hum[v["domain"]]["reason_code"], " \u2014 \u201c%s\u201d" % hum[v["domain"]]["note"]
                                          if hum[v["domain"]]["note"] else "") for v in rejected) + ".")
            L.append("")
    if below:
        L.append("## Also ranked, below the %s line" % (tiers["look_threshold"] if tiers else thr))
        L.append("")
        table(below)
        L.append("")
    L.append("## What to say (angle, one line each)")
    L.append("")
    for v in views:
        L.append("- **%s** `%s`: %s" % (v["name"], v["angle"], v["angle_reason"]))
    L.append("")
    L.append("## Score breakdown")
    L.append("")
    for v in views:
        L.append("<details><summary>%s: %s = fit %s + signal %s</summary>" % (v["name"], v["score"], v["fit"], v["signal"]))
        L.append("")
        for line in breakdown_lines(v):
            L.append("- " + line)
        L.append("")
        L.append("</details>")
        L.append("")
    ex = [(d, r) for d, r in sc.items() if r["status"] == "existing_customer"]
    L.append("## Probably already %s customers (not scored)" % rules["target"])
    L.append("")
    L += ["- %s (%s)" % (accts[d]["name"], d) for d, r in ex] or ["- none this run"]
    L.append("")
    watch = [(d, r) for d, r in sc.items() if r["status"] == "watch"]
    L.append("## Watch: funding only (not ranked)")
    L.append("")
    for d, r in watch:
        s = r["breakdown"]["signals"][0]
        L.append("- %s (%s): %s %s · funding counts only as a bonus on top of a hiring signal" % (accts[d]["name"], d, s["title"] or "round", s["posted_date"]))
    if not watch:
        L.append("- none this run")
    L.append("")
    L.append("## Dropped and why (%d companies)" % len(dropped))
    L.append("")
    L.append("| Account / posting | Reason code | Detail |")
    L.append("|---|---|---|")
    for d, r in dropped:
        note = r["breakdown"]["notes"][0] if r["breakdown"]["notes"] else ""
        sk = skept.get(d)
        if sk and sk["verdict"] == "drop":
            note = "skeptic: " + sk["note"]
        L.append("| %s (%s) | `%s` | %s |" % (accts[d]["name"], d, r["reason_code"],
                                              note or REASON_TEXT.get(r["reason_code"], "").replace("lemlist", rules["target"])))
    L.append("")
    if False and real_drops:
        counts = {}
        for x in real_drops:
            counts[x["reason_code"]] = counts.get(x["reason_code"], 0) + 1
        L.append("Postings dropped before any spend: " + ", ".join("%d `%s`" % (n, c) for c, n in sorted(counts.items())) + ".")
        L.append("")
        L.append("<details><summary>Show the %d postings</summary>" % len(real_drops))
        L.append("")
        for x in real_drops:
            L.append("- `%s` %s: %s (%s)" % (x["reason_code"], x["name"] or "(no company)", x["title"] or "", x["detail"]))
        L.append("")
        L.append("</details>")
        L.append("")
    L.append("Merged, not dropped: %d duplicate posting URL(s) and %d same-role postings counted once." % (len(merged), merged_sigs))
    L.append("")
    L.append("Unverified domains (guessed from a job-board URL) are flagged in the table and never sent to the CRM.")
    L.append("")
    nev = sorted(d for d, r in sc.items() if r["status"] == "not_evaluated")
    L.append("## Not evaluated this run")
    L.append("")
    L.append("**%d candidate%s not evaluated this run: budget** (scrape budget %d; pre-ranked by signal score from search rows, "
             "no fit). They are not dropped and carry over to next week: %s." %
             (len(nev), "" if len(nev) == 1 else "s", run["scrape_budget"], ", ".join(nev) or "none"))
    L.append("")
    ch = changes_since(led, run_id, rules)
    L.append("## What changed since last run")
    L.append("")
    if not ch["previous"]:
        L.append("First run: nothing to compare.")
    else:
        waited = [(d, t) for k, d, t in ch["items"] if k == "checked_now"]
        for kind, d, text in ch["items"]:
            if kind != "checked_now":
                L.append("- `%s` **%s**: %s" % (kind, d, text))
        if waited:
            L.append("- `checked_now` %d account%s that were waiting from last week's budget were checked this week: %s." % (
                len(waited), "" if len(waited) == 1 else "s", "; ".join("%s → %s" % (d, t) for d, t in waited)))
        L.append("- %d other account%s unchanged (vs `%s`)." % (ch["unchanged"], "" if ch["unchanged"] == 1 else "s", ch["previous"]))
    L.append("")
    L.append("## Proposed CRM changes")
    L.append("")
    if preview:
        desired, excluded = crm_props(led, run_id, rules, sc)
        L.append("Under this proposal `crm-propose` would offer %d record(s): %s. Kept out: %s. (Preview: no diff proposed.)" % (
            len(desired), ", ".join(sorted(desired)) or "none",
            "; ".join("%s (%s)" % (x["domain"], x["why"]) for x in excluded) or "none"))
    elif prop:
        diff = json.loads(prop["diff_json"])
        crm_rule = ("The CRM gets worth-attention accounts and worth-a-look accounts a person has kept; verified domains only."
                    if tiers else "The CRM gets accounts above the attention line only.")
        L.append("%d company record change(s) proposed for LocalCRM · diff `%s` · status **%s** · see `runs/%s/crm_diff.json`. "
                 "Applied only with `crm-apply --approve <hash>` after review. %s"
                 % (len(diff["ops"]), prop["diff_hash"], prop["status"], run_id, crm_rule))
    else:
        L.append("Not proposed yet (`crm-propose --run %s`)." % run_id)
    L.append("")
    tot = cost_totals(entries)
    L.append("## Method, cost and honest limits")
    L.append("")
    prices = model_prices()
    L.append("| Step | Firecrawl calls | Credits | Model calls | Tokens (model) | Est. model cost | Note |")
    L.append("|---|---|---|---|---|---|---|")
    est_total = Decimal("0.00")
    for e in entries:
        est = est_model_cost(e.get("tokens"), e.get("model"), prices)
        est_total += est or 0
        tk = ("%s (%s)" % ("{:,}".format(e["tokens"]), e.get("model") or "model unknown")) if e.get("tokens") else (
            "see: " + e["tokens_see"] if e.get("tokens_see") else "not recorded" if e["model_calls"] else "")
        L.append("| %s | %d | %d | %d | %s | %s | %s |" % (e["step"], e["calls"], e["credits"], e["model_calls"], tk,
                                                         "$%s" % est if est is not None else "", e["note"]))
    L.append("| **Total** | **%d** | **%d** | **%d** | **%s**%s | **$%s** | guard %d credits%s |" % (
        tot["firecrawl_calls"], tot["credits"], tot["model_calls"], "{:,}".format(tot["tokens"]),
        " (+%d step(s) not recorded)" % tot["tokens_unrecorded"] if tot["tokens_unrecorded"] else "", est_total,
        rules["run_limits"]["credit_guard"], " · **stopped at credit guard**" if run["stopped_at_guard"] else ""))
    L.append("")
    L.append("Model cost is an estimate: %s. Prices: %s (checked %s). Tokens are those reported by the agent runs; the orchestrating "
             "session's own tokens are not included." % (prices["assumption"]["text"], prices["source"], prices["checked"]))
    L.append("")
    raw_man = led.run_dir(run_id) / "raw" / "manifest.json"
    if raw_man.exists():
        files = json.loads(raw_man.read_text(encoding="utf-8"))["files"]
        provs = sorted({f["provenance"] for f in files})
        L.append("- Raw collection: %d responses saved verbatim with sha256 under `runs/%s/raw/` (provenance: %s); candidate rows built by "
                 "`tools/fetch.py rows`." % (len(files), run_id, ", ".join(provs)))
    else:
        L.append("- Raw collection: candidate rows were transcribed from tool responses (this run predates `tools/fetch.py`).")
    full = full_page_snapshots(led)
    used = {r["snapshot"] for r in led.q("SELECT DISTINCT snapshot FROM evidence WHERE superseded=0 AND run_id=?", (run_id,))}
    L.append("- Evidence: %d full-page snapshots (cleaned by code, sha256 in `evidence/manifest.json`) feed the quote gate and the skeptic; "
             "%d other snapshot(s)." % (len(used & set(full)), len(used - set(full))))
    if real_drops:
        counts = {}
        for x in real_drops:
            counts[x["reason_code"]] = counts.get(x["reason_code"], 0) + 1
        L.append("- Posting rows dropped at ingest before any spend: %d (%s)." % (len(real_drops), ", ".join(
            "%d `%s`" % (n, c) for c, n in sorted(counts.items()))))
    hum = led.q("SELECT reviewer, created_at FROM labels WHERE synthetic=0 AND run_id=? ORDER BY id", (run_id,))
    if hum:
        by = {}
        for h in hum:
            by.setdefault(h["reviewer"] or "unknown reviewer", []).append(h["created_at"][:10])
        nsk = led.q("SELECT COUNT(*) n, SUM(CASE WHEN note IS NOT NULL AND note<>'' THEN 1 ELSE 0 END) w FROM review_skips WHERE run_id=?", (run_id,))[0]
        L.append("- Human review: " + "; ".join("%d label%s by %s on %s" % (len(v), "" if len(v) == 1 else "s", k, max(v))
                                                for k, v in sorted(by.items()))
                 + ("; %d not sure%s" % (nsk["n"], ", with notes" if nsk["w"] == nsk["n"] else " (%d with notes)" % (nsk["w"] or 0))
                    if nsk["n"] else "") + ".")
    else:
        L.append("- No human review yet.")
    labs = led.q("SELECT synthetic FROM labels")
    if labs:
        syn = sum(r["synthetic"] for r in labs)
        L.append("- Labels behind rule changes: %d (%d synthetic). %s" % (len(labs), syn,
                 "Synthetic labels (role-played from evidence); not a human review." if syn else "All from a human reviewer."))
    L.append("- Scoring: each signal is worth weight × 0.5^(age ÷ half-life) and 0 after its max age; undated signals count 50%; "
             "aggregator rows not confirmed on the employer's board ×0.8; rounded half-up to 0.1. Fit needs a verbatim quote per rule.")
    L.append("- Signals suggest a company *might* buy; they do not predict a purchase. Coverage is limited to what public job boards and "
             "funding feeds show. Weights and thresholds are judgement calls, not calibrated on outcomes.")
    L.append("- Company size is usually not stated on job posts, so size points rarely apply. Labels from one reviewer are not an accuracy figure.")
    known = known_customer_domains(rules)
    checks = {c["domain"]: dict(c) for c in led.q("SELECT * FROM domain_checks")}
    for dom in known:
        if dom in checks:
            known[dom] = checks[dom]["status"]
    if known and all(v == "confirmed" for v in known.values()):
        L.append("- Known-customer exclusions %s were checked on %s (one page read each) and are confirmed." %
                 (", ".join(sorted(known)), max(checks[d]["checked_at"][:10] for d in known)))
    elif any(v == "inferred" for v in known.values()):
        L.append("- Known-customer exclusions %s are inferred from lemlist's homepage case studies and not yet checked." % ", ".join(sorted(known)))
    return "\n".join(L) + "\n"


CSS = """body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#1d1d1f}
table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}th,td{border-bottom:1px solid #e5e5ea;padding:.45rem .5rem;text-align:left;vertical-align:top}
th{background:#f5f5f7;font-size:13px}code{background:#f2f2f7;padding:0 .25rem;border-radius:3px}.fixture{background:#fff4ce;padding:.75rem 1rem;border-radius:6px}
h1{font-size:1.6rem}h2{font-size:1.15rem;margin-top:2rem}details{margin:.3rem 0}summary{cursor:pointer}"""


def md_inline(text):
    t = html.escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    t = re.sub(r"_(No account.+?)_", r"<em>\1</em>", t)
    return re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)


def render_html(md, title):
    """Minimal, dependency-free conversion of the DESK.md this module writes."""
    out, rows, in_list = [], [], False
    def flush():
        nonlocal rows
        if rows:
            out.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
                "".join("<th>%s</th>" % md_inline(c) for c in rows[0]),
                "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % md_inline(c) for c in r) for r in rows[1:])))
        rows = []
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(set(c) <= set("-") for c in cells):
                rows.append(cells)
            continue
        flush()
        if in_list and not line.startswith("- "):
            out.append("</ul>")
            in_list = False
        if line.startswith("# "):
            out.append("<h1>%s</h1>" % md_inline(line[2:]))
        elif line.startswith("## "):
            out.append("<h2>%s</h2>" % md_inline(line[3:]))
        elif line.startswith("> "):
            out.append('<p class="fixture">%s</p>' % md_inline(line[2:]))
        elif line.startswith("<details>") or line.startswith("</details>"):
            m = re.match(r"<details><summary>(.*)</summary>", line)
            out.append("<details><summary>%s</summary>" % html.escape(m.group(1)) if m else line)
        elif line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>%s</li>" % md_inline(line[2:]))
        elif line.strip():
            out.append("<p>%s</p>" % md_inline(line))
    flush()
    if in_list:
        out.append("</ul>")
    return "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>%s</title><style>%s</style></head><body>\n%s\n</body></html>\n" % (
        html.escape(title), CSS, "\n".join(out))


def cmd_render(led, a):
    d = led.run_dir(a.run)
    if getattr(a, "preview_proposal", None):
        path = led.dir / "proposals" / (a.preview_proposal + ".json")
        if not path.exists():
            raise Invalid("No proposal %s." % a.preview_proposal)
        p = json.loads(path.read_text(encoding="utf-8"))
        if p["change"] not in ("set_tiers", "set_attention"):
            raise Invalid("Preview renders only score-neutral changes (set_tiers, set_attention); use replay for the others.")
        rules = apply_change(led.rules(), p)
        rules["_version"] = led.rules()["_version"]
        md = render_markdown(led, a.run, rules, preview=a.preview_proposal)
        out = d / ("DESK-preview-%s.md" % a.preview_proposal)
        write(out, md)
        return {"preview": str(out), "applied": False}
    md = render_markdown(led, a.run)
    write(d / "DESK.md", md)
    write(d / "desk.html", render_html(md, "Signal desk — %s — %s" % (led.target, a.run)))
    results = stored(led, a.run)
    skeptic = {r["domain"]: dict(r) for r in led.q("SELECT * FROM skeptic WHERE run_id=?", (a.run,))}
    write(d / "skeptic.json", dump(skeptic))
    return {"desk": str(d / "DESK.md"), "html": str(d / "desk.html"), "accounts": len(results)}


def cmd_verify_domain(led, a):
    """Zero-cost re-verification from a saved full-page snapshot. If the page links a DIFFERENT employer domain than the
    account's guessed one, --correct-to moves the account (all its rows) to the linked domain, with an audit row."""
    rules = led.rules()
    domain = registrable(a.domain)
    acct = led.one("SELECT * FROM accounts WHERE domain=?", (domain,))
    if not acct:
        raise Invalid("Unknown account %s." % a.domain)
    text = snapshot_text(led, a.snapshot)
    if a.snapshot not in full_page_snapshots(led):
        raise Invalid("%s is not a full-page snapshot in evidence/manifest.json." % a.snapshot)
    meta = full_page_snapshots(led)[a.snapshot]
    url = meta["url"]
    if meta.get("page") == "company_home":
        linked = company_page_links(led, a.snapshot, text, acct["name"], rules)
    else:
        if not led.one("SELECT 1 FROM signals WHERE domain=? AND source_url=?", (domain, url)):
            raise Invalid("The snapshot's page (%s) is not one of %s's postings." % (url, domain))
        linked = linked_company_domains(led, text, a.snapshot, rules)
    if domain in linked:
        led.db.execute("UPDATE accounts SET domain_source='company_page' WHERE domain=?", (domain,))
        led.audit("domain-verified", {"domain": domain, "snapshot": a.snapshot, "verified": True, "how": linked[domain]})
        return {"domain": domain, "verified": True, "how": linked[domain]}
    new = registrable(a.correct_to) if a.correct_to else None
    if not new:
        return {"domain": domain, "verified": False, "page_links": linked,
                "next": "if the page links the employer's real domain, re-run with --correct-to <domain>"}
    if new not in linked:
        raise Invalid("%s is not linked as the employer's site on %s (links found: %s)." % (new, a.snapshot, ", ".join(linked) or "none"))
    if led.one("SELECT 1 FROM accounts WHERE domain=?", (new,)):
        raise Invalid("%s already exists as an account; merging two accounts is not supported here." % new)
    for table, col in (("accounts", "domain"), ("aliases", "domain"), ("signals", "domain"), ("candidate_drops", "domain"),
                       ("evidence", "domain"), ("evaluations", "domain"), ("prerank", "domain"), ("scores", "domain"),
                       ("skeptic", "domain"), ("angles", "domain"), ("labels", "domain"), ("domain_checks", "domain"),
                       ("review_skips", "domain"), ("company_reads", "domain")):
        led.db.execute("UPDATE %s SET %s=? WHERE %s=?" % (table, col, col), (new, domain))
    led.db.execute("UPDATE accounts SET domain_source='company_page' WHERE domain=?", (new,))
    led.db.execute("INSERT INTO domain_corrections VALUES(?,?,?,?,?)", (domain, new, a.snapshot, linked[new], now()))
    led.audit("domain-corrected", {"domain": new, "old": domain, "snapshot": a.snapshot, "verified": True, "how": linked[new]})
    return {"old": domain, "domain": new, "verified": True, "how": linked[new],
            "next": "re-run score for every run that contains this account"}


def cmd_audit_domains(led, a):
    """Backfill a 'domain-source' audit row for every account that has none, from the candidate rows on disk. A row that was
    transcribed (no raw response saved by code) is marked transcribed: it stays out of the CRM until a page verifies it."""
    have = {json.loads(r["detail"]).get("domain") for r in led.q("SELECT detail FROM audit WHERE action IN "
                                                                 "('domain-source','domain-verified','domain-corrected')")}
    rows_by_dom = {}
    for cand in sorted((led.dir / "runs").glob("*/candidates.json")):
        run_id = cand.parent.name
        coded = (cand.parent / "raw" / "manifest.json").exists()
        for r in json.loads(cand.read_text(encoding="utf-8")).get("rows", []):
            d = registrable(r.get("domain"))
            if d:
                rows_by_dom.setdefault(d, []).append((run_id, coded, r))
    out = []
    for acct in led.q("SELECT * FROM accounts ORDER BY domain"):
        d = acct["domain"]
        if d in have:
            continue
        src = [x for x in rows_by_dom.get(d, []) if x[2].get("domain_source") == acct["domain_source"]] or rows_by_dom.get(d, [])
        if not src:
            detail = {"domain": d, "domain_source": acct["domain_source"], "backfilled": True, "transcribed": True,
                      "how": "no candidate row found on disk"}
        else:
            run_id, coded, r = src[0]
            detail = {"domain": d, "domain_source": acct["domain_source"], "backfilled": True, "run": run_id,
                      "source_url": r.get("source_url"), "transcribed": not coded,
                      "how": ("row built by tools/fetch.py rows" if coded else "row transcribed by hand (run predates tools/fetch.py)")
                      + ("; " + r["note"] if r.get("note") else "")}
        led.audit("domain-source", detail)
        out.append(detail)
    return {"backfilled": len(out), "rows": out}


def cmd_set_run_date(led, a):
    """CP4 review fix 7: run dates are UTC calendar dates. Correct a run recorded in local time; the run id stays a label."""
    run = led.run(a.run)
    date.fromisoformat(a.date)
    led.db.execute("UPDATE runs SET run_date=? WHERE run_id=?", (a.date, a.run))
    led.audit("run-date-corrected", {"run": a.run, "from": run["run_date"], "to": a.date, "reason": a.reason})
    return {"run": a.run, "from": run["run_date"], "to": a.date, "next": "re-run score and render for this run"}


def cmd_check_domain(led, a):
    """Record a cheap check of a domain on an exclusion list (no rule change unless the domain is wrong)."""
    rules = led.rules()
    if a.domain not in known_customer_domains(rules):
        raise Invalid("%s is not on the known-customer list." % a.domain)
    if not (a.evidence or "").strip():
        raise Invalid("--evidence is required (what the page showed, and its URL).")
    led.db.execute("INSERT OR REPLACE INTO domain_checks VALUES(?,?,?,?,?)",
                   (a.domain, "known_public_customer", a.status, a.evidence, now()))
    led.audit("check-domain", {"domain": a.domain, "status": a.status, "evidence": a.evidence})
    out = {"domain": a.domain, "status": a.status}
    if a.status == "wrong":
        out["next"] = "fix the domain in a new rules version (propose a change); the wrong domain no longer excludes"
    return out


def cmd_status(led, a):
    out = {"target": led.target, "rules_version": led.active_version(),
           "runs": [dict(r) for r in led.q("SELECT run_id, run_date, fixture, rule_version, stopped_at_guard FROM runs ORDER BY run_date")],
           "accounts": led.one("SELECT COUNT(*) n FROM accounts")["n"], "signals": led.one("SELECT COUNT(*) n FROM signals")["n"],
           "labels": led.one("SELECT COUNT(*) n FROM labels")["n"]}
    return out


# ---------------------------------------------------------------- company snapshot (CP10 fix 1): display + evidence only
COMPANY_SNAPSHOT_MAX = 15        # page reads per run (about 1 credit each); rules may lower it: rules["company_snapshot"]["max_per_run"]
COMPANY_SNAPSHOT_FRESH_DAYS = 90  # a company page read within this many days is not read again
STAGE_RX = {"pre_seed": r"pre[- ]?seed", "seed": r"(?<!pre[- ])(?<!pre)\bseed\b", "series_a": r"series\s*a\b",
            "series_b": r"series\s*b\b", "series_c": r"series\s*c\b", "series_d_plus": r"series\s*[d-h]\b",
            "public": r"\b(NYSE|NASDAQ|publicly traded|listed on the)\b", "bootstrapped": r"\bbootstrapped\b"}


# "What they sell" must name the product or category (CP11): the extractor gives `names`, 2-8 words found in the quote that
# are not just generic words. Without it the card shows unknown rather than a weak quote. Generic words can be extended in rules.
GENERIC_OFFERING_WORDS = {"news", "data", "solution", "solutions", "service", "services", "product", "products", "technology",
                          "the", "a", "an", "our", "your", "we", "and", "of", "for", "to", "with", "in", "on", "web", "world",
                          "business", "businesses", "companies", "teams", "people", "platform", "software", "tool", "tools",
                          "intelligence", "free", "best", "leading", "global", "new"}
PAGE_LINK_RX = r"\b(about|about-us|company|who-we-are|our-story|careers|jobs|join-us|team)\b"


def offering_problems(v, label, rules):
    names = (v.get("names") or "").strip()
    generic = GENERIC_OFFERING_WORDS | set(rules.get("company_snapshot", {}).get("generic_words", []))
    words = re.findall(r"[\w'’-]+", names.lower())
    if not names:
        return [label + ": give `names`: the 2-8 words of the quote that name the product or category; if no quote names "
                        "one, leave sells out (the card shows unknown)"]
    if names.lower() not in (v.get("quote") or "").lower():
        return [label + ": `names` must be words from the quote"]
    if not 2 <= len(words) <= 8 or all(w in generic for w in words):
        return [label + ": `names` must be 2-8 words and more than generic words (e.g. 'rendering software', not 'news')"]
    return []


ABOUT_LABEL_RX = r"^\s*(about|about us|our company|company|who we are|our story|our mission|careers|jobs|join us|work with us)\s*$"
ABOUT_PATH_RX = r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?(about|about-us|company|who-we-are|our-story|careers|jobs|join-us)/?$"


def about_page_links(led, domain):
    """About / company / careers links found in the company's saved homepage (free: no read needed to find them). Only links on
    the company's own host (www or apex), whose label or path is exactly an about/careers page. About-type pages first."""
    found = []
    for f, meta in sorted(full_page_snapshots(led).items()):
        if meta.get("page") != "company_home" or registrable(meta.get("url")) != domain:
            continue
        for label, u in re.findall(r"\[([^\]]{1,60})\]\((https?://[^)\s]+)\)", snapshot_text(led, f)):
            parts = urlsplit(u)
            host = (parts.hostname or "").lower()
            if host not in (domain, "www." + domain) or parts.path in ("", "/"):
                continue   # the homepage itself (e.g. a "Company" menu header linking to '#') is not an about page
            if (re.search(ABOUT_LABEL_RX, label, re.I) or re.search(ABOUT_PATH_RX, parts.path, re.I)) and u not in found:
                found.append(u)
    return sorted(found, key=lambda u: (bool(re.search(r"career|jobs|join", u, re.I)), found.index(u)))


HEADCOUNT_KEY_RX = r"^(total|estimatednum|estimated)?(employees?|headcount|staff)(exact|count|range|total)?$"


def provider_headcounts(page_text):
    """Every headcount line on a provider page: [(line, lo, hi)]. '50-200' -> (50, 200); '91' -> (91, 91)."""
    out = []
    for l in page_body(page_text).splitlines():
        if ": " not in l:
            continue
        key, val = l.split(": ", 1)
        last = re.sub(r"\[\d+\]$", "", key.split(".")[-1]).lower().replace("_", "").replace("-", "")
        if not re.search(HEADCOUNT_KEY_RX, last):
            continue
        nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", val)]
        if nums:
            out.append((l, min(nums), max(nums) if re.search(r"\d\s*[-–]\s*\d", val) else min(nums)))
    return out


def provider_size(page_text):
    """CP12 rule: if every headcount on the record agrees (each exact figure inside every range), show the most exact one,
    with headcount_min. If they disagree, show all of them flagged as conflicting, with no headcount_min."""
    hs = provider_headcounts(page_text)
    if not hs:
        return None
    agree = all(a[1] <= b[2] and b[1] <= a[2] for a in hs for b in hs)
    if agree:
        best = sorted(hs, key=lambda h: (h[2] - h[1], hs.index(h)))[0]
        return {"quote": best[0], "value": {"headcount_min": best[1]}, "conflict": False}
    return {"quote": " | ".join(h[0] for h in hs), "value": {"headcount_min": None, "conflict": True,
                                                           "values": [h[0].split(": ", 1)[1] for h in hs]}, "conflict": True}


def company_targets(led, run_id):
    """Who gets a company page read: the review queue (<= 12) plus every worth-attention / worth-a-look account whose domain is
    still unverified (so domain guesses get checked routinely). Skips accounts read within COMPANY_SNAPSHOT_FRESH_DAYS."""
    rules = run_rules(led, run_id)
    cap = min(COMPANY_SNAPSHOT_MAX, rules.get("company_snapshot", {}).get("max_per_run", COMPANY_SNAPSHOT_MAX))
    q = review_queue(led, run_id)
    hum, _ = human_verdicts(led)
    sc = stored(led, run_id)
    want = [(c["domain"], "review queue") for c in q["cards"]]
    for d, r in sorted(sc.items(), key=lambda x: -Decimal(x[1]["total"])):
        src = led.one("SELECT domain_source FROM accounts WHERE domain=?", (d,))["domain_source"]
        weak = "domain unverified" if src in UNVERIFIED_SOURCES else (
            "domain has no code trail" if domain_trail(led, d)["transcribed_only"] else None)
        if weak and tier_of(r["status"], r["total"], d, rules, hum) in ("attention", "look") and d not in [w[0] for w in want]:
            want.append((d, weak))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=COMPANY_SNAPSHOT_FRESH_DAYS)).isoformat()
    out, fresh = [], []
    for d, why in want:
        if led.one("SELECT 1 FROM company_reads WHERE domain=? AND read_at>=?", (d, cutoff)):
            fresh.append(d)
            continue
        acct = led.one("SELECT name, domain_source FROM accounts WHERE domain=?", (d,))
        out.append({"domain": d, "name": acct["name"], "why": why, "read": "https://%s/" % d,
                    "domain_unverified": acct["domain_source"] in UNVERIFIED_SOURCES or domain_trail(led, d)["transcribed_only"]})
    return {"run": run_id, "targets": out[:cap], "over_cap": [t["domain"] for t in out[cap:]], "read_recently": fresh,
            "estimated_credits": len(out[:cap]), "note": "about 1 credit per page read; log each read with `cost`"}


def cmd_company_plan(led, a):
    if not getattr(a, "about", False):
        return company_targets(led, a.run)
    # second pass (CP11): accounts whose card still says Size or Stage unknown, with about/careers links from their homepage
    out = []
    for r in led.q("SELECT DISTINCT domain FROM company_reads WHERE result='read' ORDER BY domain"):
        d = r["domain"]
        if not led.one("SELECT 1 FROM accounts WHERE domain=?", (d,)):
            continue
        cs = company_snapshot(led, d)
        missing = [k for k in ("size", "stage") if k not in cs or cs[k]["source"] == "provider"]
        if missing:
            links = about_page_links(led, d)
            out.append({"domain": d, "missing": missing, "about_links": links[:3],
                        "read": links[0] if links else "https://%s/about" % d, "read_is_guess": not links})
    return {"targets": out, "estimated_credits": len(out),
            "no_link_found": [x["domain"] for x in out if x["read_is_guess"]],
            "note": "1 credit per about/careers read; provider records (~9-11 credits per matched company) only where still unknown"}


def cmd_company_snapshot(led, a):
    """Gate and store company snapshots: {"accounts": [{"domain", "snapshot", "sells": {"quote"}, "size": {"quote",
    "headcount_min"?}, "stage": {"quote", "stage", "snapshot"?}}]} or {"domain", "url", "result": "unreadable"} for a failed read.
    Every value needs a verbatim quote (>= 5 words, the same gate as fit evidence); anything missing stays unknown.
    Stored as evidence kind 'company', which scoring never reads. A homepage on the account's own (unverified) domain that names
    the company verifies the domain, with an audit row."""
    led.run(a.run)
    rules = led.rules()
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    full = full_page_snapshots(led)
    problems, saves, reads, verify = [], [], [], []
    for i, ent in enumerate(data.get("accounts", [])):
        d = registrable(ent.get("domain"))
        lab = "account %d (%s)" % (i, d)
        acct = led.one("SELECT * FROM accounts WHERE domain=?", (d,))
        if not acct:
            problems.append(lab + ": unknown account")
            continue
        if ent.get("result") in ("unreadable", "other_company"):
            reads.append((d, None, ent.get("url"), ent["result"]))
            continue
        snap = ent.get("snapshot") or ""
        if snap in full and full[snap].get("page") == "provider_record":
            text = snapshot_text(led, snap)
            own = company_snapshot(led, d)
            for field in ("size", "stage"):
                v = ent.get(field)
                if not v:
                    continue
                fl = "%s %s (provider)" % (lab, field)
                line = (v.get("line") or "").strip()
                if not line or line not in page_body(text).splitlines():
                    problems.append(fl + ": `line` must be one whole line of the saved provider page")
                    continue
                if field in own and own[field]["source"] != "provider":
                    problems.append(fl + ": the company's own words already give %s; provider data is only for unknowns" % field)
                    continue
                value = {"source": "provider", "provider_page": snap}
                if field == "size":
                    if not re.search(r"\d", line.split(":", 1)[-1]):
                        problems.append(fl + ": the line must hold a number")
                        continue
                    ps = provider_size(text)
                    if ps and line in [h[0] for h in provider_headcounts(text)]:
                        # the code, not the extractor, decides between agreeing/conflicting headcounts on the record (CP12)
                        line = ps["quote"]
                        value.update(ps["value"])
                    else:
                        value["headcount_min"] = v.get("headcount_min")
                if field == "stage":
                    st = v.get("stage")
                    if st not in STAGE_RX or not re.search(STAGE_RX[st].replace("\\b", ""), line.replace("_", " "), re.I):
                        problems.append(fl + ": stage must be one of %s and stated in the line" % ", ".join(STAGE_RX))
                        continue
                    value["stage"] = st
                saves.append((d, field, line, snap, full[snap]["url"], json.dumps(value, sort_keys=True)))
            reads.append((d, snap, full[snap]["url"], "provider"))
            continue
        if snap not in full or full[snap].get("page") != "company_home":
            problems.append(lab + ": %s is not a company page saved with `fetch.py clean --page company_home`" % snap)
            continue
        text = snapshot_text(led, snap)
        if any(ent.get(f) for f in ("sells", "size", "stage")) and not name_on_page(acct["name"], quotable(text)):
            problems.append(lab + ": the page does not name '%s' (redirect or a different company?); record it as "
                                  "{\"result\": \"other_company\"} instead of taking values from it" % acct["name"])
            continue
        for field in ("sells", "size", "stage"):
            v = ent.get(field)
            if not v:
                continue
            fl = "%s %s" % (lab, field)
            fsnap = v.get("snapshot") or snap
            if fsnap not in full:
                problems.append(fl + ": %s is not a saved full-page snapshot" % fsnap)
                continue
            ftext = snapshot_text(led, fsnap)
            pr = gate_quote(v.get("quote") or "", ftext, fl)
            value = None
            if field == "sells":
                pr += offering_problems(v, fl, rules)
                value = json.dumps({"names": v.get("names")}, ensure_ascii=False)
            if field == "size":
                hc = v.get("headcount_min")
                digits = re.sub(r"(?<=\d)[.,\u00a0\u202f ](?=\d{3}\b)", "", v.get("quote") or "")
                if hc is not None and (not isinstance(hc, int) or str(hc) not in digits):
                    pr.append(fl + ": headcount_min must be a whole number that appears in the quote")
                value = json.dumps({"headcount_min": hc}, sort_keys=True)
            if field == "stage":
                st = v.get("stage")
                if st not in STAGE_RX:
                    pr.append(fl + ": stage must be one of %s" % ", ".join(STAGE_RX))
                elif not re.search(STAGE_RX[st], v.get("quote") or "", re.I):
                    pr.append(fl + ": the quote must state the stage itself (%s); a stage is never inferred" % st)
                value = json.dumps({"stage": st})
            problems += pr
            saves.append((d, field, v.get("quote"), fsnap, full[fsnap]["url"], value))
        reads.append((d, snap, full[snap]["url"], "read"))
        if acct["domain_source"] in UNVERIFIED_SOURCES or domain_trail(led, d)["transcribed_only"]:
            links = company_page_links(led, snap, text, acct["name"], rules)
            if d in links:
                verify.append((d, snap, links[d]))
    if problems:
        raise Invalid(problems)
    for d, field in {(x[0], x[1]) for x in saves}:
        led.db.execute("UPDATE evidence SET superseded=1 WHERE domain=? AND kind='company' AND code=?", (d, field))
    for d, field, quote, snap, url, value in saves:
        eid = "ev_" + digest([d, "company", field, norm(quote), snap])[:12]
        led.db.execute("INSERT OR REPLACE INTO evidence(id, run_id, domain, kind, code, quote, snapshot, source_url, value, superseded) "
                       "VALUES(?,?,?,?,?,?,?,?,?,0)", (eid, a.run, d, "company", field, quote, snap, url, value))
    for d, snap, url, result in reads:
        led.db.execute("INSERT INTO company_reads(run_id, domain, snapshot, url, result, read_at) VALUES(?,?,?,?,?,?)",
                       (a.run, d, snap, url, result, now()))
    for d, snap, how in verify:
        led.db.execute("UPDATE accounts SET domain_source='company_page' WHERE domain=?", (d,))
        led.audit("domain-verified", {"domain": d, "snapshot": snap, "verified": True, "how": how})
    led.audit("company-snapshot", {"run": a.run, "accounts": len(reads), "values": len(saves)})
    unverified_left = [x[0] for x in reads if x[3] in ("read", "other_company") and x[0] not in [v[0] for v in verify]
                       and led.one("SELECT domain_source FROM accounts WHERE domain=?", (x[0],))["domain_source"] in UNVERIFIED_SOURCES]
    return {"saved_values": len(saves), "pages": len(reads), "domains_verified": [v[0] for v in verify],
            "still_unverified": unverified_left,
            "next": "for a still-unverified domain, find the company's real site, save its homepage with --page company_home and run "
                    "verify-domain --correct-to" if unverified_left else None}


def company_snapshot(led, domain):
    """Current values for the card: {sells, size, stage} -> {"quote", "value", "source"}. Source is "company" (its own pages)
    or "provider". A legacy "sells" quote without `names` is treated as weak and left out (shows unknown)."""
    out = {}
    for e in led.q("SELECT code, quote, value FROM evidence WHERE domain=? AND kind='company' AND superseded=0 ORDER BY id", (domain,)):
        v = json.loads(e["value"]) if e["value"] else {}
        if e["code"] == "sells" and not (v or {}).get("names"):
            continue
        out[e["code"]] = {"quote": norm(e["quote"]), "value": v, "source": (v or {}).get("source", "company")}
    return out


def company_line(c):
    """Line 6. Size: the company's own pages, else the job post, else provider data (labelled); else unknown. Stage: the
    company's own pages, else provider data (labelled). What they sell: the company's own pages only."""
    cs = c.get("company") or {}

    def own(k):
        return "\u201c%s\u201d" % cs[k]["quote"] if k in cs and cs[k]["source"] != "provider" else None

    def prov(k):
        # show the value only; the exact provider line(s) stay in the evidence (company_snapshot / the -provider page)
        if k not in cs or cs[k]["source"] != "provider":
            return None
        if (cs[k]["value"] or {}).get("conflict"):
            return "%s (provider data, conflicting)" % " / ".join(cs[k]["value"]["values"])
        return "%s (provider data)" % cs[k]["quote"].split(": ", 1)[-1]
    size = own("size") or ("\u201c%s\u201d (job post)" % c["size"] if c.get("size") else None) or prov("size") or "unknown"
    stage = own("stage") or prov("stage") or "unknown"
    return "Company: %s · Size: %s · Stage: %s · Domain: %s" % (own("sells") or "unknown", size, stage,
                                                                 "unverified" if c["domain_unverified"] else "verified")


# ---------------------------------------------------------------- quick review (human labels at the end of a run)
REVIEW_MAX = 12
REVIEW_BAND = Decimal("5")
REVIEW_REPLIES = {  # reply -> (label, reason) ; None = skip (no label)
    "keep": ("keep", "good_fit"), "keep but": ("keep", "good_fit"), "reject too_large": ("reject", "too_large"), "reject weak_fit": ("reject", "weak_fit"),
    "reject no_outbound_motion": ("reject", "no_outbound_motion"), "reject other": ("reject", "other"), "not sure": None}
REVIEW_ALIASES = {"1": "keep", "k": "keep", "2": "reject too_large", "too_large": "reject too_large",
                  "3": "reject weak_fit", "weak_fit": "reject weak_fit", "4": "reject no_outbound_motion",
                  "no_outbound_motion": "reject no_outbound_motion", "5": "reject other", "other": "reject other",
                  "6": "not sure", "not_sure": "not sure", "?": "not sure", "7": "stop", "s": "stop", "q": "stop",
                  "kb": "keep but", "keep_but": "keep but"}
REVIEW_PROMPT = "keep · keep but · reject too_large · reject weak_fit · reject no_outbound_motion · reject other · not sure · stop"


def review_config(rules):
    """CP1c: replies, label reasons, note themes and card lines. Classic profile (or no quick_review): the lemlist constants,
    unchanged. Custom profile: from rules['quick_review']."""
    qr = (rules or {}).get("quick_review") if custom_profile(rules) else None
    if not qr or "replies" not in qr:
        return {"replies": REVIEW_REPLIES, "aliases": REVIEW_ALIASES, "prompt": REVIEW_PROMPT, "reasons": LABEL_REASONS,
                "themes": NOTE_THEMES, "card": ["why", "tools", "signal", "company"], "but_replies": ("keep but",),
                "note_required": ("reject other", "not sure", "keep but"), "theme_penalties": {}, "custom": False}
    base = {k: (tuple(v) if v else None) for k, v in qr["replies"].items()}
    replies, buts = {}, []
    for k, v in base.items():   # every keep reply gets a "<reply> but" twin: the same keep plus a one-line concern
        replies[k] = v
        if v and v[0] == "keep" and k + " but" not in base:
            replies[k + " but"] = v
            buts.append(k + " but")
    aliases = {}
    for i, k in enumerate(list(base) + ["stop"], 1):
        aliases[str(i)] = k
        aliases[k.replace(" ", "_")] = k
        if k.startswith("reject "):
            aliases[k[7:]] = k
    aliases.update({"k": "keep", "?": "not sure", "not_sure": "not sure", "s": "stop", "q": "stop"} if "keep" in replies else
                   {"s": "stop", "q": "stop"})
    for b in buts:
        aliases[b.replace(" ", "_")] = b
    if "keep but" in replies:
        aliases["kb"] = "keep but"
    aliases.update(qr.get("aliases") or {})
    aliases = {k: v for k, v in aliases.items() if v in replies or v == "stop"}
    req = tuple(qr.get("note_required") or [r for r, v in base.items() if v is None or (v and v[1] == "other")]) + tuple(buts)
    themes = qr.get("note_themes") or {}
    return {"replies": replies, "aliases": aliases, "prompt": " · ".join(list(replies) + ["stop"]),
            "reasons": {k: tuple(v) for k, v in qr["label_reasons"].items()},
            "themes": {k: (t["pattern"], t["hint"]) for k, t in themes.items()},
            "theme_penalties": {k: list(t.get("penalties") or []) for k, t in themes.items()},
            "card": list(qr.get("card_lines") or ["why", "signal", "company"]), "note_required": req,
            "but_replies": tuple(buts), "custom": True}


def concern_theme_for(cfg, note, theme=None):
    """The concern theme of a 'keep but': the one given, else the first note theme whose pattern matches, else 'other'."""
    if theme:
        if theme != "other" and theme not in cfg["themes"]:
            raise Invalid("unknown concern theme '%s'; use one of: %s" % (theme, ", ".join(list(cfg["themes"]) + ["other"])))
        return theme
    for t, (rx, _) in cfg["themes"].items():
        if re.search(rx, note or "", re.I):
            return t
    return "other"


def kept_concern(led, domain):
    """The concern of the account's latest HUMAN label, when that label is a 'keep but'; else None."""
    l = led.one("SELECT * FROM labels WHERE domain=? AND synthetic=0 ORDER BY id DESC LIMIT 1", (domain,))
    if l and l["label"] == "keep" and l["concern_theme"]:
        return {"theme": l["concern_theme"], "note": l["note"], "reviewer": l["reviewer"]}
    return None


def concern_text(c):
    return "kept, but (%s, %s): \u201c%s\u201d" % (c["reviewer"] or "reviewer", c["theme"], c["note"])


def active_rules(led):
    try:
        return led.rules()
    except Exception:
        return None


def run_rules(led, run_id):
    row = led.one("SELECT MAX(rule_version) v FROM scores WHERE run_id=?", (run_id,))
    return led.rules(row["v"] if row and row["v"] else None)


def posting_for(led, run_id, domain):
    """The posting a label is given on: the account's top counted signal in this run, with the sha256 of its cleaned page."""
    row = led.one("SELECT breakdown FROM scores WHERE run_id=? AND domain=?", (run_id, domain))
    if not row:
        return {}
    sigs = [x for x in json.loads(row["breakdown"])["signals"] if Decimal(x.get("counted") or "0") > 0]
    if not sigs:
        sigs = [x for x in json.loads(row["breakdown"])["signals"] if x.get("verified")]
    if not sigs:
        return {}
    top = sorted(sigs, key=lambda x: (-Decimal(x.get("counted") or "0"), x["id"]))[0]
    sig = led.one("SELECT * FROM signals WHERE id=?", (top["id"],))
    return {"signal": top, "row": dict(sig) if sig else {}, "source_url": top["source_url"],
            "page_sha256": snapshot_sha(led, sig["snapshot"]) if sig else None}


def review_card(led, run_id, domain, sc_row, rules):
    acct = led.one("SELECT * FROM accounts WHERE domain=?", (domain,))
    post = posting_for(led, run_id, domain)
    sig, srow = post.get("signal") or {}, post.get("row") or {}
    hook = led.one("SELECT quote FROM evidence WHERE domain=? AND kind='hook' AND superseded=0 ORDER BY run_id DESC, id DESC", (domain,))
    size = led.one("SELECT quote FROM evidence WHERE domain=? AND superseded=0 AND ((kind='class' AND code='size_statement') OR "
                   "(kind='fit' AND code IN ('size_small','size_mid'))) ORDER BY kind, id LIMIT 1", (domain,))
    tn = rules["signals"]["types"].get("tool_named")
    tools = json.loads(srow.get("tools") or "[]") if tn else []
    tiers = (tn.get("tiers") or {"smb": competitor_tools(rules), "enterprise": []}) if tn else {"smb": [], "enterprise": []}
    strength = tool_strength(tn, srow.get("tools_quote") or "")[1].split(" ")[0] if tools else None
    shown = []
    for t in tools:
        tier = "SMB" if t.lower() in [x.lower() for x in tiers["smb"]] else \
            "enterprise" if t.lower() in [x.lower() for x in tiers["enterprise"]] else "other"
        shown.append("%s (%s)" % (t, tier))
    age = sig.get("age_days")
    return {"domain": domain, "name": acct["name"], "score": sc_row["total"], "rank": sc_row["rank"],
            "company": company_snapshot(led, domain),
            "domain_unverified": acct["domain_source"] in UNVERIFIED_SOURCES,
            "hook": norm(hook["quote"]) if hook else None, "size": norm(size["quote"]) if size else None,
            "tools": shown, "tool_strength": {"company_use": "company uses these tools (full bonus)",
                                              "candidate_requirement": "candidate requirement, not proof of company use (half bonus)",
                                              "unclear": "unclear, treated as a candidate requirement (half bonus)"}.get(strength, strength),
            "signal_type": sig.get("type"), "signal_age_days": age, "signal_title": sig.get("title"),
            "source_url": post.get("source_url"), "page_sha256": post.get("page_sha256"),
            **({"card": review_config(rules)["card"], "fit_rules": fit_rules_of(sc_row)} if custom_profile(rules) else {}),
            **({"concern": kept_concern(led, domain)} if kept_concern(led, domain) else {})}


def fit_rules_of(sc_row):
    try:
        bd = sc_row["breakdown"]
        items = (json.loads(bd) if isinstance(bd, str) else bd).get("fit_items") or []
    except (KeyError, IndexError, TypeError, ValueError):
        return []
    return ["%s %+d" % (i["rule"], int(Decimal(str(i.get("points", 0))))) for i in items if i.get("rule")]


def card_lines(c):
    """The compact card: 5 lines (cap 6). The company snapshot line holds Size (CP11 merge). An account a person kept with a
    concern ('keep but') gets one more line at the end: Concern."""
    age = "undated" if c["signal_age_days"] is None else ("today" if c["signal_age_days"] == 0 else "%s d old" % c["signal_age_days"])
    if "card" in c:   # custom profile: the lines its rules ask for, header always first
        head = "**%s** (%s%s) · %s · #%s" % (c["name"], c["domain"], ", domain unverified" if c["domain_unverified"] else "",
                                           c["score"], c["rank"])
        lines = {"why": "Why: " + ("\u201c%s\u201d" % c["hook"] if c["hook"] else "no hook"),
                 "tools": "Tools: " + (", ".join(c["tools"]) if c["tools"] else "none named"),
                 "signal": "Signal: %s%s, %s · %s" % (c["signal_type"] or "-", " '%s'" % c["signal_title"] if c.get("signal_title") else "",
                                                      age, c["source_url"] or "-"),
                 "company": company_line(c),
                 "fit": "Fit: " + (", ".join(c.get("fit_rules") or []) or "no fit rules met")}
        return [head] + [lines[k] for k in c["card"]] + (["Concern: " + concern_text(c["concern"])] if c.get("concern") else [])
    return _classic_card(c, age) + (["Concern: " + concern_text(c["concern"])] if c.get("concern") else [])


def _classic_card(c, age):
    return ["**%s** (%s%s) · %s · #%s" % (c["name"], c["domain"], ", domain unverified" if c["domain_unverified"] else "", c["score"], c["rank"]),
            "Why: " + ("\u201c%s\u201d" % c["hook"] if c["hook"] else "no hook"),
            "Tools: " + (", ".join(c["tools"]) + (" · %s" % c["tool_strength"] if c["tool_strength"] else "") if c["tools"] else "none named"),
            "Signal: %s, %s · %s" % (c["signal_type"] or "-", age, c["source_url"] or "-"),
            company_line(c)]


def review_queue(led, run_id):
    """Accounts above the line + the band within 5 points below it + any account the skeptic downgraded (still ranked).
    Accounts with a human label on the same posting and page are skipped. At most 12: every above-line account, then the
    closest below it. Shown closest to the line first."""
    led.run(run_id)
    rules = run_rules(led, run_id)
    thr = Decimal(str(rules["score"]["attention_threshold"]))
    sc = stored(led, run_id)
    sk = load_state(led, run_id)["skeptic"]
    down = {d for d, k in sk.items() if k["verdict"] == "downgrade"}
    human = {}
    for r in led.q("SELECT * FROM labels WHERE synthetic=0 ORDER BY id"):
        human.setdefault(r["domain"], set()).add((r["source_url"], r["page_sha256"]))
    picked, already = [], []
    for d, r in sc.items():
        t = Decimal(r["total"])
        if r["status"] != "ranked" or not (t >= thr - REVIEW_BAND or d in down):
            continue
        c = review_card(led, run_id, d, r, rules)
        c["why_queued"] = "above the line" if t >= thr else ("within %s points below" % REVIEW_BAND if t >= thr - REVIEW_BAND
                                                              else "skeptic downgraded")
        if (c["source_url"], c["page_sha256"]) in human.get(d, set()):
            already.append(d)
            continue
        picked.append((abs(t - thr), -t, d, c))
    picked.sort(key=lambda x: x[:3])
    # Accounts above the line always get a slot (they are what the founder sees and what the CRM diff carries); the rest of
    # the 12 slots go to the closest accounts below it. Shown closest to the line first.
    above = [x for x in picked if -x[1] >= thr]
    rest = [x for x in picked if -x[1] < thr][:max(0, REVIEW_MAX - len(above))]
    shown = sorted(above + rest, key=lambda x: x[:3])
    names = {x[2] for x in shown}
    out = {"run": run_id, "threshold": str(thr), "cards": [x[3] for x in shown],
           "not_shown": [x[2] for x in picked if x[2] not in names], "already_labelled": sorted(already)}
    cfg = review_config(rules)
    if cfg["custom"]:
        out["prompt"] = cfg["prompt"]
        out["note_line"] = "%s need a one-line note; a null reply records a skip, not a label." % " and ".join(
            "'%s'" % r for r in cfg["note_required"])
    return out


def write_review_queue(led, run_id, q):
    L = ["# Quick review queue: run %s" % run_id, "",
         "About 2 minutes, up to %d accounts, closest to the %s line first. Answer each with one of: %s." % (REVIEW_MAX, q["threshold"], q.get("prompt", REVIEW_PROMPT)),
         q.get("note_line", "'reject other' and 'not sure' need a one-line note; 'not sure' records a skip, not a label."), "",
         "Do it any time: `python3 tools/desk.py --target %s review --run %s` (or ask Claude for a quick review)." % (led.target, run_id), ""]
    for i, c in enumerate(q["cards"], 1):
        L.append("## %d. %s" % (i, c["name"]))
        L.append("")
        L += [l + "  " for l in card_lines(c)]
        L.append("")
    if not q["cards"]:
        L.append("Nothing to review: every queued account already has a human label for its current posting.")
    if q["not_shown"]:
        L.append("Not shown (queue capped at %d): %s." % (REVIEW_MAX, ", ".join(q["not_shown"])))
    path = led.run_dir(run_id) / "REVIEW-QUEUE.md"
    write(path, "\n".join(L) + "\n")
    return path


def normalise_reply(reply, cfg=None):
    r = " ".join((reply or "").strip().lower().replace("_", " ").split()) if reply else ""
    if cfg and cfg["custom"]:
        if r in cfg["replies"] or r == "stop":
            return r
        under = {k.replace("_", " "): k for k in cfg["replies"]}
        if r in under:
            return under[r]
        return cfg["aliases"].get(r.replace(" ", "_"), cfg["aliases"].get(r, r))
    r = REVIEW_ALIASES.get(r.replace(" ", "_"), REVIEW_ALIASES.get(r, r))
    r = {"reject too large": "reject too_large", "reject weak fit": "reject weak_fit",
         "reject no outbound motion": "reject no_outbound_motion"}.get(r, r)
    return r


def record_review(led, run_id, domain, reply, note, reviewer, theme=None):
    cfg = review_config(run_rules(led, run_id))
    reply = normalise_reply(reply, cfg)
    if reply not in cfg["replies"]:
        raise Invalid("reply must be one of: %s" % cfg["prompt"])
    reviewer, p = check_reviewer(reviewer)
    if reply in cfg["note_required"] and not (note or "").strip():
        p.append("'%s' needs a one-line %s" % (reply, "concern" if reply in cfg["but_replies"] else "note"))
    if theme and reply not in cfg["but_replies"]:
        p.append("--theme goes only with a 'keep but' reply (%s)" % ", ".join(cfg["but_replies"]))
    if note and ("\n" in note.strip() or len(note) > 240):
        p.append("note must be one line (240 characters at most)")
    p += personal_data_problems(note or "", "note")
    sc = led.one("SELECT status FROM scores WHERE run_id=? AND domain=?", (run_id, domain))
    if not sc:
        p.append("%s is not scored in run %s" % (domain, run_id))
    if p:
        raise Invalid(p)
    if cfg["replies"][reply] is None:
        post = posting_for(led, run_id, domain)
        led.db.execute("INSERT INTO review_skips(run_id, domain, note, reviewer, source_url, page_sha256, created_at) VALUES(?,?,?,?,?,?,?)",
                       (run_id, domain, note.strip(), reviewer, post.get("source_url"), post.get("page_sha256"), now()))
        led.audit("review-skip", {"run": run_id, "domain": domain, "reviewer": reviewer, "note": note.strip()})
        feedback_md(led)
        return {"domain": domain, "recorded": "skip (not sure)", "label": None, "note": note.strip()}
    label, reason = cfg["replies"][reply]
    concern = concern_theme_for(cfg, note, theme) if reply in cfg["but_replies"] else None
    out = record_label(led, domain, label, reason, (note or "").strip() or None, False, reviewer, run_id, concern)
    return dict(out, recorded="label")


def review_summary(led, run_id, reviewer, since):
    labs = led.q("SELECT * FROM labels WHERE synthetic=0 AND run_id=? AND reviewer=? AND created_at>=?", (run_id, reviewer, since))
    skips = led.q("SELECT * FROM review_skips WHERE run_id=? AND reviewer=? AND created_at>=?", (run_id, reviewer, since))
    kept = [r for r in labs if r["label"] == "keep"]
    rej = {}
    for r in labs:
        if r["label"] == "reject":
            rej[r["reason_code"]] = rej.get(r["reason_code"], 0) + 1
    but = sum(1 for r in kept if r["concern_theme"])
    lines = ["Kept: %d%s" % (len(kept), " (%d with a concern)" % but if but else ""),
             "Rejected: %d%s" % (sum(rej.values()), " (%s)" % ", ".join("%s %d" % (k, v) for k, v in sorted(rej.items())) if rej else ""),
             "Skipped (not sure): %d" % len(skips)]
    props = cmd_propose_rules(led, None)
    old = led.rules()
    run_for_replay = latest_scored_run(led)
    previews = []
    for pr in props["proposals"] + props["low_confidence"]:
        try:
            new = apply_change(old, pr)
        except Invalid as e:
            previews.append({"proposal": pr["id"], "change": pr["change"], "error": e.problems})
            continue
        flips, violations = replay(led, run_for_replay, old, new)
        previews.append({"proposal": pr["id"], "change": pr["change"], "why": pr["why"], "replay_run": run_for_replay,
                         "labels_basis": pr["labels_basis"], "low_confidence": pr["low_confidence"],
                         "flips": flips, "would_drop_confirmed_keeps": violations,
                         "apply_with": "apply-rule %s (only after explicit approval)" % pr["id"]})
    return {"summary": lines, "proposals": previews, "withheld": props["withheld"], "hints_from_notes": props["hints_from_notes"],
            "note": "nothing applied; each proposal needs explicit approval (apply-rule)"}


def cmd_collection_plan(led, a):
    """CP1c: the target's collection plan (sources, queries, max credits per step) and the most a full pass may cost.
    Prints the plan only: nothing is fetched and no credits are spent."""
    rules = led.rules()
    plan = rules.get("collection_plan")
    if not plan:
        raise Invalid("this target has no collection_plan; use the collection table in SKILL.md (lemlist) instead")
    steps = [dict(st) for st in plan["steps"]]
    pc = plan.get("posting_checks")
    total = sum(st["max_credits"] for st in steps) + (pc["max_credits"] if pc else 0)
    guard = rules["run_limits"]["credit_guard"]
    return {"target": led.target, "rule_version": rules["_version"], "steps": steps, "posting_checks": pc,
            "max_credits_total": total, "credit_guard": guard,
            "within_guard": total <= guard, "note": "plan only: nothing fetched, no credits spent"}


def cmd_review_answer(led, a):
    return record_review(led, a.run, registrable(a.domain), a.reply, a.note, a.reviewer, getattr(a, "theme", None))


def cmd_brief_context(led, a):
    """What a brief about this account must carry from the desk: its latest human label and, for a 'keep but', the concern
    (theme + one-line note + reviewer), to be addressed in the brief. Company-level only; reads the ledger, writes nothing."""
    d = registrable(a.domain)
    acct = led.one("SELECT * FROM accounts WHERE domain=?", (d,))
    if not acct:
        raise Invalid("Unknown account %s." % a.domain)
    lab = led.one("SELECT * FROM labels WHERE domain=? AND synthetic=0 ORDER BY id DESC LIMIT 1", (d,))
    sc = latest_score(led, d)
    ang = led.one("SELECT angle_id FROM angles WHERE domain=? ORDER BY run_id DESC LIMIT 1", (d,))
    return {"domain": d, "name": acct["name"], "label": lab["label"] if lab else None,
            "reason": lab["reason_code"] if lab else None, "concern": kept_concern(led, d),
            "score": sc["total"] if sc else None, "run": sc["run_id"] if sc else None, "angle_id": ang["angle_id"] if ang else None,
            "note": "a brief must address the concern (if any) as an open question; it is the reviewer's doubt, not a fact"}


def cmd_review_summary(led, a):
    return review_summary(led, a.run, check_reviewer(a.reviewer)[0], a.since or "0000")


def cmd_review(led, a):
    """Quick review. --queue: the cards as JSON. --write: the 'later' path, writes runs/<run>/REVIEW-QUEUE.md.
    Default: interactive in a terminal (cards and prompts on stderr, result JSON on stdout); each answer is committed at once."""
    q = review_queue(led, a.run)
    if a.queue or a.write:
        out = {"run": a.run, "cards": q["cards"], "card_text": ["\n".join(card_lines(c)) for c in q["cards"]],
               "not_shown": q["not_shown"], "already_labelled": q["already_labelled"]}
        if "prompt" in q:   # custom profile: the replies to offer come from the target's rules
            out["replies"], out["note_line"] = q["prompt"], q["note_line"]
        if a.write:
            out["file"] = str(write_review_queue(led, a.run, q))
        return out
    err, inp = sys.stderr, sys.stdin
    reviewer = a.reviewer
    if not reviewer:
        err.write("Reviewer name (stored with each label; nothing else): ")
        err.flush()
        reviewer = inp.readline().strip()
    reviewer, p = check_reviewer(reviewer)
    if p:
        raise Invalid(p)
    since = now()
    done = 0
    cfg = review_config(run_rules(led, a.run))
    for i, c in enumerate(q["cards"], 1):
        err.write("\n[%d/%d]\n%s\n%s\n> " % (i, len(q["cards"]), "\n".join(card_lines(c)), cfg["prompt"]))
        err.flush()
        while True:
            line = inp.readline()
            reply = normalise_reply(line, cfg) if line else "stop"
            if reply == "stop":
                break
            note = theme = None
            if reply in cfg["note_required"]:
                err.write("One-line %s: " % ("concern" if reply in cfg["but_replies"] else "note"))
                err.flush()
                note = inp.readline().strip()
            if reply in cfg["but_replies"]:
                guess = concern_theme_for(cfg, note)
                err.write("Concern theme (%s) [%s]: " % (" · ".join(list(cfg["themes"]) + ["other"]), guess))
                err.flush()
                theme = inp.readline().strip() or guess
            try:
                record_review(led, a.run, c["domain"], reply, note, reviewer, theme)
                led.db.execute("COMMIT")
                led.db.execute("BEGIN")
                done += 1
                break
            except Invalid as e:
                err.write("; ".join(e.problems) + "\n> ")
                err.flush()
        if reply == "stop":
            break
    out = review_summary(led, a.run, reviewer, since)
    out["answered"] = done
    err.write("\n" + "\n".join(out["summary"]) + "\n")
    return out


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="desk.py", description="Signal-to-Pipeline Desk (gate, scorer, memory)")
    ap.add_argument("--target", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--rules", required=True)
    p = sub.add_parser("run-start"); p.add_argument("--run", required=True); p.add_argument("--date", required=True)
    p.add_argument("--budget", type=int); p.add_argument("--fixture", action="store_true"); p.add_argument("--backfill-reason")
    p.add_argument("--approved-credits", type=int, help="credits the user approved for this run (required unless --fixture)")
    p = sub.add_parser("cost"); p.add_argument("--run", required=True); p.add_argument("--step", required=True)
    p.add_argument("--credits", type=int, required=True); p.add_argument("--calls", type=int, default=1)
    p.add_argument("--model-calls", type=int, default=0); p.add_argument("--note")
    p.add_argument("--tokens", type=int, help="model tokens for this step, as reported by the agent run")
    p.add_argument("--model", help="model id, e.g. claude-opus-5-5 (priced in tools/model_prices.json)")
    for name in ("ingest", "evidence", "skeptic", "angles"):
        p = sub.add_parser(name); p.add_argument("--run", required=True); p.add_argument("file")
        if name == "ingest":
            p.add_argument("--transcribed", dest="coded_rows", action="store_false",
                           help="rows were typed by hand, not built by tools/fetch.py rows")
        if name == "evidence":
            p.add_argument("--dry-run", action="store_true", help="gate every item and report; save nothing")
    for name in ("prerank", "score", "render", "crm-propose", "skeptic-packet"):
        p = sub.add_parser(name); p.add_argument("--run", required=True)
        if name == "render":
            p.add_argument("--preview-proposal", help="render DESK-preview-<id>.md under a proposed tiers/line change; applies nothing")
    p = sub.add_parser("crm-apply"); p.add_argument("--run", required=True); p.add_argument("--approve", required=True)
    p = sub.add_parser("label"); p.add_argument("domain"); p.add_argument("label", choices=("keep", "reject"))
    p.add_argument("--reason", required=True); p.add_argument("--note"); p.add_argument("--synthetic", action="store_true")
    p.add_argument("--reviewer", help="required for a human label: a short name, nothing else"); p.add_argument("--run")
    p = sub.add_parser("review"); p.add_argument("--run", required=True); p.add_argument("--reviewer")
    p.add_argument("--queue", action="store_true", help="print the queue as JSON and exit")
    p.add_argument("--write", action="store_true", help="write runs/<run>/REVIEW-QUEUE.md ('later')")
    p = sub.add_parser("review-answer"); p.add_argument("--run", required=True); p.add_argument("--domain", required=True)
    p.add_argument("--reply", required=True); p.add_argument("--note"); p.add_argument("--reviewer", required=True)
    p.add_argument("--theme", help="concern theme for a 'keep but' reply (default: matched from the note, else 'other')")
    p = sub.add_parser("brief-context"); p.add_argument("--domain", required=True)
    p = sub.add_parser("review-summary"); p.add_argument("--run", required=True); p.add_argument("--reviewer", required=True)
    p.add_argument("--since", help="ISO time the session started")
    sub.add_parser("propose-rules")
    sub.add_parser("collection-plan")
    p = sub.add_parser("company-plan"); p.add_argument("--run", required=True)
    p.add_argument("--about", action="store_true", help="second pass: about/careers pages for accounts with size or stage unknown")
    p = sub.add_parser("company-snapshot"); p.add_argument("--run", required=True); p.add_argument("file")
    p = sub.add_parser("replay-proposal"); p.add_argument("proposal"); p.add_argument("--run")
    p = sub.add_parser("supersede"); p.add_argument("ids", nargs="+"); p.add_argument("--reason", required=True)
    p = sub.add_parser("apply-rule"); p.add_argument("proposal"); p.add_argument("--override")
    p = sub.add_parser("propose"); p.add_argument("--file", required=True)
    p = sub.add_parser("replay"); p.add_argument("--from", dest="from_v", type=int, required=True)
    p.add_argument("--to", dest="to_v", type=int, required=True); p.add_argument("--reason", required=True)
    p.add_argument("--run", help="run to replay on (default: latest scored live run)")
    sub.add_parser("skeptic-basis-backfill")
    sub.add_parser("status")
    p = sub.add_parser("verify-domain"); p.add_argument("--domain", required=True); p.add_argument("--snapshot", required=True)
    p.add_argument("--correct-to")
    sub.add_parser("audit-domains")
    p = sub.add_parser("set-run-date"); p.add_argument("--run", required=True); p.add_argument("--date", required=True)
    p.add_argument("--reason", required=True)
    p = sub.add_parser("check-domain"); p.add_argument("--domain", required=True)
    p.add_argument("--status", choices=("confirmed", "wrong"), required=True); p.add_argument("--evidence", required=True)
    a = ap.parse_args(argv)
    handlers = {"init": cmd_init, "run-start": cmd_run_start, "cost": cmd_cost, "ingest": cmd_ingest, "prerank": cmd_prerank,
                "evidence": cmd_evidence, "score": cmd_score, "skeptic": cmd_skeptic, "angles": cmd_angles, "render": cmd_render,
                "crm-propose": cmd_crm_propose, "crm-apply": cmd_crm_apply, "label": cmd_label, "propose-rules": cmd_propose_rules,
                "apply-rule": cmd_apply_rule, "status": cmd_status, "skeptic-packet": cmd_skeptic_packet, "check-domain": cmd_check_domain,
                "propose": cmd_propose, "replay": cmd_replay, "verify-domain": cmd_verify_domain,
                "audit-domains": cmd_audit_domains, "review": cmd_review, "review-answer": cmd_review_answer,
                "review-summary": cmd_review_summary, "supersede": cmd_supersede, "company-plan": cmd_company_plan, "company-snapshot": cmd_company_snapshot, "replay-proposal": cmd_replay_proposal, "skeptic-basis-backfill": cmd_skeptic_basis, "set-run-date": cmd_set_run_date, "collection-plan": cmd_collection_plan, "brief-context": cmd_brief_context}
    led = Ledger(a.target)
    try:
        led.db.execute("BEGIN")
        out = handlers[a.cmd](led, a)
        led.db.execute("COMMIT")
    except Invalid as e:
        led.db.execute("ROLLBACK")
        print(dump({"ok": False, "problems": e.problems}))
        return 2
    except Exception:
        led.db.execute("ROLLBACK")
        raise
    print(dump(dict(out, ok=True) if isinstance(out, dict) else out))
    return 3 if isinstance(out, dict) and out.get("stop") else 0


if __name__ == "__main__":
    sys.exit(main())
