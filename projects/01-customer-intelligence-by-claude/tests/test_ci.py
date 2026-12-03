"""Tests for tools/ci.py. Standard library only; no network or model calls."""
import json
import os
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.ci import Invalid, Ledger, main, quote_problems  # noqa: E402

LONG_DOC = ("Our platform gives revenue teams one place to manage pipeline. " * 400)


def src(text, role="customer", stype="review", group=None, about="target", **extra):
    item = {"title": text[:30], "text": text, "role": role, "source_type": stype, "about": about,
            "provenance": "test fixture", "synthetic": True, "url": "https://example.com/" + str(abs(hash(text)))}
    if group:
        item["group"] = group
    item.update(extra)
    return item


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "acme"
        self.l = Ledger.init(self.dir, "Acme (fictional)", "https://acme.example", synthetic=True)

    def tearDown(self):
        self.l.db.close()
        self.tmp.cleanup()

    def add(self, *items):
        return [r.get("source_id") for r in self.l.ingest(list(items))]

    def finding(self, ev, **extra):
        f = {"id": "setup-pain", "type": "objection", "title": "Setup takes too long",
             "customers_say": "Setup is slow.", "why_it_matters": "Slows activation.", "evidence": ev,
             "review": {"verdict": "keep", "note": "Quotes support it.", "reviewer": "skeptic-reviewer"}}
        f.update(extra)
        return f

    def draft(self, packet, findings, **extra):
        d = {"packet_id": packet["id"], "headline": "Setup friction is the main theme.", "audience": "small teams",
             "execution": "test fixture", "findings": findings, "limitations": ["Fixture data."]}
        d.update(extra)
        return d


class Sources(Base):
    def test_role_rules_and_rejections_are_visible(self):
        res = self.l.ingest([src("Pricing page text here", role="customer", stype="pricing_page"),
                             src("Competitor user says it is slow", role="competitor_customer"),
                             {"title": "x"}])
        self.assertTrue(all(r["status"] == "rejected" for r in res))
        self.assertEqual(len(self.l.status()["rejected_imports"]), 3)

    def test_exact_duplicate_and_syndicated_copy(self):
        a, b = self.add(src("The onboarding took our team three full weeks to finish."),
                        src("The  onboarding took our team three full weeks to finish.  "))
        self.assertEqual(a, b)
        self.assertEqual(len(self.l.sources()), 1)

    def test_near_duplicate_is_grouped_not_counted_twice(self):
        base = "We tried the product for a month and the reporting was confusing and slow for our managers every week " * 3
        a, b = self.add(src(base), src(base + " Overall okay."))
        self.assertNotEqual(a, b)
        s = self.l.sources()
        self.assertEqual(s[a]["group"], s[b]["group"])

    def test_crm_versions_keep_history_and_only_latest_is_current(self):
        rec = dict(connector="crm:test", external_id="deal-1", stype="crm_note", visibility="internal")
        a, = self.add(src("Deal stage: negotiation. Buyer worried about price increases.", **rec))
        b, = self.add(src("Deal stage: lost. Buyer worried about price increases.", **rec))
        self.assertNotEqual(a, b)
        self.assertEqual(self.l.sources()[b]["previous_version"], a)
        self.assertEqual(set(self.l.current_sources()), {b})

    def test_dedup_is_fast_on_transcript_sized_documents(self):
        rng = random.Random(1)
        vocab = "customer onboarding price support team seat credit workflow email setup admin help slow".split()
        start = time.time()
        for i in range(30):
            self.l.ingest([src(" ".join(rng.choice(vocab) for _ in range(3000)) + " doc %d" % i)])
        self.assertLess(time.time() - start, 30, "30 transcript-length imports should take seconds, not minutes")


class Packets(Base):
    def test_customer_voice_is_not_crowded_out_by_company_pages(self):
        for i in range(4):
            self.add(src(LONG_DOC + str(i), role="company", stype="docs"))
        complaint, = self.add(src("The pricing jumped when we upgraded and nobody explained the credits."))
        p = self.l.packet("Why do customers complain about pricing?", budget=20000)
        self.assertIn(complaint, [s["id"] for s in p["sources"]])
        self.assertTrue(any(s["excerpt"] for s in p["sources"] if s["role"] == "company"))


class QuoteGate(unittest.TestCase):
    TEXT = "Honestly the price is not worth it for a small team. No complaints, the onboarding was fast and easy for us."

    def test_negation_dropped_from_quote_is_rejected(self):
        ok, problems = quote_problems("worth it for a small team", self.TEXT, "s1", "t")
        self.assertIsNone(ok)
        self.assertIn("not", problems[0])

    def test_clause_boundary_avoids_false_negation(self):
        ok, problems = quote_problems("the onboarding was fast and easy", self.TEXT, "s1", "t")
        self.assertEqual(problems, [])

    def test_short_and_missing_quotes_rejected(self):
        self.assertIsNone(quote_problems("price", self.TEXT, "s1", "t")[0])
        self.assertIsNone(quote_problems("the price is totally worth it", self.TEXT, "s1", "t")[0])

    def test_typographic_quotes_and_whitespace_tolerated(self):
        text = "It’s the best  CRM we’ve used — really."
        self.assertEqual(quote_problems("It's the best CRM we've used - really", text, "s", "t")[1], [])


class Cycles(Base):
    def setUp(self):
        super().setUp()
        self.ids = self.add(
            src("Setup took us three weeks and we needed a consultant to finish it.", group="g1"),
            src("It was weeks before our reps could actually use the setup we paid for.", group="g2"),
            src("Setup was painful, honestly the worst part of the whole rollout for us.", group="g3"),
            src("Go live in minutes with our guided setup and templates.", role="company", stype="homepage"))

    def test_strength_is_computed_from_independent_groups(self):
        p = self.l.packet("setup time")
        ev = [{"source_id": self.ids[0], "quote": "Setup took us three weeks"}]
        findings = self.l.validate(self.draft(p, [self.finding(ev)]), require_review=True)[1]
        self.assertTrue(findings[0]["strength"].startswith("single signal"))
        ev += [{"source_id": self.ids[1], "quote": "weeks before our reps could actually use"},
               {"source_id": self.ids[2], "quote": "Setup was painful, honestly the worst part"}]
        findings = self.l.validate(self.draft(p, [self.finding(ev)]), require_review=True)[1]
        self.assertTrue(findings[0]["strength"].startswith("repeated"))

    def test_message_gap_needs_company_quote_and_company_quote_cannot_be_customer_evidence(self):
        p = self.l.packet("setup time")
        ev = [{"source_id": self.ids[0], "quote": "Setup took us three weeks"}]
        with self.assertRaises(Invalid) as ctx:
            self.l.validate(self.draft(p, [self.finding(ev, type="message_gap")]), True)
        self.assertTrue(any("message_gap" in x for x in ctx.exception.problems))
        bad = [{"source_id": self.ids[3], "quote": "Go live in minutes with our guided setup"}]
        with self.assertRaises(Invalid):
            self.l.validate(self.draft(p, [self.finding(bad)]), True)
        good = self.finding(ev, type="message_gap", company_says="Go live in minutes.",
                            company_evidence=[{"source_id": self.ids[3], "quote": "Go live in minutes with our guided setup"}])
        self.l.validate(self.draft(p, [good]), True)

    def test_review_required_and_dropped_findings_leave_the_brief(self):
        p = self.l.packet("setup time")
        ev = [{"source_id": self.ids[0], "quote": "Setup took us three weeks"}]
        unreviewed = self.finding(ev)
        del unreviewed["review"]
        self.l.validate(self.draft(p, [unreviewed]), require_review=False)
        with self.assertRaises(Invalid):
            self.l.commit(self.draft(p, [unreviewed]))
        dropped = self.finding(ev, id="consultant-need", title="Needs consultants",
                               review={"verdict": "drop", "note": "One account only.", "reviewer": "skeptic"})
        cycle = self.l.commit(self.draft(p, [self.finding(ev), dropped]))
        brief = (self.dir / "BRIEF.md").read_text()
        self.assertIn("Setup takes too long", brief)
        self.assertIn("Dropped by skeptic review", brief)
        self.assertTrue((self.dir / "brief.html").exists())
        self.assertTrue((self.dir / "reports" / (cycle["id"] + ".html")).exists())

    def test_stale_packet_is_rejected(self):
        p = self.l.packet("setup time")
        self.add(src("New review: setup is fine now after the latest update shipped."))
        ev = [{"source_id": self.ids[0], "quote": "Setup took us three weeks"}]
        with self.assertRaises(Invalid) as ctx:
            self.l.commit(self.draft(p, [self.finding(ev)]))
        self.assertTrue(any("fresh packet" in x for x in ctx.exception.problems))

    def test_memory_carry_forward_and_decision_reassessment(self):
        p = self.l.packet("setup time")
        ev = [{"source_id": self.ids[0], "quote": "Setup took us three weeks"}]
        run = self.l.commit(self.draft(p, [self.finding(ev)]))
        d = self.l.decide({"run_id": run["id"], "finding_id": "setup-pain", "status": "accepted", "actor": "Founder (role-play)",
                           "owner": "Growth", "reason": "Worth testing.", "review_date": "2026-12-15", "synthetic": True})
        with self.assertRaises(Invalid):
            self.l.decide({"run_id": run["id"], "finding_id": "setup-pain", "status": "rejected", "actor": "x",
                           "owner": "x", "reason": "x", "review_date": "2026-12-15", "synthetic": True})
        new, = self.add(src("After the new templates, setup took us two days instead of weeks.", group="g9"))
        p2 = self.l.packet("setup time")
        other = self.finding(ev, id="other-theme", title="Other")
        with self.assertRaises(Invalid) as ctx:
            self.l.commit(self.draft(p2, [other]))
        msgs = " ".join(ctx.exception.problems)
        self.assertIn("carried forward", msgs)
        self.assertIn("Reassess every active human decision", msgs)
        ok = self.draft(p2, [self.finding(ev)], reassessments=[{
            "decision_id": d["id"], "verdict": "revise", "reason": "Newer review suggests setup improved.",
            "evidence": [{"source_id": new, "quote": "setup took us two days instead of weeks"}]}])
        self.l.commit(ok)
        self.assertIn("revise", (self.dir / "BRIEF.md").read_text())
        self.assertIn("setup-pain", (self.dir / "MEMORY.md").read_text())

    def test_cli_reports_all_problems(self):
        p = self.l.packet("setup time")
        bad = self.draft(p, [self.finding([{"source_id": self.ids[0], "quote": "three weeks"}], id="Bad Id")])
        path = Path(self.tmp.name) / "d.json"
        path.write_text(json.dumps(bad))
        self.assertEqual(main(["--company", str(self.dir), "check", str(path)]), 1)
        # a failed check is logged but must not make the packet stale
        self.l._events = None
        good = self.draft(p, [self.finding([{"source_id": self.ids[0], "quote": "Setup took us three weeks"}])])
        self.l.commit(good)


class Scoring(Base):
    """Strength must reflect only independent, unflagged sources that back the narrowed claim."""
    def setUp(self):
        super().setUp()
        self.ids = self.add(
            src("Setup took us three weeks and we needed a consultant to finish it.", group="g1", published_at="2026-03"),
            src("It was weeks before our reps could actually use the setup we paid for.", group="g2", published_at="2026-11"),
            src("Setup was painful, honestly the worst part of the whole rollout for us.", group="g3", published_at="2025"),
            src("Switched because setup in the old tool was a nightmare for our ops team.", group="g4",
                flags=["possibly_promotional"]),
            src("Reporting is weak and we export everything to a spreadsheet each week.", group="g1"),
            src("Pricing jumped when we added seats and nobody warned us about it.", group="g1"))
        self.e = [
            {"source_id": self.ids[0], "quote": "Setup took us three weeks"},
            {"source_id": self.ids[1], "quote": "weeks before our reps could actually use"},
            {"source_id": self.ids[2], "quote": "Setup was painful, honestly the worst part"},
            {"source_id": self.ids[3], "quote": "setup in the old tool was a nightmare"}]

    def test_journal_mode_never_deletes_files(self):
        mode = self.l.db.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(mode, "truncate")

    def test_flagged_sources_are_shown_but_not_counted(self):
        p = self.l.packet("setup")
        f = self.l.validate(self.draft(p, [self.finding(self.e)]), True)[1][0]
        self.assertEqual(f["independent_groups"], 3)
        self.assertIn("1 flagged, not counted", f["strength"])

    def test_skeptic_can_flag_suspect_sources_for_the_whole_draft(self):
        p = self.l.packet("setup")
        review = {"verdict": "narrow", "note": "g2 reads like an ad.", "reviewer": "skeptic", "suspect_sources": [self.ids[1]]}
        f = self.l.validate(self.draft(p, [self.finding(self.e, review=review)]), True)[1][0]
        self.assertEqual(f["independent_groups"], 2)
        self.assertIn("2 flagged", f["strength"])

    def test_all_flagged_evidence_is_rejected(self):
        p = self.l.packet("setup")
        with self.assertRaises(Invalid) as ctx:
            self.l.validate(self.draft(p, [self.finding(self.e[3:])]), True)
        self.assertTrue(any("flagged" in x for x in ctx.exception.problems))

    def test_narrowing_must_remove_sources_the_skeptic_rejected(self):
        p = self.l.packet("setup")
        review = {"verdict": "narrow", "note": "g3 is about rollout.", "reviewer": "skeptic", "not_supporting": [self.ids[2]]}
        with self.assertRaises(Invalid) as ctx:
            self.l.validate(self.draft(p, [self.finding(self.e, review=review)]), True)
        self.assertTrue(any("do not support" in x for x in ctx.exception.problems))
        moved = self.finding([r for r in self.e if r["source_id"] != self.ids[2]], review=review,
                             counterevidence=[self.e[2]])
        f = self.l.validate(self.draft(p, [moved]), True)[1][0]
        self.assertEqual(f["independent_groups"], 2)

    def test_brief_orders_by_support_and_warns_about_one_dominant_source(self):
        p = self.l.packet("setup reporting pricing")
        weak = self.finding([{"source_id": self.ids[4], "quote": "Reporting is weak and we export"}], id="reporting", title="Reporting")
        weak2 = self.finding([{"source_id": self.ids[5], "quote": "Pricing jumped when we added seats"}], id="pricing", title="Pricing")
        strong = self.finding(self.e)
        findings, _, meta = self.l.validate(self.draft(p, [weak, weak2, strong]), True)[1:]
        self.assertEqual([f["id"] for f in findings], ["setup-pain", "reporting", "pricing"])
        self.assertTrue(any("supports 3 of 3 findings" in w for w in meta["warnings"]))
        self.assertTrue(any("single source" in w for w in meta["warnings"]))

    def test_evidence_cutoff_marks_older_sources(self):
        p = self.l.packet("setup")
        d = self.draft(p, [self.finding(self.e)], evidence_cutoff={"date": "2026-10", "reason": "October release"})
        f = self.l.validate(d, True)[1][0]
        self.assertEqual(f["predating"]["groups"], 2)  # 2026-03 and year-only 2025; 2026-11 is newer
        self.assertEqual(f["predating"]["of"], 3)

    def test_commit_writes_cover_and_coverage(self):
        p = self.l.packet("setup")
        self.l.commit(self.draft(p, [self.finding(self.e)], data_that_would_sharpen=["Trial cohorts by previous CRM"]))
        cover = (self.dir / "COVER.md").read_text()
        self.assertIn("Top findings", cover)
        self.assertIn("Trial cohorts by previous CRM", cover)
        self.assertIn("example.com", (self.dir / "BRIEF.md").read_text())
        self.assertIn("On one page", (self.dir / "brief.html").read_text())


if __name__ == "__main__":
    unittest.main()
