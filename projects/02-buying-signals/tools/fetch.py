#!/usr/bin/env python3
"""Raw collection and full-page snapshots for the Signal-to-Pipeline Desk, saved by code.

Provenance paths (shown in DESK.md's method section):
  api          `scrape` / `search` call the Firecrawl REST API with FIRECRAWL_API_KEY read from the
               environment (never written to any file) and save the response body verbatim.
  agent_saved  when the API route is unavailable (no key in the environment, or egress blocked),
               Claude fetches through the Firecrawl MCP connector and saves each COMPLETE, untrimmed
               response with `register`. The file is hashed and marked agent_saved.

`rows` turns registered raw files into candidates.json by code (no retyping of rows).
`clean` turns a raw page into the full-page snapshot the quote gate and the skeptic read:
code-based cleanup only, rules versioned below, sha256 of raw and cleaned text recorded. A raw
page that names people is NOT stored; only its sha256 is.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk  # noqa: E402

CLEAN_RULES_VERSION = "clean-v5"  # v4 (CP11): company pages skip the form cut; v5 (CP12): company pages also drop logo walls
                                  # (runs of 4+ link/image-only lines) and hidden form-field names (utm_*, hs_*), by code
_CLEAN_V3_NOTE = None  # v2/v3 (CP4 review fix 6): a linked logo/wordmark keeps its link as [alt](url); v3 converts it before the contact-line screen (v2 dropped it: image URL digits looked like a phone number)
API = "https://api.firecrawl.dev/v1"
# 1 = the board's URL slug is usually the company's short name; 0 = slugs are not company names (e.g. a German media
# group's SmartRecruiters slug produced a junk domain in run 2026-11-17, so SmartRecruiters slugs are no longer used).
ATS_HOSTS = {"greenhouse.io": 1, "ashbyhq.com": 1, "lever.co": 1, "workable.com": 1, "smartrecruiters.com": 0,
             "myworkdayjobs.com": 0, "icims.com": 0, "grnh.se": 0, "bamboohr.com": 0, "recruitee.com": 0,
             "teamtailor.com": 0, "personio.de": 0, "personio.com": 0, "breezy.hr": 0, "jazzhr.com": 0,
             # payroll/HR-suite applicant tracking hosts: never the employer (run 2026-11-17 mapped one employer's job to
             # ultipro.com and another employer's job to adp.com)
             "ultipro.com": 0, "adp.com": 0, "paylocity.com": 0, "paycomonline.net": 0, "dayforcehcm.com": 0,
             "jobvite.com": 0, "taleo.net": 0, "successfactors.com": 0, "successfactors.eu": 0, "applytojob.com": 0,
             "rippling-ats.com": 0, "careers-page.com": 0, "pinpointhq.com": 0}
AGGREGATORS = {"indeed.com", "glassdoor.com", "linkedin.com", "ziprecruiter.com"}


def sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_dir(target, run):
    return desk.target_dir(target) / "runs" / run


def load_manifest(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"files": []}


# ---------------------------------------------------------------- raw responses
def register(target, run, tool, query, src, provenance="agent_saved"):
    data = Path(src).read_bytes()
    json.loads(data.decode("utf-8"))  # must be the complete JSON response
    raw = run_dir(target, run) / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    man_path = raw / "manifest.json"
    man = load_manifest(man_path)
    h = sha(data)
    if any(f["sha256"] == h for f in man["files"]):
        raise desk.Invalid("This response is already registered.")
    n = len(man["files"]) + 1
    name = "%02d-%s.json" % (n, re.sub(r"[^a-z0-9]+", "-", tool.lower()).strip("-"))
    (raw / name).write_bytes(data)
    man["files"].append({"file": name, "tool": tool, "query": query, "sha256": h, "provenance": provenance,
                         "saved_at": now(), "bytes": len(data)})
    desk.write(man_path, json.dumps(man, indent=2, ensure_ascii=False))
    return {"file": str(raw / name), "sha256": h, "provenance": provenance}


def api_call(path, body):
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        raise desk.Invalid("API route unavailable: FIRECRAWL_API_KEY is not set in this environment. "
                           "Fetch through the MCP connector and save the complete response with 'register' (agent_saved).")
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except OSError as e:
        raise desk.Invalid("API route unavailable (%s); use 'register' (agent_saved)." % e)


def api_save(target, run, tool, query, body_bytes):
    tmp = run_dir(target, run) / "raw" / ".incoming.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(body_bytes)
    try:
        return register(target, run, tool, query, tmp, provenance="api")
    finally:
        tmp.unlink()


# ---------------------------------------------------------------- rows by code
def domain_from(row):
    """(domain, domain_source) by fixed rules; (None, None) when nothing usable."""
    if row.get("company_domain"):
        return desk.registrable(row["company_domain"]), "board"
    for url in (row.get("apply_url"), row.get("url")):
        if not url:
            continue
        host = desk.registrable(url)
        if not host or host in AGGREGATORS:
            continue
        if host in ATS_HOSTS:
            if not ATS_HOSTS[host]:
                continue
            parts = [p for p in urlsplit(url).path.split("/") if p]
            slug = None
            if host in ("greenhouse.io", "lever.co", "ashbyhq.com") and parts:
                slug = parts[0]
            elif host == "workable.com" and urlsplit(url).hostname.startswith("apply.") and parts and parts[0] != "j":
                slug = parts[0]
            if slug and re.fullmatch(r"[A-Za-z0-9-]{2,40}", slug):
                return slug.lower() + ".com", "inferred_slug"
            continue
        return host, "company_page"
    return None, None


TOOL_NAMED_RX = re.compile(r"(Apollo|Instantly|Smartlead|La Growth Machine|HeyReach|Reply\.io|Woodpecker|Amplemarket|Outreach|Salesloft|lemlist)", re.I)


def rows_from_raw(target, run):
    raw = run_dir(target, run) / "raw"
    man = load_manifest(raw / "manifest.json")
    rows, checks = [], {}
    for f in man["files"]:
        data = json.loads((raw / f["file"]).read_text(encoding="utf-8"))
        if data.get("mode") == "posting":
            for r in data.get("results", []):
                checks[r["url"].rstrip("/")] = r
    for f in man["files"]:
        data = json.loads((raw / f["file"]).read_text(encoding="utf-8"))
        prov = "%s:%s" % (f["provenance"], f["file"])
        hint = {"hiring": "hiring_outbound", "leader": "sales_leader_hiring", "funding": "funding",
                "tool": "hiring_outbound"}.get(f["query"].split(":")[0], "hiring_outbound")
        results = []
        if "employers" in data:
            for e in data["employers"]:
                results += e.get("postings", [])
        results += data.get("results", []) if data.get("mode") == "market" else []
        for r in results:
            dom, src = domain_from(r)
            row = {"type": hint, "title": r.get("title"), "company": r.get("company"), "source_url": r["url"],
                   "fetch_tool": "firecrawl " + f["tool"], "fetched_at": r.get("checked_at"), "posted_at": r.get("posted_at"),
                   "board_status": "open" if r.get("status") == "open" else "unverified", "query": f["query"], "note": prov}
            if dom:
                row.update(domain=dom, domain_source=src)
            rows.append({k: v for k, v in row.items() if v})
        for w in (data.get("data", {}) or {}).get("web", []) if isinstance(data.get("data"), dict) else []:
            chk = checks.get(w["url"].rstrip("/"), {})
            r = dict(w, **{k: chk[k] for k in ("company", "posted_at", "status", "checked_at") if k in chk})
            dom, src = domain_from(r)
            row = {"type": hint, "title": re.sub(r"\s+[@-]\s+[^@-]+$", "", w["title"]) if "@" in w["title"] else w["title"],
                   "company": r.get("company"), "source_url": w["url"], "fetch_tool": "firecrawl " + f["tool"],
                   "fetched_at": r.get("checked_at") or f["saved_at"], "posted_at": r.get("posted_at"),
                   "board_status": "open" if r.get("status") == "open" else "unverified", "query": f["query"], "note": prov}
            if dom:
                row.update(domain=dom, domain_source=src)
            rows.append({k: v for k, v in row.items() if v})
        for call in (data.get("data", {}) or {}).get("alexandria", []) if isinstance(data.get("data"), dict) else []:
            for c in (call.get("data") or {}).get("data", []):
                if not c.get("domain"):
                    continue
                lr = c.get("latest_round") or {}
                rows.append({"type": "funding", "title": lr.get("stage_as_written") or lr.get("stage"), "company": c.get("name"),
                             "domain": desk.registrable(c["domain"]), "domain_source": "provider", "stage": lr.get("stage"),
                             "source_url": c.get("url"), "fetch_tool": "firecrawl alexandria fireround companies/search",
                             "fetched_at": f["saved_at"], "posted_at": lr.get("announced_on"), "board_status": "open",
                             "query": f["query"], "note": prov})
    return rows


# ---------------------------------------------------------------- full-page snapshots
FORM_CUT = re.compile(r"^\W*(apply for this job\s*$|autofill my application|indicates a required field|first name\W*$|"
                      r"create a job alert|submit application)", re.I)
TEAM_HEADING = re.compile(r"^#{1,6}\s*\W*(interview|hiring process|recruitment process|our process|how we hire|"
                          r"meet the team|hiring team|our story|näin aloitetaan|kaksi tapaa|jäikö)", re.I)
HEADING = re.compile(r"^(#{1,6})\s")


LINK_ONLY = re.compile(r"^\s*(?:[-*]\s*)?(?:\[?!\[[^\]]*\]\([^)]*\)\]?(?:\([^)]*\))?\s*|\[[^\]]{0,40}\]\([^)]*\)\s*)+$")
HIDDEN_FIELD = re.compile(r"^\s*(utm_[a-z_]+|hs_[a-z_]+|gclid|fbclid|msclkid|_ga|referrer_url|landing_page_url)\s*$", re.I)


def _company_page_noise(lines):
    """Company pages only (clean-v5): drop logo walls, i.e. runs of 4+ lines (blank lines allowed between) that hold nothing
    but images/links, and hidden form-field names. Returns (kept_lines, logo_wall_lines, hidden_field_lines)."""
    keep, wall, hidden, run = [], 0, 0, []

    def flush():
        nonlocal wall
        real = [l for l in run if l.strip()]
        if len(real) >= 4:
            wall += len(real)
        else:
            keep.extend(run)
        run.clear()
    for line in lines:
        if HIDDEN_FIELD.match(line):
            hidden += 1
            continue
        if LINK_ONLY.match(line) or (not line.strip() and run):
            run.append(line)
            continue
        flush()
        keep.append(line)
    flush()
    return keep, wall, hidden


def clean_page(text, redact_terms=(), page=None):
    """Code-only cleanup. Returns (cleaned_text, counts by rule). Company pages keep text after a sign-up form (clean-v4):
    the form cut exists for job pages, where everything below 'Apply for this job' is the application form."""
    counts = {"form_cut": 0, "sidebar_cut": 0, "team_section": 0, "contact_line": 0, "redacted_line": 0, "image_line": 0,
              "logo_link_kept": 0, "logo_wall": 0, "hidden_field": 0}
    lines = text.replace("\r\n", "\n").split("\n")
    if page == "company_home":
        lines, counts["logo_wall"], counts["hidden_field"] = _company_page_noise(lines)
    out, skip_level = [], None
    for i, line in enumerate(lines):
        if FORM_CUT.search(line) and page != "company_home":
            counts["form_cut"] = len(lines) - i
            break
        if desk.SIDEBAR_RE.search(line):
            counts["sidebar_cut"] = len(lines) - i
            break
        # before the contact-line screen: image URLs carry long digit runs that look like phone numbers
        linked_img = re.sub(r"\[!\[([^\]]*)\]\([^)]*\)\]\((https?://[^)\s]+)\)", lambda m: "[%s](%s)" % (m.group(1) or "logo", m.group(2)), line)
        if linked_img != line:   # header wordmark / logo link: the image goes, the employer link stays (domain evidence)
            counts["logo_link_kept"] += 1
            line = linked_img
        h = HEADING.match(line)
        if skip_level is not None:
            if h and len(h.group(1)) <= skip_level:
                skip_level = None
            else:
                counts["team_section"] += 1
                continue
        if TEAM_HEADING.search(line):
            skip_level = len(h.group(1)) if h else 6
            counts["team_section"] += 1
            continue
        if desk.personal_data_problems(line, "line"):
            counts["contact_line"] += 1
            continue
        if any(t.lower() in line.lower() for t in redact_terms):
            counts["redacted_line"] += 1
            continue
        if re.fullmatch(r"\s*!\[[^\]]*\]\([^)]*\)\s*", line):
            counts["image_line"] += 1
            continue
        line = re.sub(r"\\([-|_*#.\[\]()!])", r"\1", line)        # markdown escapes
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)              # bold
        line = re.sub(r"(?<![\w*])[_*]([^_*\n]+?)[_*](?![\w*])", r"\1", line)  # italics
        out.append(line)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"
    return cleaned, counts


def snapshot(target, run, raw_page, url, fetched_at, name, redact_file=None, tool="firecrawl_scrape (MCP)", provenance="agent_saved",
             note=None, page=None, cached_at=None):
    raw_text = Path(raw_page).read_text(encoding="utf-8")
    terms = [t.strip() for t in Path(redact_file).read_text(encoding="utf-8").splitlines() if t.strip()] if redact_file else []
    cleaned, counts = clean_page(raw_text, terms, page)
    header = ("FULL PAGE SNAPSHOT (main content, cleaned by tools/fetch.py %s): url %s · fetched %s%s · tool %s · provenance %s\n"
              "raw sha256 %s · cleaned sha256 %s\n\n" % (CLEAN_RULES_VERSION, url, fetched_at,
                                                         " · cached %s" % cached_at if cached_at else "", tool, provenance, sha(raw_text), sha(cleaned)))
    ev = desk.target_dir(target) / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    if not re.fullmatch(r"[a-z0-9.-]+-(full|home|about|careers)(-\d+)?\.md", name):
        raise desk.Invalid("snapshot name must look like <domain>-full.md (job page) or <domain>-home|about|careers.md (company page)")
    if page not in (None, "company_home"):
        raise desk.Invalid("page must be company_home or omitted")
    if (page == "company_home") != bool(re.search(r"-(home|about|careers)(-\d+)?\.md$", name)):
        raise desk.Invalid("company pages are named <domain>-home|about|careers.md and saved with --page company_home")
    out = ev / name
    if out.exists():
        raise desk.Invalid("%s exists; snapshots are never overwritten (use -full-2.md)." % name)
    desk.write(out, header + cleaned)
    man_path = ev / "manifest.json"
    man = load_manifest(man_path)
    man["files"].append({"file": name, "kind": "full_page", "url": url, "fetched_at": fetched_at, "run": run, "tool": tool,
                         "provenance": provenance, "clean_rules": CLEAN_RULES_VERSION, "raw_sha256": sha(raw_text),
                         "cleaned_sha256": sha(cleaned), "removed": counts, "redacted_terms": len(terms),
                         "redacted_terms_sha256": [sha(t.lower()) for t in terms], "raw_stored": False, "note": note,
                         "cached_at": cached_at, **({"page": page} if page else {})})
    desk.write(man_path, json.dumps(man, indent=2, ensure_ascii=False))
    return {"snapshot": "evidence/" + name, "removed": counts, "cleaned_sha256": sha(cleaned)}


# Company-data provider records (CP11): firmographics only. Keys are flattened to "path: value" lines; only allowlisted
# firmographic keys are written, and anything that looks like a person or contact detail is dropped. Weaker evidence than
# the company's own words: the card labels it "provider data".
# Matched against the LAST key of each path, lower-cased with '_' and '-' removed, so snake_case and camelCase both work
# (CP11 fix: 'totalEmployees' was dropped by the first, snake_case-only pattern).
PROVIDER_KEEP = re.compile(r"(name|domain|website|industr|descript|founded|employee|headcount|staff|size|funding|stage|round|type)")
PROVIDER_DROP = re.compile(r"email|phone|mobile|person|people|contact|founder|ceo|employee_list|linkedin|twitter|facebook|"
                           r"address|street|zip|postal|investor_name|first_name|last_name", re.I)


def _flatten(v, path=""):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _flatten(x, "%s.%s" % (path, k) if path else str(k))
    elif isinstance(v, list):
        if all(not isinstance(x, (dict, list)) for x in v):
            yield path, ", ".join(str(x) for x in v)
        else:
            for i, x in enumerate(v):
                yield from _flatten(x, "%s[%d]" % (path, i))
    elif v not in (None, ""):
        yield path, v


def provider_page(target, run, raw_file, domain, provider, fetched_at):
    """Register the provider's raw JSON (sha256, never edited) and write evidence/<domain>-provider.md: one deterministic
    'path: value' line per allowlisted firmographic field. The quote gate for provider values is an exact line match."""
    try:
        reg = register(target, run, "people_company_enrich (%s)" % provider, "company: %s" % domain, raw_file, provenance="agent_saved")
    except desk.Invalid:   # already registered: regenerate the page from the same raw record (no new call)
        h = sha(Path(raw_file).read_bytes())
        hit = [(m, f) for m in desk.target_dir(target).glob("runs/*/raw/manifest.json") for f in load_manifest(m)["files"]
               if f["sha256"] == h]
        if not hit:
            raise
        reg = {"file": str(hit[0][0].parent / hit[0][1]["file"]), "sha256": h}
    data = json.loads(Path(raw_file).read_text(encoding="utf-8"))
    lines = []
    for path, v in _flatten(data):
        last = re.sub(r"\[\d+\]$", "", path.split(".")[-1]).lower().replace("_", "").replace("-", "")
        if PROVIDER_KEEP.search(last) and not PROVIDER_DROP.search(path) and not desk.personal_data_problems(str(v), "v"):
            lines.append("%s: %s" % (path, str(v).replace("\n", " ")))
    ev = desk.target_dir(target) / "evidence"
    n, name = 1, "%s-provider.md" % desk.registrable(domain)
    while (ev / name).exists():   # pages are never overwritten: a regenerated page gets -provider-2.md, -3, ...
        n += 1
        name = "%s-provider-%d.md" % (desk.registrable(domain), n)
    out = ev / name
    body = "\n".join(lines) + "\n"
    header = ("PROVIDER RECORD (company data from %s via Firecrawl Alexandria; NOT the company's own words): domain %s · fetched %s · "
              "raw %s sha256 %s\n\n" % (provider, domain, fetched_at, reg["file"].split("/raw/")[-1], reg["sha256"]))
    desk.write(out, header + body)
    man_path = ev / "manifest.json"
    man = load_manifest(man_path)
    man["files"].append({"file": name, "kind": "full_page", "page": "provider_record", "url": "provider:%s/%s" % (provider, domain),
                         "fetched_at": fetched_at, "run": run, "tool": "people_company_enrich", "provenance": "agent_saved",
                         "clean_rules": "provider-v1", "raw_sha256": reg["sha256"], "cleaned_sha256": sha(body), "raw_stored": True,
                         "note": "firmographics only; person/contact fields dropped by code"})
    desk.write(man_path, json.dumps(man, indent=2, ensure_ascii=False))
    return {"snapshot": "evidence/" + name, "fields": len(lines), "raw": reg["file"]}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fetch.py")
    ap.add_argument("--target", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("register"); p.add_argument("--run", required=True); p.add_argument("--tool", required=True)
    p.add_argument("--query", required=True, help="prefix hiring:/leader:/tool:/funding:/check: then the query"); p.add_argument("--file", required=True)
    p = sub.add_parser("scrape"); p.add_argument("--run", required=True); p.add_argument("--url", required=True)
    p = sub.add_parser("search"); p.add_argument("--run", required=True); p.add_argument("--query", required=True)
    p = sub.add_parser("rows"); p.add_argument("--run", required=True)
    p = sub.add_parser("clean"); p.add_argument("--run", required=True); p.add_argument("--raw-page", required=True)
    p.add_argument("--url", required=True); p.add_argument("--fetched-at", required=True); p.add_argument("--name", required=True)
    p.add_argument("--redact-file"); p.add_argument("--note")
    p.add_argument("--page", choices=("company_home",), help="a company homepage/about page (CP10 company snapshot)")
    p.add_argument("--cached-at", help="Firecrawl metadata.cachedAt when the page came from its cache (CP11 freshness)")
    p = sub.add_parser("provider-page"); p.add_argument("--run", required=True); p.add_argument("--file", required=True)
    p.add_argument("--domain", required=True); p.add_argument("--provider", required=True); p.add_argument("--fetched-at", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "register":
            out = register(a.target, a.run, a.tool, a.query, a.file)
        elif a.cmd == "scrape":
            out = api_save(a.target, a.run, "scrape", a.url, api_call("/scrape", {"url": a.url, "formats": ["markdown"], "onlyMainContent": True}))
        elif a.cmd == "search":
            out = api_save(a.target, a.run, "search", a.query, api_call("/search", {"query": a.query, "limit": 20}))
        elif a.cmd == "rows":
            rows = rows_from_raw(a.target, a.run)
            path = run_dir(a.target, a.run) / "candidates.json"
            desk.write(path, json.dumps({"_note": "Built by tools/fetch.py rows from runs/%s/raw/ (see manifest.json for provenance)." % a.run,
                                         "rows": rows}, indent=1, ensure_ascii=False))
            out = {"rows": len(rows), "file": str(path)}
        elif a.cmd == "provider-page":
            out = provider_page(a.target, a.run, a.file, a.domain, a.provider, a.fetched_at)
        else:
            out = snapshot(a.target, a.run, a.raw_page, a.url, a.fetched_at, a.name, a.redact_file, note=a.note, page=a.page,
                           cached_at=a.cached_at)
    except desk.Invalid as e:
        print(json.dumps({"ok": False, "problems": e.problems}, indent=2, ensure_ascii=False))
        return 2
    print(json.dumps(dict(out, ok=True), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
