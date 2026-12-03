"""Bounded research → evidence → analysis → skeptical review. No shell or arbitrary tools."""
from urllib.parse import urlparse
import hashlib
from typing import List, Literal, Optional
from pydantic import Field
from . import store, provider
from .models import StrictModel, AnalysisOutput, Citation
from .analysis import call_model, passage_catalog, validate_analysis, constrain_citations
from .evidence import import_items, canonical_url

VERSION = "decision-research-v1.1"
LIMITS = {"model_requests": 6, "search_tool_calls": 3, "page_reads": 6, "automatic_retries": 0}


class ResearchTask(StrictModel):
    question: str
    query: str
    purpose: Literal["customer_experience", "existing_resources", "counterevidence"]


class ResearchPlan(StrictModel):
    decision: str
    audience: str
    tasks: List[ResearchTask] = Field(min_length=1, max_length=3)
    stopping_rule: str


class DecisionBrief(StrictModel):
    decision: Literal["investigate", "test_candidate", "insufficient_evidence", "product_or_onboarding"]
    summary: str
    next_step: str
    audience: str
    unanswered_questions: List[str]
    internal_data_needed: List[str]


class ReviewDecision(StrictModel):
    item_type: Literal["finding", "opportunity"]
    item_id: str
    verdict: Literal["retained", "revised", "withdrawn"]
    reason: str
    remaining_gap: str
    evidence_fit: Literal["supported_within_scope", "overstated", "unsupported"]
    resource_check: str
    alternative_explanation: str


class ChallengeAssessment(StrictModel):
    verdict: Literal["retained", "revised", "withdrawn", "inconclusive"]
    previous_statement: str
    current_statement: str
    explanation: str
    evidence: List[Citation]


class ReviewedOutput(StrictModel):
    analysis: AnalysisOutput
    brief: DecisionBrief
    reviews: List[ReviewDecision]
    challenge: Optional[ChallengeAssessment]


def skill(name):
    return (store.ROOT / "skills" / name / "SKILL.md").read_text()


def public_brief(snapshot):
    """Only these UI-labelled public fields may enter a search-enabled request.

    Neither source text nor company context nor prior findings are included.
    """
    company = snapshot["company"]
    home = next((s["url"] for s in snapshot["sources"] if s["kind"] == "homepage" and s.get("visibility", "public") == "public"), "")
    return {"company_name": company["name"], "audience": company.get("audience", ""),
            "question": company.get("question", "Which concern deserves a messaging experiment?"), "homepage_url": home}


def discovered_urls(body):
    """Accept URLs only from tool metadata/annotations, never generated prose."""
    found = []
    for item in body.get("output", []):
        for part in item.get("content", []):
            found.extend(a for a in part.get("annotations", []) if a.get("type") == "url_citation")
        if item.get("type") == "web_search_call":
            found.extend(item.get("action", {}).get("sources", []))
    result, seen = [], set()
    for item in found:
        url = item.get("url", "")
        try:
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (443, None):
                continue
            key = canonical_url(url)
        except ValueError:
            continue
        if key not in seen:
            seen.add(key)
            result.append({"url": url, "title": (item.get("title") or (parsed.hostname + parsed.path))[:200]})
    return result[:24]


def company_kind(url, home):
    h, official = urlparse(url).hostname or "", urlparse(home).hostname or ""
    base = official.removeprefix("www.")
    if h.split(".")[0] in ("community", "forum", "forums", "discuss", "discourse"):
        return "discussion"
    if base and (h == base or h.endswith("." + base)):
        return "homepage" if canonical_url(url) == canonical_url(home) else "product_docs"
    if h in ("reddit.com", "www.reddit.com", "trustpilot.com", "www.trustpilot.com"):
        return "discussion"
    return "research_context"


def restore_citations(raw, catalog):
    for group, fields in (("findings", ("evidence", "counterevidence")), ("opportunities", ("website_evidence",)), ("claim_checks", ("customer_evidence", "product_evidence"))):
        for item in raw[group]:
            for field in fields:
                item[field] = [dict(catalog[c["passage_id"]]) for c in item[field]]
    return raw


def apply_review(draft, reviewed, sources):
    """Review cannot silently introduce advice or omit a decision on a draft item."""
    reviewed = ReviewedOutput.model_validate(reviewed).model_dump()
    audit, edited = [], reviewed["analysis"]
    for group, kind in (("findings", "finding"), ("opportunities", "opportunity")):
        originals = {i["id"]: i for i in draft[group]}
        decisions = [d for d in reviewed["reviews"] if d["item_type"] == kind]
        by_id = {}
        for decision in decisions:
            if decision["item_id"] in by_id or decision["item_id"] not in originals:
                raise ValueError("Reviewer returned an unknown or duplicate decision ID")
            by_id[decision["item_id"]] = decision
        if set(by_id) != set(originals):
            raise ValueError("Reviewer did not explicitly assess every draft finding and opportunity")
        accepted, seen = [], set()
        for item in edited[group]:
            if item["id"] not in originals or item["id"] in seen:
                raise ValueError("Reviewer introduced a new or duplicate item instead of reviewing the draft")
            seen.add(item["id"])
            decision = by_id[item["id"]]
            if decision["evidence_fit"] == "unsupported":
                decision["verdict"] = "withdrawn"
                continue
            if decision["evidence_fit"] == "overstated" and item == originals[item["id"]]:
                decision["verdict"] = "withdrawn"
                decision["reason"] += " System gate: an overstated item was not revised."
                continue
            if decision["verdict"] == "withdrawn":
                continue
            if decision["verdict"] == "retained" and item != originals[item["id"]]:
                decision["verdict"] = "revised"
            accepted.append(item)
        if any(d["verdict"] != "withdrawn" and d["item_id"] not in seen for d in decisions):
            raise ValueError("Reviewer omitted an item it claimed to retain")
        edited[group] = accepted
        for original in originals.values():
            decision = by_id[original["id"]]
            current = next((i for i in accepted if i["id"] == original["id"]), None)
            audit.append(dict(decision, before=original["interpretation"] if kind == "finding" else original["rationale"],
                              after=(current["interpretation"] if kind == "finding" else current["rationale"]) if current else "Withdrawn from the decision brief"))
    result = validate_analysis(edited, sources)
    result["brief"] = reviewed["brief"]
    result["review"] = audit
    # Conservative system gate: a model cannot label absent or sample-only advice ready to test.
    if result["brief"]["decision"] == "test_candidate" and not any(o["priority"] == "Review for a test" for o in result["opportunities"]):
        result["brief"]["decision"] = "investigate" if result["findings"] else "insufficient_evidence"
        result["brief"]["next_step"] = "Resolve the evidence qualifications before planning a messaging test. " + result["brief"]["next_step"]
    challenge = reviewed["challenge"]
    if challenge:
        from .evidence import quote_span
        by_source = {s["id"]: s for s in sources}
        refs = []
        for c in challenge["evidence"]:
            s = by_source.get(c["source_id"])
            if not s:
                raise ValueError("Challenge cites an unknown source")
            refs.append(dict(c, **quote_span(s["text"], c["quote"]), title=s["title"], synthetic=s["synthetic"]))
        challenge["evidence"] = refs
        if not refs:
            challenge["verdict"] = "inconclusive"
        result["challenge"] = challenge
    return result, edited


def execute_agent(study_id, run, snapshot):
    run.update(agent_version=VERSION, limits=LIMITS, events=[], calls=[], research={"candidates": [], "attempts": []},
               skill_hashes={p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (store.ROOT/"skills").glob("*/SKILL.md")})
    def event(stage, detail):
        run["stage"] = stage
        run["events"].append({"at": store.now(), "stage": stage, "detail": detail})
        store.save_run(study_id, run)
    try:
        brief = public_brief(snapshot)
        parent = None
        if run.get("parent_run_id"):
            prior = next(r for r in store.get_study(study_id)["runs"] if r["id"] == run["parent_run_id"])
            parent = next(f for f in prior["result"]["findings"] if f["id"] == run["finding_id"])
        if run.get("public_research"):
            event("Planning the investigation", "Planning from the labelled public brief only; internal source text and context are excluded.")
            plan, meta, _ = provider.request(skill("research-planning"), dict(brief, challenge=bool(parent), current_date=store.now()[:10]), ResearchPlan.model_json_schema(), "planning", tokens=1400)
            plan = ResearchPlan.model_validate(plan).model_dump()
            if {t["purpose"] for t in plan["tasks"]} != {"customer_experience", "existing_resources", "counterevidence"}:
                raise ValueError("Research plan must cover customer experience, existing resources and counterevidence exactly once")
            run["plan"] = plan
            run["calls"].append(meta)
            event("Researching public sources", "Seeking customer experiences, existing product resources, and contrary evidence. At most 3 search tool calls.")
            candidates, known = [], set()
            for task in plan["tasks"]:
                event("Searching " + task["purpose"].replace("_", " "), task["query"])
                # A plain query prevents non-reasoning search models from searching a serialized JSON object.
                _, meta, body = provider.request(skill("public-research"), task["query"][:600], name="discovery", search=True, tokens=700)
                run["calls"].append(meta)
                for candidate in discovered_urls(body):
                    key = canonical_url(candidate["url"])
                    if key not in known:
                        known.add(key)
                        candidates.append(candidate)
            run["research"]["candidates"] = candidates
            # Round-robin official and community pages; do not let one group exhaust all reads.
            existing = {canonical_url(s["url"]) for s in snapshot["sources"] if s["url"]}
            official, community = [], []
            for item in candidates:
                if canonical_url(item["url"]) in existing:
                    run["research"]["attempts"].append(dict(item, status="already_saved", message="Existing source retained; no duplicate page read."))
                    continue
                (official if company_kind(item["url"], brief["homepage_url"]) in ("homepage", "product_docs") else community).append(item)
            selected = []
            for i in range(6):
                pool = official if i % 2 == 0 else community
                if not pool:
                    pool = community if community else official
                if pool:
                    selected.append(pool.pop(0))
            for item in selected:
                event("Reading and checking sources", "Reading %s; failed or duplicate reads remain in the audit." % item["url"])
                records = import_items(study_id, [dict(item, kind=company_kind(item["url"], brief["homepage_url"]), unit="document", visibility="public",
                    provenance="Discovered through OpenAI web-search tool metadata. Independently fetched page text; public access does not establish reuse rights. Publication date unknown unless supplied separately.")])
                run["research"]["attempts"].append(dict(item, **{k: records[0][k] for k in ("status", "message", "source_id")}))
            fresh = store.get_study(study_id)
            fresh.pop("runs")
            snapshot = fresh
            run["snapshot"] = snapshot
            event("Research collection saved", "%d newly processed pages; publication dates remain unknown when not verified." % sum(a["status"] == "processed" for a in run["research"]["attempts"]))
        else:
            event("Using supplied evidence only", "Public discovery disabled. Source text is sent only to the analysis provider, with no search tools.")
        sources = snapshot["sources"]
        if not any(s["role"] == "customer" for s in sources):
            raise ValueError("No customer evidence was collected. Inspect failed source reads or import authorised feedback, then rerun.")
        event("Analysing the customer decision", "Applying audience, motivation and positioning skills; selecting exact stored passages.")
        company = dict(snapshot["company"])
        company["research_question"] = brief["question"]
        if parent:
            company["finding_to_challenge"] = parent
        raw, meta = call_model(company, sources, extra_instructions=skill("customer-analysis") + "\n" + skill("positioning"))
        meta["stage"] = "analysis"
        run["calls"].append(meta)
        run["draft_output"] = raw
        # Save baseline before review, including deterministic quote-gate outcomes.
        run["draft_result"] = validate_analysis(raw, sources)
        event("Challenging the draft", "Checking scope, dates, existing resources, alternative explanations and unsupported promises. Review is model criticism, not human approval.")
        catalog = passage_catalog(sources)
        schema = ReviewedOutput.model_json_schema()
        constrain_citations(schema, catalog, sources)
        metadata = [{k: v for k, v in s.items() if k != "text"} for s in sources]
        scope_checks = []
        for finding in run["draft_result"]["findings"]:
            source_ids = {c["source_id"] for c in finding["evidence"]}
            supporting = [s for s in sources if s["id"] in source_ids]
            scope_checks.append({"finding_id": finding["id"], "support_records": len(source_ids),
                "dates": [s["published_at"] or "unknown" for s in supporting],
                "required_check": "If only one record supports this: rewrite title to explicitly say one contributor/post/account. Do not use a plural audience as a proven pattern. Keep historical dates and reported-opinion attribution in main wording."})
        reviewed, meta, _ = provider.request(skill("critical-review") + "\n" + skill("experiment-design"),
            {"company": company, "source_metadata": metadata, "passage_catalog": catalog, "draft": raw, "previous_finding": parent,
             "deterministic_scope_checks": scope_checks}, schema, "review", tokens=8000, reviewer=True)
        run["calls"].append(meta)
        restore_citations(reviewed["analysis"], catalog)
        if reviewed["challenge"]:
            reviewed["challenge"]["evidence"] = [dict(catalog[c["passage_id"]]) for c in reviewed["challenge"]["evidence"]]
        result, final = apply_review(raw, reviewed, sources)
        if not parent:
            result.pop("challenge", None)
        result["limitations"].extend([
            "A separate model review can catch errors but shares model biases; it is not independent verification or human approval.",
            "Research is bounded and may miss relevant sources. Search summaries are discovery aids, never customer quotations.",
            "Public evidence supports exploratory hypotheses. Relevant authorised internal evidence can improve company fit, but does not guarantee correctness."])
        if any(a["status"] == "failed" for a in run["research"]["attempts"]):
            result["limitations"].append("Some discovered pages could not be processed. Review the visible research and import audit before acting.")
        run.update(result=result, raw_output=final, status="completed", completed_at=store.now(), error=None,
                   provider={"model": run["calls"][-1]["model"], "usage": {"total_tokens": sum((c.get("usage") or {}).get("total_tokens", 0) for c in run["calls"])}})
        event("Decision brief saved", "Draft, review decisions, source attempts, model usage and final evidence snapshot retained. Stopped at configured research budget.")
    except Exception as exc:
        message = str(exc) if type(exc) is ValueError else "Research workflow failed (%s). Saved evidence and stage history remain available; no partial final recommendation accepted." % type(exc).__name__
        run.update(status="failed", error=message[:500])
        event("Investigation interrupted", run["error"])
