"""Replay an authored two-cycle example. No live model call, connector or real decisions."""
import argparse
import copy
import json
from pathlib import Path

from tools.memory import Memory, dump, write


def build(directory):
    project = Path(__file__).resolve().parents[1]
    fixture = json.loads((project / "samples/b2b-learning.json").read_text())
    m = Memory.init(directory, fixture["company"]["name"], synthetic=True)
    try:
        write(m.root / "COMPANY.md", "# Fictional · Northstar Automation\n\n"
              "**Entirely synthetic demonstration.** Offering, calls, decisions and outcomes are invented.\n\n"
              "Audience: operations leaders at small B2B service companies.\n\n"
              "Offer: implementation, testing, documentation and handover. No approved ongoing monitoring or maintenance package. Verify against the synthetic service brief in evidence.\n\n"
              "Question: why are prospects hesitating after proposals, and should we change messaging or the service offer?\n\n"
              "CRM: not connected. Deal IDs come from fixtures. No real company information is implied.\n")

        def ingest(records):
            normalized = []
            for source in records:
                normalized.append(dict(source, role="company" if source["kind"] in ("homepage", "service_brief", "proposal") else "customer"))
            m.ingest(normalized)

        def ref(title, quote):
            source = next(s for s in m.sources().values() if s["title"] == title)
            return {"source_id": source["id"], "quote": quote}

        ingest(fixture["round_one"])
        p = m.packet(fixture["company"]["question"])
        cycle = {
            "packet_id": p["id"],
            "execution": "Replayed authored example. Analysis written by Codex from synthetic source passages on 2026-11-12; this script performs no new model inference.",
            "summary": "Test whether explicit post-handover responsibilities clarify the offer. Separately investigate technical ownership; budget and migration timing are competing explanations for hesitation.",
            "findings": [
                {
                    "id": "ownership-clarity", "status": "tentative",
                    "observation": "Synthetic calls A and B ask who handles maintenance; the supplied proposal leaves incident ownership implicit.",
                    "interpretation": "Clearer scope could improve understanding, but we do not know whether it changes purchase decisions.",
                    "qualification": "Two synthetic deal groups; not evidence of prevalence. Company statements describe scope, not customer outcomes.",
                    "evidence": [ref("Deal A · sales call", "Buyer: Who fixes the workflow when an API changes after delivery? We have no technical owner."),
                                 ref("Deal B · sales call", "Please explain who owns maintenance after launch."),
                                 ref("Synthetic proposal scope", "The proposal does not explicitly state who handles incidents after handover."),
                                 ref("Synthetic approved service brief", "Ongoing monitoring, incident response and maintenance after handover are not included.")],
                    "counterevidence": [ref("Deal C · price objection", "Even with support clarified we cannot fund this now."),
                                        ref("Deal D · timing objection", "We need to finish the migration before starting automation; the proposal wording is clear.")],
                    "recommendation": {
                        "action": "Test a proposal FAQ: 'Who maintains the workflow after handover? Your team owns ongoing operation. Monitoring, incident response and maintenance are outside this project scope.' Have the service owner approve the wording.",
                        "evaluation": "For the next five eligible proposal conversations over two weeks, ask buyers to explain post-handover ownership in their own words. Record understanding before and after seeing the FAQ, remaining objections and deal context. Review with the sales owner; if buyers already understand the scope, deprioritize wording. This small qualitative check cannot establish conversion lift.",
                        "qualification": "Do not imply ongoing support exists. A comprehension change is not a commercial outcome."
                    }
                },
                {
                    "id": "technical-owner-fit", "status": "tentative",
                    "observation": "Buyer A reports no technical owner, while client E says their internal engineer handled maintenance.",
                    "interpretation": "Existing technical ownership may help distinguish good implementation-only fit from a need for a different service.",
                    "qualification": "Contrast between two synthetic accounts; no universal qualification rule or proven loss cause.",
                    "evidence": [ref("Deal A · sales call", "We have no technical owner."),
                                 ref("Deal E · client review", "Our internal engineer owns maintenance and the documentation was enough for us.")],
                    "counterevidence": [ref("Deal C · price objection", "The project is outside this quarter’s budget.")],
                    "recommendation": {
                        "action": "Add a discovery question: 'Who will own monitoring and fixes after handover?' Use answers to investigate service fit; do not automatically disqualify buyers.",
                        "evaluation": "In the next five qualified discovery calls, record the named owner or lack of one, support expectations, budget and timing separately. Review after two weeks for cases that contradict the proposed distinction; do not change qualification rules from this sample alone.",
                        "qualification": "An internal owner is a hypothesis about fit, not a requirement proven by outcomes."
                    }
                }
            ],
            "reassessments": [],
            "questions": ["Which real target segments already have technical ownership?", "What service capacity and pricing would ongoing support require?"],
            "limitations": ["All sources and outcomes are synthetic; zero real commercial benefit established.", "Six fictional deal IDs do not establish six real customers.", "No CRM connector, prevalence estimate or controlled experiment."]
        }
        write(m.root / "work/cycle-one-input.json", dump(cycle))
        first = m.commit(cycle)
        choice = m.decision({"run_id": first["id"], "finding_id": "ownership-clarity", "status": "accepted",
                             "reason": "SIMULATED founder chooses a scope-comprehension test while keeping implementation-only offer.",
                             "actor": "SIMULATED founder", "owner": "SIMULATED sales owner", "review_date": "2026-11-26", "synthetic": True})
        ingest(fixture["round_two"])
        m.outcome({"decision_id": choice["id"], "observation": "In the fixture, deal B is still stalled after the wording change.",
                   "qualification": "Observed sequence and recorded reason, not a controlled comparison or proof of causation.",
                   "evidence": [ref("Deal B · observed outcome", "Deal B remains stalled after the proposal ownership section changed. The recorded reason is missing ongoing operational support.")]})
        p2 = m.packet(fixture["company"]["question"])
        second = copy.deepcopy(cycle)
        second["packet_id"] = p2["id"]
        second["summary"] = "Retain truthful scope wording, but revise the commercial hypothesis: A and B describe an ongoing-support need after understanding the offer. Investigate that need separately; F explicitly prefers implementation-only."
        first_finding = second["findings"][0]
        first_finding.update(status="supported", observation="Synthetic follow-ups A and B report clearer understanding while describing unresolved operational-support needs.",
                             interpretation="The follow-ups support retaining clear ownership wording. They weaken the hypothesis that wording alone resolves these two buyers' hesitation.",
                             qualification="Supported here means supported by these invented passages, not commercially validated or prevalent.")
        first_finding["evidence"] += [ref("Deal A · follow-up after scope clarification", "Clearer wording helped me understand the offer, but we cannot run it ourselves."),
                                     ref("Deal B · follow-up after scope clarification", "The ownership section is clear now. We still need someone to monitor failures and respond after launch.")]
        first_finding["recommendation"]["action"] = "Retain the truthful ownership FAQ. Separate its comprehension objective from the unresolved need for ongoing operational support."
        fit = second["findings"][1]
        fit["observation"] = "A and B describe an ongoing-support need; F asks to keep an implementation-only option."
        fit["interpretation"] = "Investigate a service-fit distinction before changing the offer. Requiring support for everyone would contradict F's stated preference."
        fit["evidence"] += [ref("Deal A · follow-up after scope clarification", "We would need a separately priced ongoing service before moving ahead."),
                            ref("Deal B · follow-up after scope clarification", "A handover workshop does not meet that need."),
                            ref("Synthetic approved service brief", "No recurring support package has been approved. The team has not validated capacity or pricing for ongoing support.")]
        fit["counterevidence"] += [ref("Deal F · contradictory follow-up", "We already have an engineer and would not pay for mandatory recurring support.")]
        fit["recommendation"]["action"] = "Interview buyers needing operational support and buyers with internal owners separately. Preserve implementation-only availability. Ask the service owner to assess delivery capacity before proposing any support package."
        fit["recommendation"]["evaluation"] = "Over the next two weeks, review a small set of calls from each observed ownership situation. Record requested support tasks, alternatives and willingness to discuss pricing without promising a package. Review delivery effort with the service owner. Defer offer changes if needs conflict or capacity is unverified; this is discovery, not proof of demand."
        second["reassessments"] = [{"decision_id": choice["id"], "verdict": "retain",
                                    "reason": "Keep the comprehension test and truthful scope. Narrow its expected benefit; investigate operational support separately rather than asserting that copy will unblock sales.",
                                    "evidence": [ref("Deal A · follow-up after scope clarification", "Clearer wording helped me understand the offer, but we cannot run it ourselves."),
                                                 ref("Deal B · observed outcome", "Deal B remains stalled after the proposal ownership section changed.")]}]
        write(m.root / "work/cycle-two-input.json", dump(second))
        final = m.commit(second)
        return {"directory": str(m.root), "first_run": first["id"], "second_run": final["id"], "mode": "authored fixture replay; no live inference"}
    finally:
        m.db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--company", required=True, help="Empty destination company folder")
    print(dump(build(parser.parse_args().company)))
