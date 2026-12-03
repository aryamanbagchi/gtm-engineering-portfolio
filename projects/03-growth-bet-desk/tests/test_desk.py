import json
import sqlite3
import unittest

from helpers import DeskCase, bet_spec, run  # noqa: I001 (sets sys.path first)
import betdesk
import simulate


class TestInitAndBets(DeskCase):
    def test_sqlite_truncate_mode(self):
        led = betdesk.Ledger("acme")
        self.assertEqual(led.one("PRAGMA journal_mode")[0].lower(), "truncate")

    def test_unknown_or_dropped_finding_refused(self):
        for ev in (["made-up-finding"], ["deliverability-at-scale-gap"], []):
            code, out = run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-ev", evidence=ev)))
            self.assertEqual(code, 2)
            self.assertTrue(any("evidence" in p for p in out["problems"]))

    def test_banned_language_refused(self):
        spec = bet_spec(bet_id="t-banned")
        spec["variants"]["B"]["body"] = "Your unused credits roll over every month."
        code, out = run("bet-new", self.write_json("b.json", spec))
        self.assertEqual(code, 2)
        self.assertTrue(any("banned" in p for p in out["problems"]))

    def test_unknown_claim_refused(self):
        spec = bet_spec(bet_id="t-claim")
        spec["variants"]["B"]["claims_used"] = ["C99"]
        code, out = run("bet-new", self.write_json("b.json", spec))
        self.assertEqual(code, 2)
        self.assertTrue(any("C99" in p for p in out["problems"]))

    def test_guardrail_tolerance_validated(self):
        for tol in (0, -0.01, 1, 1.5, True, "0.01"):
            code, out = run("bet-new", self.write_json("b.json", bet_spec(
                bet_id="t-tol", guardrails=[{"metric": "unsubscribe", "max_harm_abs": tol}])))
            self.assertEqual(code, 2, tol)
            self.assertTrue(any("max_harm_abs" in p for p in out["problems"]), tol)

    def test_bet_new_shows_the_belief_it_tests(self):
        code, out = run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-link")))
        self.assertEqual(out["tests_belief"]["id"], "B2-price-predictability")
        self.assertIn("predictable-bill", out["tests_belief"]["statement"])

    def test_bets_are_never_overwritten(self):
        run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-dup")))
        code, out = run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-dup")))
        self.assertEqual(code, 2)


class TestDecidabilityAndLock(DeskCase):
    def test_refusal_suggestion_and_audited_override(self):
        spec = bet_spec(bet_id="t-undecidable", primary_metric="meeting", baseline_rate=0.003, mde_relative=0.5,
                        weekly_volume_per_arm=500, max_weeks=4)
        run("bet-new", self.write_json("b.json", spec))
        code, rep = run("decidability", "--bet", "t-undecidable", "--runs", 200)
        self.assertFalse(rep["decidable"])
        self.assertTrue(any(s["fix"] == "higher_volume_metric" for s in rep["suggestions"]))
        code, out = run("approve", "--bet", "t-undecidable", "--hash", rep["spec_sha"])
        self.assertEqual(code, 2)
        self.assertIn("refused", out["problems"][0])
        code, out = run("approve", "--bet", "t-undecidable", "--hash", rep["spec_sha"], "--override", "founder wants it anyway")
        self.assertEqual(code, 0)
        led = betdesk.Ledger("acme")
        a = led.one("SELECT detail FROM audit WHERE action='approve' ORDER BY id DESC")
        self.assertIn("founder wants it anyway", a["detail"])

    def test_decidability_is_deterministic(self):
        spec = bet_spec(bet_id="t-det")
        a = simulate.decidability(spec, runs=300)
        b = simulate.decidability(spec, runs=300)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_wrong_hash_refused(self):
        run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-hash")))
        run("decidability", "--bet", "t-hash", "--runs", 100)
        code, out = run("approve", "--bet", "t-hash", "--hash", "0" * 64)
        self.assertEqual(code, 2)

    def test_lock_blocks_spec_edits(self):
        spec, rep = self.new_locked_bet(bet_id="t-lock")
        p = betdesk.workspace_root() / "acme" / "bets" / "t-lock" / "bet.json"
        d = json.loads(p.read_text())
        d["mde_relative"] = 0.3
        p.write_text(json.dumps(d))
        ids, f = self.contacts(10)
        code, out = run("assign", "--bet", "t-lock", "--contacts", f)
        self.assertEqual(code, 2)
        self.assertIn("spec changed after lock", out["problems"][0])

    def test_import_into_unlocked_bet_refused(self):
        run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-unlocked")))
        f = self.results("r.csv", [["ct_000001", "A", "2026-12-01", 0, 0]])
        code, out = run("import", "--bet", "t-unlocked", f)
        self.assertEqual(code, 2)
        self.assertIn("not approved/locked", out["problems"][0])


class TestAssignmentAndPII(DeskCase):
    def test_assignment_balanced_and_stable(self):
        self.new_locked_bet(bet_id="t-assign")
        ids, f = self.contacts(4000)
        code, out = run("assign", "--bet", "t-assign", "--contacts", f)
        self.assertEqual(code, 0)
        self.assertGreater(out["balance_srm_p"], 0.001)
        self.assertLess(abs(out["total"]["A"] - out["total"]["B"]), 200)
        first = self.assigned("t-assign")
        code, out = run("assign", "--bet", "t-assign", "--contacts", f)
        self.assertEqual(self.assigned("t-assign"), first)
        self.assertEqual(betdesk.arm_for("t-assign", 4207, ids[0]), first[ids[0]])

    def test_personal_data_columns_refused(self):
        self.new_locked_bet(bet_id="t-pii")
        for header in (["contact_id", "email"], ["contact_id", "First Name"], ["contact_id", "work_email"], ["contact_id", "linkedin_url"]):
            f = self.write_csv("pii.csv", header, [["ct_000001", "x"]])
            code, out = run("assign", "--bet", "t-pii", "--contacts", f)
            self.assertEqual(code, 2, header)

    def test_personal_data_values_refused(self):
        self.new_locked_bet(bet_id="t-piiv")
        for v in ("jane@example.com", "https://www.linkedin.com/in/jane", "+44 20 7946 0958"):
            f = self.write_csv("piiv.csv", ["contact_id", "segment"], [["ct_000001", v]])
            code, out = run("assign", "--bet", "t-piiv", "--contacts", f)
            self.assertEqual(code, 2, v)

    def test_benign_name_columns_allowed(self):
        """CP1 review change 4: campaign_name / sequence_name in real exports must not be refused."""
        self.assertEqual(betdesk.pii_problems(["contact_id", "campaign_name", "sequence_name"], [{"contact_id": "ct_0001",
                                               "campaign_name": "Q4 push", "sequence_name": "seq-2"}]), [])
        self.assertTrue(betdesk.pii_problems(["name"], []))


class JudgeHelpers:
    def setup_bet(self, n=400, **over):
        over.setdefault("weekly_volume_per_arm", n // 2)
        over.setdefault("max_weeks", 2)
        spec, rep = self.new_locked_bet(bet_id=over.pop("bet_id", "t-judge"), override="test", **over)
        ids, f = self.contacts(n * 3)
        run("assign", "--bet", spec["bet_id"], "--contacts", f)
        return spec, rep, self.assigned(spec["bet_id"])

    def rows(self, asg, per_arm, rate_a, rate_b, date="2026-12-01", skip=0):
        out, cnt = [], {"A": 0, "B": 0}
        for cid in sorted(asg)[skip:]:
            arm = asg[cid]
            if cnt[arm] >= per_arm:
                continue
            i = cnt[arm]
            cnt[arm] += 1
            r = rate_a if arm == "A" else rate_b
            out.append([cid, arm, date, int(i < r * per_arm), 0])
        return out

class TestIntegrityAndJudge(JudgeHelpers, DeskCase):
    def test_no_verdict_between_checkpoints(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        run("import", "--bet", spec["bet_id"], self.results("r.csv", self.rows(asg, size - 5, 0.03, 0.09)))
        code, out = run("judge", "--bet", spec["bet_id"])
        self.assertEqual(out["state"], "interim, no verdict")
        self.assertNotIn("p_b_better", out)
        code, st = run("status", "--bet", spec["bet_id"])
        self.assertEqual(set(st), {"bet", "state", "sent_per_arm", "checkpoint_sizes_per_arm", "note"})

    def test_contamination_excluded_and_blocks_above_5pct(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        rows = self.rows(asg, size + 40, 0.03, 0.03)
        for r in rows[:30]:
            r[1] = "B" if r[1] == "A" else "A"    # sent the wrong arm
        run("import", "--bet", spec["bet_id"], self.results("r.csv", rows))
        code, out = run("judge", "--bet", spec["bet_id"])
        self.assertEqual(out["integrity"]["contaminated"], 30)
        self.assertIsNone(out["verdict"])
        self.assertTrue(any("contamination" in b for b in out["integrity"]["blocks"]))

    def test_duplicates_first_send_counts(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        rows = self.rows(asg, size, 0.03, 0.03)
        dup = [[r[0], r[1], "2026-12-02", 1, 0] for r in rows[:10]]
        run("import", "--bet", spec["bet_id"], self.results("r.csv", rows + dup))
        code, out = run("judge", "--bet", spec["bet_id"])
        self.assertEqual(out["integrity"]["duplicates"], 10)
        self.assertEqual(out["integrity"]["duplicate_examples"][0]["kept_sent_at"], "2026-12-01")
        self.assertTrue(any("duplicate" in b for b in out["integrity"]["blocks"]))

    def test_unknown_ids_block_with_examples(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        rows = self.rows(asg, size, 0.03, 0.03) + [["zz_%04d" % i, "A", "2026-12-01", 0, 0] for i in range(7)]
        run("import", "--bet", spec["bet_id"], self.results("r.csv", rows))
        code, out = run("judge", "--bet", spec["bet_id"])
        self.assertEqual(out["integrity"]["unknown_ids"], 7)
        self.assertEqual(len(out["integrity"]["unknown_examples"]), 5)
        self.assertIsNone(out["verdict"])

    def test_srm_blocks_verdict(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        rows = self.rows(asg, size, 0.03, 0.03)
        a_rows = [r for r in rows if r[1] == "A"]
        b_rows = [r for r in rows if r[1] == "B"]
        extra = [[cid, "A", "2026-12-01", 0, 0] for cid in sorted(c for c, arm in asg.items() if arm == "A")[size:size + 150]]
        run("import", "--bet", spec["bet_id"], self.results("r.csv", a_rows + b_rows + extra))
        led = betdesk.Ledger("acme")
        clean, ig = betdesk.collect(led, spec)
        blocks, p = betdesk.integrity_verdict(ig, size + 150, size, False)
        self.assertTrue(any("sample-ratio" in b for b in blocks))

    def test_outcome_lag_flag(self):
        spec, rep, asg = self.setup_bet()
        size = rep["checkpoint_sizes_per_arm"][0]
        run("import", "--bet", spec["bet_id"], self.results("r.csv", self.rows(asg, size, 0.03, 0.03, date="2026-12-28")))
        code, out = run("judge", "--bet", spec["bet_id"])
        self.assertIsNone(out["verdict"])
        self.assertIn("outcomes may not have arrived", out["state"])

    def test_full_flow_no_difference_then_belief_unresolved(self):
        spec, rep, asg = self.setup_bet(bet_id="t-flow")
        s1, s2 = rep["checkpoint_sizes_per_arm"]
        run("import", "--bet", "t-flow", self.results("w1.csv", self.rows(asg, s1, 0.03, 0.04)))
        code, v1 = run("judge", "--bet", "t-flow")
        self.assertEqual(v1["verdict"], "KEEP_RUNNING")
        self.assertIn("forecast_p_answer_by_final", v1)
        # belief can't change on an interim verdict
        code, out = run("belief-propose", "--from-verdict", "t-flow")
        self.assertEqual(code, 2)
        self.assertIn("no judged verdict", out["problems"][0])
        rows2 = self.rows(asg, s2, 0.03, 0.03)
        seen = {r[0] for r in self.rows(asg, s1, 0.03, 0.04)}
        run("import", "--bet", "t-flow", self.results("w2.csv", [r for r in rows2 if r[0] not in seen]))
        code, v2 = run("judge", "--bet", "t-flow")
        self.assertEqual(v2["verdict"], "NO_RELIABLE_DIFFERENCE")
        self.assertIn("Choose on cost or brand", v2["plain"]["action"])
        # only 'unresolved' is allowed after no reliable difference
        code, out = run("belief-propose", "--from-verdict", "t-flow", "--status", "contradicted")
        self.assertEqual(code, 2)
        # scope may not widen
        wide = json.dumps({"segment": "all", "channel": "cold_email", "period": "2026-12..2027-01"})
        code, out = run("belief-propose", "--from-verdict", "t-flow", "--scope", wide)
        self.assertEqual(code, 2)
        self.assertIn("scope", out["problems"][0])
        code, prop = run("belief-propose", "--from-verdict", "t-flow")
        self.assertEqual(prop["proposal"]["to_status"], "unresolved")
        path = prop["apply_with"].split()[1]
        code, out = run("belief-apply", path, "--approve", "f" * 64)
        self.assertEqual(code, 2)
        code, out = run("belief-apply", path, "--approve", prop["sha"])
        self.assertEqual(code, 0, out)
        code, rep2 = run("beliefs-replay")
        self.assertTrue(rep2["ok"], rep2)
        # memo renders with facts and the SIMULATED-free path (results here are hand-made fixtures)
        code, m = run("memo", "--date", "2026-12-31")
        self.assertEqual(code, 0, m)


class TestMemoAcrossWeeks(JudgeHelpers, DeskCase):
    def test_same_second_verdicts_reach_the_next_memo(self):
        """CP4b blocking 1: a result judged right after a memo (same wall-clock second) appears in the next memo;
        interim results are 'checkpoint results', the final is a 'verdict', with the two-look line; belief column canonical."""
        spec, rep, asg = self.setup_bet(bet_id="t-weeks")
        s1, s2 = rep["checkpoint_sizes_per_arm"]
        run("memo", "--date", "2026-12-01")
        first = self.rows(asg, s1, 0.03, 0.05)
        run("import", "--bet", "t-weeks", self.results("w1.csv", first))
        code, v1 = run("judge", "--bet", "t-weeks")
        self.assertEqual(v1["verdict"], "KEEP_RUNNING")
        run("memo", "--date", "2026-12-08")
        md2 = (betdesk.workspace_root() / "acme" / "memos" / "2026-12-08" / "MEMO.md").read_text()
        self.assertIn("1 checkpoint result (keep running), 0 verdicts", md2)
        self.assertIn("keep running (not a verdict)", md2)
        self.assertIn("Chance of an answer by the final checkpoint", md2)
        self.assertNotIn("no outcomes yet", md2)
        seen = {r[0] for r in first}
        run("import", "--bet", "t-weeks", self.results("w2.csv", [r for r in self.rows(asg, s2, 0.03, 0.03) if r[0] not in seen]))
        code, v2 = run("judge", "--bet", "t-weeks")
        self.assertTrue(v2["final"])
        run("memo", "--date", "2026-12-15")
        md3 = (betdesk.workspace_root() / "acme" / "memos" / "2026-12-15" / "MEMO.md").read_text()
        self.assertIn("1 verdict,", md3)
        self.assertIn("## Verdict: %s" % v2["verdict"], md3)
        self.assertIn("Both looks (replies): Interim: ", md3)
        self.assertIn("Final: ", md3)
        self.assertIn("Small outbound teams respond more to a predictable-bill message than to a database-size message.", md3)
        self.assertIn("**Tests belief `B2-price-predictability`:** Small outbound teams respond more", md3)


class TestBeliefIntegrity(DeskCase):
    def test_belief_file_hash_check(self):
        p = betdesk.workspace_root() / "acme" / "beliefs" / "v1.json"
        d = json.loads(p.read_text())
        d["beliefs"][0]["status"] = "supported"
        p.write_text(json.dumps(d))
        code, out = run("beliefs")
        self.assertEqual(code, 2)
        self.assertIn("append-only", out["problems"][0])

    def test_replay_detects_tampering(self):
        led = betdesk.Ledger("acme")
        b = betdesk.beliefs_current(led)
        b["beliefs"][1]["status"] = "supported"      # a status change with no verdict behind it
        betdesk.write_beliefs(led, {"beliefs": b["beliefs"]}, "tampered outside the gate")
        code, out = run("beliefs-replay")
        self.assertFalse(out["ok"])
        self.assertEqual(out["differences"][0]["belief"], "B2-price-predictability")

    def test_rules_hash_check(self):
        p = betdesk.workspace_root() / "acme" / "rules" / "v1.json"
        p.write_text(p.read_text().replace("guaranteed", "guaranteeed"))
        code, out = run("bet-new", self.write_json("b.json", bet_spec(bet_id="t-rules")))
        self.assertEqual(code, 2)
        self.assertIn("append-only", out["problems"][0])


class TestNumberGuard(unittest.TestCase):
    def g(self, text, keys=(), no_dir=True, slot="market_summary"):
        return betdesk.guard_prose(slot, text, set(keys), no_dir)

    def test_raw_digits_rejected_and_placeholders_allowed(self):
        self.assertTrue(self.g("B got 12 replies"))
        self.assertEqual(self.g("We judged {{fact:n_verdicts}} bet this week.", {"n_verdicts"}), [])

    def test_number_words_and_patterns_rejected(self):
        for t in ("Twice as many teams replied.", "The majority of replies came in late.", "Half the list was cold.",
                  "Replies tripled.", "It was three times as good."):
            self.assertTrue(self.g(t, no_dir=False), t)

    def test_direction_words_rejected_without_verdict(self):
        self.assertTrue(self.g("The challenger is ahead so far."))
        self.assertEqual(self.g("The challenger is ahead so far.", no_dir=False), [])

    def test_markers_and_unknown_keys_rejected(self):
        self.assertTrue(self.g("<<copy>>hello<</copy>>"))
        self.assertTrue(self.g("Spoke {{fact:secret_key}} times", {"n_verdicts"}))

    def test_resolve_and_unknown_fact(self):
        f = {"x": betdesk.fact(3, "3", "t")}
        self.assertEqual(betdesk.resolve("n={{fact:x}}", f), "n=3")
        with self.assertRaises(betdesk.Invalid):
            betdesk.resolve("{{fact:y}}", f)

    def test_one_in_rounding(self):
        self.assertEqual(betdesk.one_in(0.12), 8)
        self.assertEqual(betdesk.one_in(0.0102), 100)

    def test_template_digit_check(self):
        self.assertTrue(betdesk.template_digits("Sample was 1000 per arm"))
        self.assertEqual(betdesk.template_digits("Sample {{fact:n}} `bet-2026` <<spec>>2-20 reps<</spec>>"), [])


class TestMemoContext(DeskCase):
    def test_context_offers_only_existing_fact_keys(self):
        """CP4 bug: the context offered n_findings in weeks where that fact does not exist."""
        code, c1 = run("memo", "--date", "2026-12-01", "--context")
        self.assertEqual(c1["slots"]["market_summary"]["allowed_facts"], ["n_findings"])
        run("memo", "--date", "2026-12-01")
        code, c2 = run("memo", "--date", "2026-12-08", "--context")
        self.assertEqual(c2["slots"], {})          # no new market evidence -> no model prose at all
        p = self.write_json("prose.json", {"market_summary": "We recorded {{fact:n_findings}} findings."})
        code, out = run("memo", "--date", "2026-12-08", "--prose", p)
        self.assertEqual(code, 2)
        self.assertIn("no new market evidence", out["problems"][0])

    def test_removed_prose_slots_are_refused(self):
        """CP4b: headline_sentence and belief lines are code-only now."""
        for bad in ({"headline_sentence": "Hello."}, {"belief_lines": {"B2-price-predictability": "x"}}):
            code, out = run("memo", "--date", "2026-12-01", "--prose", self.write_json("p.json", bad))
            self.assertEqual(code, 2, bad)
            self.assertIn("not allowed", out["problems"][0])

    def test_headline_pluralizes_and_counts_proposals(self):
        code, out = run("memo", "--date", "2026-12-01")
        md = (betdesk.workspace_root() / "acme" / "memos" / "2026-12-01" / "MEMO.md").read_text()
        self.assertIn("0 verdicts, 0 belief changes, 0 bets ready", md)
        self.assertNotIn("(s)", md)
        self.assertIn("no outcomes yet", md)

    def test_claims_used_required_for_both_variants(self):
        spec = bet_spec(bet_id="t-claims-a")
        del spec["variants"]["A"]["claims_used"]
        code, out = run("bet-new", self.write_json("b.json", spec))
        self.assertEqual(code, 2)
        self.assertTrue(any("variant A must declare claims_used" in p for p in out["problems"]))


class TestRejectionsAndCost(DeskCase):
    def test_repeated_rejection_proposes_but_never_applies(self):
        for i in range(2):
            run("bet-new", self.write_json("b%d.json" % i, bet_spec(bet_id="t-rej-%d" % i)))
            run("reject", "--bet", "t-rej-%d" % i, "--reason", "unsupported_claim", "--note", "lowest price")
        led = betdesk.Ledger("acme")
        v_before = betdesk.rules_current(led)["_version"]
        code, out = run("propose-rules")
        self.assertEqual(len(out["proposals"]), 1)
        self.assertEqual(betdesk.rules_current(led)["_version"], v_before)
        path = out["proposals"][0]["apply_with"].split()[1]
        code, ok = run("apply-rule", path, "--approve", out["proposals"][0]["sha"])
        self.assertEqual(code, 0)
        self.assertIn("lowest price", betdesk.rules_current(led)["banned"])

    def test_cost_log_and_stop_message(self):
        code, out = run("cost", "--step", "probe", "--model", "claude-haiku-5-5", "--tokens", 71506)
        self.assertAlmostEqual(out["api_equiv_usd"], 0.0100, places=3)
        code, out = run("cost", "--step", "big", "--model", "claude-sonnet-5-5", "--tokens", 1500000)
        self.assertIn("STOP", out)


class TestSimulator(unittest.TestCase):
    def test_outputs_are_stamped(self):
        truth = {"A": dict(simulate.B2B_DEFAULTS), "B": dict(simulate.B2B_DEFAULTS)}
        rows = simulate.make_outcomes({"ct_0001": "A", "ct_0002": "B"}, truth, 1, "2026-12-01", 5)
        self.assertTrue(all(r["stamp"] == "SIMULATED (truth known)" for r in rows))
        rep = simulate.decidability(bet_spec(), runs=100)
        self.assertEqual(rep["stamp"], "SIMULATED (truth known)")

    def test_same_seed_same_outputs(self):
        truth = {"A": dict(simulate.B2B_DEFAULTS), "B": dict(simulate.B2B_DEFAULTS)}
        asg = {c: "A" for c in simulate.make_contacts(50, 3)}
        self.assertEqual(simulate.make_outcomes(asg, truth, 1, "2026-12-01", 9), simulate.make_outcomes(asg, truth, 1, "2026-12-01", 9))
        self.assertEqual(simulate.make_contacts(5, 1), simulate.make_contacts(5, 1))

    def test_chance_of_gap(self):
        self.assertEqual(simulate.chance_of_gap(0.03, 1500, 0, runs=500, seed=1), 1.0)
        self.assertEqual(simulate.chance_of_gap(0.03, 1500, 200, runs=500, seed=1), 0.0)
        p7 = simulate.chance_of_gap(0.03, 1500, 7, runs=4000, seed=2)
        p14 = simulate.chance_of_gap(0.03, 1500, 14, runs=4000, seed=2)
        self.assertGreater(p7, p14)
        self.assertEqual(p7, simulate.chance_of_gap(0.03, 1500, 7, runs=4000, seed=2))

    def test_calibration_file_records_first_and_final(self):
        cal = json.loads((betdesk.PROJECT / "validation" / "calibration.json").read_text())
        first = cal["ladder_tried"][0]
        self.assertEqual(first["p_switch"], 0.95)
        self.assertFalse(first["meets_5pct"])
        self.assertTrue(all(s["false_switch"] <= 0.05 for s in cal["ladder_tried"][-1]["sizes"]))
        self.assertEqual(cal["t_cal"], cal["ladder_tried"][-1]["p_switch"])


if __name__ == "__main__":
    unittest.main()
