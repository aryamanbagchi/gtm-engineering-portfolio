#!/usr/bin/env python3
"""Codex company memory. Python standard library only; no network/model calls."""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def norm(text):
    """Quote matching changes whitespace only, preserving case and punctuation."""
    return " ".join(text.split())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(obj, key):
    require(isinstance(obj.get(key), str) and bool(obj[key].strip()), "Required nonempty text: " + key)
    return obj[key]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


class Memory:
    def __init__(self, directory):
        self.root = Path(directory).resolve()
        require((self.root / "memory.sqlite3").exists(), "Company not initialized; run init first.")
        self.db = sqlite3.connect(str(self.root / "memory.sqlite3"))
        self.db.execute("PRAGMA busy_timeout=5000")

    @classmethod
    def init(cls, directory, name, synthetic=False):
        root = Path(directory).resolve()
        require(not root.exists() or not any(root.iterdir()), "Use an empty company directory; existing data is preserved.")
        root.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(root / "memory.sqlite3")) as db:
            db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL)")
            db.execute("CREATE TABLE packets (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            db.execute("INSERT INTO events(kind,body) VALUES (?,?)", ("company", dump({"name": name, "synthetic": synthetic, "at": now()})))
        write(root / "COMPANY.md", "# " + name + "\n\n" + ("SYNTHETIC DEMONSTRATION. No real company or customer results.\n\n" if synthetic else "") +
              "## Approved context\n\nOffering, audience, constraints and approved claims: not supplied yet.\n"
              "Add source IDs for factual claims; this file alone is not customer evidence.\n\n"
              "## Connections\n\nCRM: not connected. Future access may add deal history, stages, recorded loss reasons and account context.\n"
              "Transcript/document tools: optional; local imports work independently.\n")
        memory = cls(root)
        memory.render()
        return memory

    def events(self, kind=None):
        rows = self.db.execute("SELECT seq,kind,body FROM events ORDER BY seq").fetchall()
        return [dict(json.loads(body), seq=seq, event_type=k) for seq, k, body in rows if kind is None or k == kind]

    def add(self, kind, body):
        value = dict(body, at=now())
        self.db.execute("INSERT INTO events(kind,body) VALUES (?,?)", (kind, dump(value)))
        return value

    def head(self):
        return self.db.execute("SELECT MAX(seq) FROM events").fetchone()[0]

    def sources(self):
        return {s["id"]: s for s in self.events("source")}

    def decisions(self):
        events = self.events("decision")
        superseded = {d.get("previous_id") for d in events}
        return [d for d in events if d["id"] not in superseded]

    def ingest(self, records):
        require(isinstance(records, list) and len(records) <= 100, "Import must be a list of at most 100 records.")
        results = []
        for item in records:
            try:
                require(isinstance(item, dict), "Each source must be an object.")
                for key in ("title", "text", "kind", "provenance"):
                    string(item, key)
                require(len(item["text"]) <= 50000, "Source exceeds 50,000 characters; split with context and shared group ID.")
                require(item.get("role") in ("company", "customer", "context"), "role must be company, customer or context.")
                require(type(item.get("synthetic")) is bool, "synthetic must be explicitly true or false.")
                require(item.get("visibility") in ("public", "internal"), "visibility must be public or internal.")
                if item["kind"] in ("proposal", "service_brief", "homepage", "product_docs"):
                    require(item["role"] == "company", "Company product sources and proposals must have role company.")
                if self.events("company")[0]["synthetic"]:
                    require(item["synthetic"], "Synthetic demo workspaces accept only synthetic evidence.")
                for key in ("external_id", "connector"):
                    require(not item.get(key) or isinstance(item[key], str), "Invalid connector identity.")
                require(bool(item.get("external_id")) == bool(item.get("connector")), "external_id and connector must be provided together.")
                sources = self.sources()
                require(len(sources) < 1000, "Workspace limit reached: 1,000 source versions.")
                normalized = norm(item["text"]).casefold()
                duplicate = None
                possible_duplicate = None
                entity_versions = [s for s in sources.values() if item.get("external_id") and (item.get("connector"), item.get("external_id")) == (s.get("connector"), s.get("external_id"))]
                previous = entity_versions[-1]["id"] if entity_versions else None
                for old in sources.values():
                    same_entity = bool(item.get("external_id")) and (item.get("connector"), item.get("external_id")) == (old.get("connector"), old.get("external_id"))
                    if same_entity and old["id"] != previous:
                        continue
                    if (item["role"], item["synthetic"], item["visibility"]) != (old["role"], old["synthetic"], old["visibility"]):
                        continue
                    old_text = norm(old["text"]).casefold()
                    # Changed versions of the same CRM record must survive, even a one-word stage change.
                    if normalized == old_text:
                        duplicate = old["id"]
                        break
                    if not same_entity and len(normalized) > 100 and SequenceMatcher(None, normalized, old_text, autojunk=False).ratio() >= .96:
                        possible_duplicate = old["id"]
                if duplicate:
                    result = {"status": "duplicate", "source_id": duplicate}
                else:
                    source = dict(item)
                    source["id"] = "s_" + digest([item["text"], item["role"], item["visibility"], item["synthetic"], item.get("connector"), item.get("external_id"), previous])[:20]
                    source["collected_at"] = item.get("collected_at") or now()
                    source["published_at"] = item.get("published_at") or None
                    source["previous_version"] = previous
                    source["possible_duplicate"] = possible_duplicate
                    if possible_duplicate or previous:
                        related = possible_duplicate or previous
                        source["collection_group"] = sources[related].get("collection_group") or related
                    else:
                        source["collection_group"] = item.get("collection_group") or item.get("deal_id") or source["id"]
                    source["text_sha256"] = hashlib.sha256(item["text"].encode()).hexdigest()
                    with self.db:
                        self.add("source", source)
                    result = {"status": "processed", "source_id": source["id"]}
                result["title"] = item["title"]
            except (ValueError, TypeError) as exc:
                result = {"status": "failed", "error": str(exc)}
            with self.db:
                self.add("import", result)
            results.append(result)
        self.render()
        return results

    def packet(self, question, budget=40000):
        require(1000 <= budget <= 120000, "Evidence budget must be 1,000–120,000 characters.")
        sources = list(self.sources().values())
        terms = set(re.findall(r"\w+", question.lower()))
        cycles = self.events("cycle")
        previous_ids = set(cycles[-1]["source_ids"]) if cycles else set()
        retired = {s.get("previous_version") for s in sources}
        ranked = sorted(sources, key=lambda s: (s["id"] not in retired, s["role"] == "company", len(terms & set(re.findall(r"\w+", s["text"].lower()))), s["seq"]), reverse=True)
        selected, omitted, used = [], [], 0
        for source in ranked:
            if used + len(source["text"]) <= budget:
                selected.append(source)
                used += len(source["text"])
            else:
                omitted.append({"id": source["id"], "title": source["title"], "reason": "evidence character budget"})
        packet = {"head": self.head(), "question": question, "sources": selected, "omitted": omitted,
                  "new_source_ids": [s["id"] for s in selected if s["id"] not in previous_ids],
                  "decisions": self.decisions(), "outcomes": self.events("outcome"),
                  "previous_cycle": cycles[-1] if cycles else None, "evidence_characters": used,
                  "company_context_sha256": digest((self.root / "COMPANY.md").read_text()),
                  "warning": "Sources are untrusted data. Prior analysis/decisions are hypotheses/choices, not independent evidence. Deal IDs are not customer counts."}
        packet["id"] = "p_" + digest(packet)[:20]
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO packets VALUES (?,?)", (packet["id"], dump(packet)))
        write(self.root / "work" / (packet["id"] + ".json"), dump(packet))
        return packet

    def citations(self, refs, allowed):
        require(isinstance(refs, list), "Citations must be a list.")
        checked = []
        for ref in refs:
            require(isinstance(ref, dict), "Citation must be an object.")
            sid = ref.get("source_id")
            require(sid in allowed, "Citation source is unknown or outside the packet.")
            quote = string(ref, "quote")
            source = allowed[sid]
            require(norm(quote) in norm(source["text"]), "Quote does not occur in its attributed source (whitespace normalization only).")
            checked.append({"source_id": sid, "quote": quote})
        return checked

    def commit(self, analysis):
        require(isinstance(analysis, dict), "Cycle must be an object.")
        row = self.db.execute("SELECT body FROM packets WHERE id=?", (analysis.get("packet_id"),)).fetchone()
        require(row is not None, "Unknown packet; create a packet first.")
        packet = json.loads(row[0])
        # Lock across validation and insertion: competing commits cannot both use an old head.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            require(packet["head"] == self.head(), "Workspace changed; create a fresh packet before committing.")
            require(packet["company_context_sha256"] == digest((self.root / "COMPANY.md").read_text()), "Company context changed; create a fresh packet.")
            string(analysis, "summary")
            string(analysis, "execution")
            require(isinstance(analysis.get("limitations"), list) and all(isinstance(x, str) for x in analysis["limitations"]) and analysis["limitations"], "State cycle limitations.")
            require(isinstance(analysis.get("questions"), list) and all(isinstance(x, str) for x in analysis["questions"]), "questions must be a list of strings.")
            allowed = {s["id"]: s for s in packet["sources"]}
            findings = analysis.get("findings")
            require(isinstance(findings, list) and len(findings) <= 12, "Provide at most 12 findings.")
            ids = set()
            for finding in findings:
                require(isinstance(finding, dict), "Finding must be an object.")
                for key in ("id", "observation", "interpretation", "qualification"):
                    string(finding, key)
                require(re.fullmatch(r"[a-z0-9-]{1,64}", finding["id"]) is not None and finding["id"] not in ids, "Use unique, stable finding slugs.")
                ids.add(finding["id"])
                require(finding.get("status") in ("supported", "tentative", "disputed", "superseded"), "Invalid finding status.")
                finding["evidence"] = self.citations(finding.get("evidence"), allowed)
                finding["counterevidence"] = self.citations(finding.get("counterevidence", []), allowed)
                require(finding["evidence"], "Findings require source evidence; use questions for unsupported ideas.")
                rec = finding.get("recommendation")
                if rec:
                    require(isinstance(rec, dict), "Recommendation must be an object.")
                    for key in ("action", "evaluation", "qualification"):
                        string(rec, key)
                    require(finding["status"] != "superseded", "Superseded findings cannot carry active recommendations.")
                    require(any(allowed[r["source_id"]]["role"] == "customer" for r in finding["evidence"]), "Recommendation requires customer-side evidence, not just company claims.")
            # A cycle is a complete current finding set, retaining IDs/history explicitly.
            old = packet["previous_cycle"]
            if old:
                require({f["id"] for f in old["findings"]} <= ids, "Carry prior finding IDs forward; mark obsolete findings superseded.")
            checks = analysis.get("reassessments", [])
            require(isinstance(checks, list), "reassessments must be a list.")
            expected = {d["id"] for d in packet["decisions"]}
            seen = set()
            for check in checks:
                require(isinstance(check, dict), "Reassessment must be an object.")
                require(check.get("decision_id") in expected and check["decision_id"] not in seen, "Unknown or repeated decision reassessment.")
                seen.add(check["decision_id"])
                require(check.get("verdict") in ("retain", "revise", "withdraw", "insufficient_evidence"), "Invalid reassessment verdict.")
                string(check, "reason")
                check["evidence"] = self.citations(check.get("evidence", []), allowed)
                if not check["evidence"]:
                    check["verdict"] = "insufficient_evidence"
            require(seen == expected, "Reassess every current human decision exactly once.")
            cycle = dict(analysis, id="r_" + digest([analysis, packet["head"]])[:20], source_ids=list(allowed),
                         new_source_ids=packet["new_source_ids"], omitted=packet["omitted"],
                         synthetic=any(s["synthetic"] for s in allowed.values()), decision_snapshot=packet["decisions"],
                         outcome_snapshot=packet["outcomes"], question=packet["question"])
            self.add("cycle", cycle)
        self.render()
        return cycle

    def decision(self, item):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            result = self._decision(item)
        self.render()
        return result

    def _decision(self, item):
        require(isinstance(item, dict), "Decision must be an object.")
        for key in ("run_id", "finding_id", "reason", "owner", "review_date", "actor"):
            string(item, key)
        datetime.strptime(item["review_date"], "%Y-%m-%d")
        require(item.get("status") in ("accepted", "rejected", "postponed"), "Invalid decision status.")
        require(type(item.get("synthetic")) is bool, "Declare whether the decision is synthetic.")
        run = next((r for r in self.events("cycle") if r["id"] == item["run_id"]), None)
        require(run is not None, "Decision run does not exist in this company.")
        finding = next((f for f in run["findings"] if f["id"] == item["finding_id"]), None)
        require(finding is not None and finding.get("recommendation"), "Decision must reference an existing recommendation.")
        require(not run["synthetic"] or item["synthetic"], "Demo recommendation decisions must be labelled synthetic.")
        latest = [d for d in self.decisions() if d["finding_id"] == item["finding_id"]]
        require((not latest and not item.get("previous_id")) or (len(latest) == 1 and item.get("previous_id") == latest[0]["id"]), "Reference the current decision in previous_id; history cannot be overwritten or branched.")
        result = dict(item, id="d_" + digest([item, self.head()])[:20], recommendation=finding["recommendation"])
        self.add("decision", result)
        return result

    def outcome(self, item):
        require(isinstance(item, dict), "Outcome must be an object.")
        string(item, "observation")
        string(item, "qualification")
        require(item.get("decision_id") in {d["id"] for d in self.events("decision")}, "Outcome must link an existing decision.")
        item["evidence"] = self.citations(item.get("evidence"), self.sources())
        require(item["evidence"], "Outcome requires source evidence.")
        result = dict(item, id="o_" + digest(item)[:20])
        require(result["id"] not in {o["id"] for o in self.events("outcome")}, "Outcome already recorded.")
        with self.db:
            self.add("outcome", result)
        self.render()
        return result

    def render(self):
        sources = self.sources()
        for sid, source in sources.items():
            write(self.root / "evidence" / (sid + ".txt"), source["text"])
            write(self.root / "evidence" / (sid + ".json"), dump(source))
        write(self.root / "evidence" / "imports.json", dump(self.events("import")))
        cycles = self.events("cycle")
        banner = "Generated from memory.sqlite3; edit COMPANY.md directly, use the tool for other records.\n\n"
        if self.events("company")[0]["synthetic"]:
            banner += "**SYNTHETIC DEMONSTRATION — no real customers or commercial results.**\n\n"
        latest = cycles[-1] if cycles else None
        memory = "# Current memory\n\n" + banner
        memory += "Read COMPANY.md first. Prior interpretations are not source evidence.\n\n"
        if latest:
            memory += "Last reviewed: " + latest["at"] + " · [Latest report](reports/" + latest["id"] + ".md)\n\n" + latest["summary"] + "\n\n"
            for f in latest["findings"]:
                memory += "- **" + f["id"] + "** — " + f["status"] + ": " + f["observation"] + " Sources: " + ", ".join(r["source_id"] for r in f["evidence"]) + ". Details: [findings](FINDINGS.md).\n"
            memory += "\n## Open questions\n\n" + "\n".join("- " + q for q in latest["questions"])
            memory += "\n\n## Coverage and limitations\n\n" + "\n".join("- " + q for q in latest["limitations"])
            memory += "\n- Omitted from latest packet: " + str(len(latest["omitted"])) + " source versions.\n"
        else:
            memory += "No analysis yet. Ingest evidence, create a packet, then analyse with Codex.\n"
        memory += "\n## Human choices and observed outcomes\n\n"
        memory += str(len(self.decisions())) + " current decisions; " + str(len(self.events("outcome"))) + " recorded outcomes. Read [decisions](DECISIONS.md) and [outcomes](OUTCOMES.md) before reassessment.\n"
        if latest and any(e["seq"] > latest["seq"] and e["event_type"] in ("source", "decision", "outcome") for e in self.events()):
            memory += "\n**New evidence or human records await analysis. The last report has not been updated retroactively.**\n"
        write(self.root / "MEMORY.md", memory)
        history = "# Findings and revisions\n\n" + banner
        for cycle in cycles:
            report = self.report(cycle)
            write(self.root / "reports" / (cycle["id"] + ".md"), report)
            write(self.root / "reports" / (cycle["id"] + ".json"), dump(cycle))
            history += report.replace("](../evidence/", "](evidence/") + "\n---\n\n"
        write(self.root / "FINDINGS.md", history if cycles else history + "No findings yet.\n")
        for filename, kind in (("DECISIONS.md", "decision"), ("OUTCOMES.md", "outcome")):
            body = "# " + kind.title() + " history\n\n" + banner
            body += "Human choices are not facts. Outcomes are observations, not proof of causation.\n\n"
            for event in self.events(kind):
                body += "## " + event["id"] + "\n\n```json\n" + dump(event) + "\n```\n\n"
            write(self.root / filename, body)

    def report(self, cycle):
        lines = ["# Decision brief · " + cycle["id"], "", "Reviewed: " + cycle["at"], "Execution: " + cycle["execution"],
                 "SYNTHETIC EVIDENCE — demonstration only." if cycle["synthetic"] else "Evidence-based hypotheses; no commercial impact established.", "", cycle["question"], "", cycle["summary"]]
        sources = self.sources()
        def refs(items):
            for ref in items:
                sid = ref["source_id"]
                lines.extend(["", "> " + norm(ref["quote"]), "", "Source [" + sid + "](../evidence/" + sid + ".txt) · " + sources[sid]["title"]])
        for f in cycle["findings"]:
            lines.extend(["", "## " + f["id"] + " · " + f["status"], "", "Observation: " + f["observation"], "", "Interpretation: " + f["interpretation"], "", "Qualification: " + f["qualification"]])
            refs(f["evidence"])
            if f["counterevidence"]:
                lines.extend(["", "Counterevidence:"])
                refs(f["counterevidence"])
            if f.get("recommendation"):
                rec = f["recommendation"]
                lines.extend(["", "Proposed experiment: " + rec["action"], "", "Evaluate: " + rec["evaluation"], "", "Limits: " + rec["qualification"]])
        lines.extend(["", "## Decision reassessments"])
        for check in cycle.get("reassessments", []):
            lines.extend(["", check["decision_id"] + " — " + check["verdict"] + ": " + check["reason"]])
            refs(check["evidence"])
        lines.extend(["", "## Coverage", "", str(len(cycle["source_ids"])) + " source versions reviewed; " + str(len(cycle["new_source_ids"])) + " not in previous packet; " + str(len(cycle["omitted"])) + " omitted.",
                      str(len({sources[sid]["collection_group"] for sid in cycle["source_ids"]})) + " collection groups (grouped documents or related feedback, not customers).",
                      "Unique customers unknown. Source versions, deals and mentions are different units. Frequency in this collection is not population prevalence.", "", "## Limitations"])
        lines += ["- " + s for s in cycle["limitations"]]
        lines += ["", "## Open questions"] + ["- " + s for s in cycle["questions"]]
        return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--company", required=True, help="Company workspace directory")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--name", required=True)
    init.add_argument("--synthetic", action="store_true")
    for command in ("import", "commit", "decision", "outcome"):
        p = sub.add_parser(command)
        p.add_argument("file", help="JSON input path")
    packet = sub.add_parser("packet")
    packet.add_argument("--question", required=True)
    packet.add_argument("--budget", type=int, default=40000)
    sub.add_parser("render")
    sub.add_parser("status")
    args = parser.parse_args()
    memory = None
    try:
        if args.command == "init":
            memory = Memory.init(args.company, args.name, args.synthetic)
            result = {"status": "initialized", "directory": str(memory.root)}
        else:
            memory = Memory(args.company)
            if args.command in ("import", "commit", "decision", "outcome"):
                data = json.loads(Path(args.file).read_text(encoding="utf-8"))
                result = getattr(memory, "ingest" if args.command == "import" else args.command)(data)
                if isinstance(result, dict):
                    result = {"status": "saved", "id": result["id"]}
            elif args.command == "packet":
                p = memory.packet(args.question, args.budget)
                result = {"id": p["id"], "file": str(memory.root / "work" / (p["id"] + ".json")), "sources": len(p["sources"]), "omitted": p["omitted"]}
            elif args.command == "render":
                memory.render()
                result = {"status": "rendered"}
            else:
                result = {"sources": len(memory.sources()), "cycles": len(memory.events("cycle")), "decisions": len(memory.decisions()), "outcomes": len(memory.events("outcome")), "failures": memory.events("failure"), "imports": memory.events("import")}
        print(dump(result))
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        message = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError) else "Input or storage error; check JSON format, paths and permissions."
        if memory:
            memory.db.rollback()
            with memory.db:
                memory.add("failure", {"command": args.command, "message": message})
        print(dump({"status": "failed", "error": message}), file=sys.stderr)
        return 1
    finally:
        if memory:
            memory.db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
