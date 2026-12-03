"""Behavior tests for local Codex memory; no API keys, network or third-party packages."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.memory import Memory


class NativeMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "company"
        self.m = Memory.init(self.root, "Fictional test", synthetic=True)
        self.source = {"title": "Call", "text": "Buyer: Who owns maintenance?\nWe have no technical owner.",
                       "kind": "sales_call", "role": "customer", "provenance": "Synthetic test",
                       "visibility": "internal", "synthetic": True, "collection_group": "deal-a"}
        self.sid = self.m.ingest([self.source])[0]["source_id"]

    def tearDown(self):
        self.m.db.close()
        self.temp.cleanup()

    def analysis(self, packet=None):
        p = packet or self.m.packet("Maintenance ownership")
        return {"packet_id": p["id"], "execution": "Synthetic test fixture, not model output", "summary": "Investigate ownership uncertainty.",
                "findings": [{"id": "ownership", "status": "tentative", "observation": "One buyer asks who owns maintenance.",
                              "interpretation": "Ownership may affect fit.", "qualification": "One synthetic call.",
                              "evidence": [{"source_id": self.sid, "quote": "Who owns maintenance? We have no technical owner."}],
                              "counterevidence": [], "recommendation": {"action": "Test scope explanation.", "evaluation": "Ask prospects to explain ownership; review next week.", "qualification": "Not conversion evidence."}}],
                "questions": ["Is this common among target buyers?"], "limitations": ["Synthetic evidence."], "reassessments": []}

    def choose(self, run):
        return self.m.decision({"run_id": run["id"], "finding_id": "ownership", "status": "accepted", "reason": "SIMULATED founder choice",
                                "actor": "SIMULATED founder", "owner": "Demo owner", "review_date": "2026-12-01", "synthetic": True})

    def test_two_cycles_reopen_and_preserve_history(self):
        run = self.m.commit(self.analysis())
        first_report = (self.root / "reports" / (run["id"] + ".md")).read_bytes()
        decision = self.choose(run)
        fresh = dict(self.source, text="Buyer: Wording is clear now. We still need ongoing support.", title="Follow-up")
        new_id = self.m.ingest([fresh])[0]["source_id"]
        self.m.outcome({"decision_id": decision["id"], "observation": "Understanding clarified; support need remains.", "qualification": "Not causal proof.",
                        "evidence": [{"source_id": new_id, "quote": fresh["text"]}]})
        self.m.db.close()
        self.m = Memory(self.root)
        packet = self.m.packet("What changed?")
        self.assertEqual(len(packet["decisions"]), 1)
        self.assertIn(new_id, packet["new_source_ids"])
        second = self.analysis(packet)
        second["summary"] = "Consider service fit as well as clearer wording."
        second["findings"][0]["status"] = "disputed"
        second["findings"][0]["counterevidence"] = [{"source_id": new_id, "quote": fresh["text"]}]
        second["reassessments"] = [{"decision_id": decision["id"], "verdict": "revise", "reason": "Clarity alone may not resolve fit.", "evidence": [{"source_id": new_id, "quote": fresh["text"]}]}]
        self.m.commit(second)
        self.assertEqual(first_report, (self.root / "reports" / (run["id"] + ".md")).read_bytes())
        self.assertIn("service fit", (self.root / "MEMORY.md").read_text())
        self.assertEqual(len(self.m.events("cycle")), 2)

    def test_duplicates_and_changed_crm_version(self):
        repeated = dict(self.source, text=self.source["text"].replace("\n", "  "))
        self.assertEqual(self.m.ingest([repeated])[0]["status"], "duplicate")
        crm = dict(self.source, kind="crm_record", role="context", connector="hubspot:demo:deals", external_id="1", text="Deal status: open.")
        first = self.m.ingest([crm])[0]["source_id"]
        crm["text"] = "Deal status: lost."
        second = self.m.ingest([crm])[0]["source_id"]
        self.assertEqual(self.m.sources()[second]["previous_version"], first)
        self.assertEqual(self.m.ingest([crm])[0]["status"], "duplicate")
        crm["text"] = "Deal status: open."
        reopened = self.m.ingest([crm])[0]["source_id"]
        self.assertNotEqual(reopened, first)
        self.assertEqual(self.m.sources()[reopened]["previous_version"], second)
        self.assertEqual(self.m.sources()[reopened]["collection_group"], self.m.sources()[first]["collection_group"])

    def test_near_duplicate_preserved_but_grouped(self):
        text = "Buyer: " + "The service covers our workflow well. " * 6 + "We need support."
        first = self.m.ingest([dict(self.source, text=text)])[0]["source_id"]
        other = dict(self.source, text=text.replace("We need support.", "We do not need support."), collection_group="another-summary")
        second = self.m.ingest([other])[0]["source_id"]
        self.assertEqual(self.m.sources()[second]["possible_duplicate"], first)
        self.assertEqual(self.m.sources()[second]["collection_group"], self.m.sources()[first]["collection_group"])

    def test_unresolved_quotes_and_company_only_recommendations_rejected(self):
        a = self.analysis()
        bad = copy.deepcopy(a)
        bad["findings"][0]["evidence"][0]["quote"] = "Buyers refuse to sign."
        with self.assertRaisesRegex(ValueError, "Quote"):
            self.m.commit(bad)
        bad = copy.deepcopy(a)
        bad["findings"][0]["evidence"][0]["source_id"] = "other-company-source"
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.m.commit(bad)
        company = dict(self.source, kind="service_brief", role="company", text="Maintenance is not included.")
        company_id = self.m.ingest([company])[0]["source_id"]
        a = self.analysis()
        a["findings"][0]["evidence"] = [{"source_id": company_id, "quote": company["text"]}]
        with self.assertRaisesRegex(ValueError, "customer-side"):
            self.m.commit(a)
        self.assertFalse(self.m.events("cycle"))

    def test_stale_packet_and_missing_decision_review(self):
        old = self.analysis()
        (self.root / "COMPANY.md").write_text("Approved context changed.")
        with self.assertRaisesRegex(ValueError, "context changed"):
            self.m.commit(old)
        a = self.analysis()
        run = self.m.commit(a)
        with self.assertRaisesRegex(ValueError, "Workspace changed"):
            self.m.commit(a)
        decision = self.choose(run)
        a = self.analysis()
        with self.assertRaisesRegex(ValueError, "Reassess every"):
            self.m.commit(a)
        a["reassessments"] = [{"decision_id": decision["id"], "verdict": "retain", "reason": "No new support.", "evidence": []}]
        saved = self.m.commit(a)
        self.assertEqual(saved["reassessments"][0]["verdict"], "insufficient_evidence")

    def test_import_failures_and_cli_failure_visible(self):
        bad = self.m.ingest([dict(self.source, kind="proposal"), {}])
        self.assertTrue(all(x["status"] == "failed" for x in bad))
        path = self.root / "invalid.json"
        path.write_text('{"packet_id":"nonexistent"}')
        result = subprocess.run([sys.executable, "tools/memory.py", "--company", str(self.root), "commit", str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stderr)["status"], "failed")
        self.assertEqual(len(self.m.events("failure")), 1)
        self.assertEqual(len(self.m.sources()), 1)

    def test_decision_supersession_and_outcome_refs(self):
        run = self.m.commit(self.analysis())
        d = self.choose(run)
        replacement = {k: v for k, v in d.items() if k not in ("id", "recommendation")}
        replacement.update(status="postponed", previous_id=d["id"])
        new = self.m.decision(replacement)
        with self.assertRaisesRegex(ValueError, "previous_id"):
            self.m.decision(replacement)
        self.assertEqual([x["id"] for x in self.m.decisions()], [new["id"]])
        with self.assertRaisesRegex(ValueError, "existing decision"):
            self.m.outcome({"decision_id": "foreign", "observation": "Won", "qualification": "Unknown cause", "evidence": []})

    def test_budget_omissions_and_unknown_initial_memory(self):
        self.m.ingest([dict(self.source, text="Long evidence. " * 200, title="Long record")])
        p = self.m.packet("ownership", budget=1000)
        self.assertEqual(len(p["omitted"]), 1)
        self.assertIn("No analysis yet", (self.root / "MEMORY.md").read_text())
        self.assertTrue(all((self.root / name).exists() for name in ("COMPANY.md", "MEMORY.md", "FINDINGS.md", "DECISIONS.md", "OUTCOMES.md")))


if __name__ == "__main__":
    unittest.main()
