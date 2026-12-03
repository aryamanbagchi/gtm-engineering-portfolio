from html import escape as e


def render_report(run):
    result, snapshot = run["result"], run["snapshot"]
    def citations(items):
        return "".join('<blockquote>' + e(c["quote"]) + '<footer><a href="#' + e(c["source_id"]) + '">' + e(c.get("title", c["source_id"])) + '</a> · verified text span</footer></blockquote>' for c in items)
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Customer intelligence report</title><style>body{font:16px/1.65 system-ui;max-width:900px;margin:50px auto;padding:0 24px;color:#18322f;background:#faf9f5}h1{font-size:38px;line-height:1.1}h2{margin-top:40px}h3{margin-bottom:8px}section{border-top:1px solid #cbd6d1;padding:16px 0}blockquote{border-left:3px solid #33826b;margin:16px 0;padding:8px 20px;background:white}footer,small{color:#56675f}pre{white-space:pre-wrap;word-break:break-word;font:14px/1.6 system-ui}a{color:#096650}@media print{body{margin:0;background:white}section{break-inside:avoid}details{display:block}}</style>']
    parts += ['<p>RESEARCH MEMO · PORTFOLIO PROTOTYPE</p><h1>' + e(snapshot["company"]["name"]) + '</h1>',
              '<p>Customer Intelligence &amp; Positioning Engine</p><p>Saved ' + e(run["created_at"]) + ' · ' + e(run["mode"]) + ' · ' + e(run["provider"]["model"]) + '</p>',
              '<p>Observations → interpretations → testable hypotheses. No commercial results claimed.</p>',
              '<p>' + e(str(result["counts"]["sources"])) + ' source groups · ' + str(result["counts"]["feedback_items"]) + ' feedback items · ' + str(result["counts"]["mentions"]) + ' distinct cited spans · unique customers unknown.</p>', '<h2>Customer insights</h2>']
    if run["mode"] == "learning":
        parts += ['<h2>Company learning cycle</h2><p>' + e(result["summary"]) + '</p><p>Company context is updated from evidence and decisions. The model is not retrained. Synthetic material demonstrates behavior only.</p>']
        for rec in result["recommendations"]:
            parts += ['<section><h3>' + e(rec["title"]) + '</h3><p>' + e(rec["observation"]) + '</p><p><b>Action:</b> ' + e(rec["action"]) + '</p><p>' + e(rec["rationale"]) + '</p>', citations(rec["evidence"]), '<p><b>Counterevidence</b></p>', citations(rec["counterevidence"]), '<p>' + e(rec["uncertainty"]) + '</p><p><b>Evaluate:</b> ' + e(rec["evaluation"]) + '</p></section>']
        for reassessment in result["reassessments"]:
            parts += ['<h3>Earlier decision: ' + e(reassessment["verdict"]) + '</h3><p>' + e(reassessment["explanation"]) + '</p><p>' + e(reassessment["next_action"]) + '</p>', citations(reassessment["evidence"])]
        parts += ['<h2>Human decision history in this snapshot</h2>']
        for d in snapshot.get("decisions", []):
            parts += ['<section><h3>' + e(d["recommendation_title"]) + ' · ' + e(d["status"]) + '</h3><p><b>Action:</b> ' + e(d["action"]) + '</p><p><b>Reason:</b> ' + e(d["reason"]) + '</p><p><b>Intended outcome:</b> ' + e(d["intended_outcome"]) + '</p><p>Owner: ' + e(d["owner"]) + ' · Review: ' + e(d["review_date"]) + '</p></section>']
    if result.get("brief"):
        brief = result["brief"]
        parts += ['<h2>Reviewed decision brief · ' + e(brief["decision"]) + '</h2><p>' + e(brief["summary"]) + '</p><p><b>Next move:</b> ' + e(brief["next_step"]) + '</p>',
                  '<h3>Unanswered questions</h3><ul>' + ''.join('<li>' + e(q) + '</li>' for q in brief["unanswered_questions"]) + '</ul>',
                  '<h3>Internal evidence that could clarify</h3><ul>' + ''.join('<li>' + e(q) + '</li>' for q in brief["internal_data_needed"]) + '</ul>']
    if result.get("challenge"):
        c = result["challenge"]
        parts += ['<h2>Challenge result · ' + e(c["verdict"]) + '</h2><p><b>Previous:</b> ' + e(c["previous_statement"]) + '</p><p><b>After:</b> ' + e(c["current_statement"]) + '</p><p>' + e(c["explanation"]) + '</p>', citations(c["evidence"])]
    if result.get("review"):
        parts += ['<h2>What changed under model review</h2><p>Separate model criticism, not human approval or a semantic accuracy guarantee.</p>']
        for d in result["review"]:
            parts += ['<section><h3>' + e(d["item_id"]) + ' · ' + e(d["verdict"]) + '</h3><p><b>Draft:</b> ' + e(d["before"]) + '</p><p><b>After:</b> ' + e(d["after"]) + '</p><p>' + e(d["reason"]) + '</p><p><b>Remaining gap:</b> ' + e(d["remaining_gap"]) + '</p></section>']
    if run.get("events"):
        parts += ['<h2>Research notebook</h2><p>Bounded investigation. Source text and private context are excluded from public discovery; all evidence is sent to OpenAI for analysis.</p>']
        for event in run["events"]:
            parts += ['<p><b>' + e(event["stage"]) + ':</b> ' + e(event["detail"]) + '</p>']
        for attempt in run.get("research", {}).get("attempts", []):
            parts += ['<p>' + e(attempt["status"]) + ' · <a href="' + e(attempt["url"]) + '">' + e(attempt["title"]) + '</a> · ' + e(attempt["message"]) + '</p>']
    if run.get('review_notes'):
        parts += ['<h2>Engineering review · qualifications found</h2><ul>' + ''.join('<li>' + e(n) + '</li>' for n in run['review_notes']) + '</ul>']
    for f in result["findings"]:
        parts += ['<section><small>' + e(f["category"]) + ' · ' + str(f["support_records"]) + ' supporting records</small><h3>' + e(f["title"]) + '</h3><p><b>Interpretation:</b> ' + e(f["interpretation"]) + '</p>', citations(f["evidence"]), '<p><b>Qualification:</b> ' + e(f["qualification"]) + '</p>']
        if f["counterevidence"]:
            parts += ['<h4>Counterevidence / qualifying context</h4>', citations(f["counterevidence"])]
        parts += ['</section>']
    parts += ['<h2>Positioning opportunities</h2>']
    for o in result["opportunities"]:
        parts += ['<section><small>' + e(o["priority"]) + '</small><h3>' + e(o["title"]) + '</h3><p><b>Concern:</b> ' + e(o["concern"]) + '</p><p>Linked findings: ' + e(', '.join(o["finding_ids"])) + '</p>', citations(o["website_evidence"]), '<p>' + e(o["rationale"]) + '</p><blockquote><b>Draft ' + e(o["experiment_type"]) + ':</b> ' + e(o["proposed_copy"]) + '</blockquote><p><b>Evaluate:</b> ' + e(o["evaluation"]) + '</p><p>' + e(o["qualification"]) + '</p><p>' + e(o["priority_reason"]) + '</p></section>']
    parts += ['<h2>Claims and limits</h2>']
    for c in result["claim_checks"]:
        parts += ['<section><h3>' + e(c["claim"]) + '</h3><p>' + 'Unverified · human fact check required. Model assessment: ' + e(c["assessment"]) + ' (interpretation of supplied text)</p><p>' + e(c["explanation"]) + '</p>', citations(c["customer_evidence"] + c["product_evidence"]), '</section>']
    parts += ['<ul>' + ''.join('<li>' + e(t) + '</li>' for t in result["limitations"]) + '</ul>']
    for issue in result["validation_issues"]:
        parts += ['<p>Rejected: ' + e(issue["id"]) + ' — ' + e(issue["reason"]) + '</p>']
    parts += ['<h2>Original evidence &amp; provenance</h2><p>Text below is the complete supplied record, which may itself be an excerpt. Unknown publication dates are not inferred.</p>']
    for s in snapshot["sources"]:
        parts += ['<section id="' + e(s["id"]) + '"><h3>' + e(s["title"]) + '</h3><p>' + e(s["id"]) + ' · ' + e(s["kind"]) + (' · SYNTHETIC' if s["synthetic"] else '') + '</p><p>Published: ' + e(s["published_at"] or 'unknown') + ' · Collected: ' + e(s["collected_at"]) + '</p>']
        if s["url"]:
            parts += ['<p><a href="' + e(s["url"], quote=True) + '">Original source</a></p>']
        parts += ['<p>Access: ' + e(s.get("visibility", "public")) + '</p><p>' + e(s["provenance"]) + '</p><pre>' + e(s["text"]) + '</pre></section>']
    parts += ['<h2>Import audit</h2>']
    for item in snapshot["imports"]:
        parts += ['<p>' + e(item["input"].get("title", "Untitled input")) + ' · ' + e(item["status"]) + ' · ' + e(item["message"]) + '</p>']
    parts += ['</html>']
    return ''.join(parts)

