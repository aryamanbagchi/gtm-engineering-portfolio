#!/usr/bin/env python3
"""Seeded simulator with known truth (B2B-like rates). Everything it produces is SIMULATED (truth known).

    python3 tools/simulate.py calibrate [--runs 20000] [--out validation/calibration.json]
    python3 tools/simulate.py contacts --n 6000 --seed 7 --out contacts.csv
    python3 tools/simulate.py outcomes --assignment assignment.csv --truth truth.json --week 1 --out week1.csv

Standard library only.
"""
import argparse
import csv
import hashlib
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats  # noqa: E402

STAMP = "SIMULATED (truth known)"
B2B_DEFAULTS = {"reply": 0.03, "positive_reply": 0.01, "unsubscribe": 0.005, "negative_reply": 0.005}


def seeded(*parts):
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16))


def checkpoint_sizes(planned_per_arm, fractions):
    return [max(1, math.ceil(f * planned_per_arm)) for f in fractions]


def simulate_schedule(baseline, lift, planned_per_arm, fractions, rule, guards=(), runs=2000, seed=0, truth_guards=None):
    """Run the locked rule over a checkpoint schedule. guards = [(metric, base_rate, tol)].
    truth_guards (optional) maps metric -> absolute increase in B (default 0 = no harm).
    Returns counts and rates of final outcomes plus interim diagnostics."""
    rng = random.Random(seed)
    sizes = checkpoint_sizes(planned_per_arm, fractions)
    pA, pB = baseline, baseline * (1 + lift)
    truth_guards = truth_guards or {}
    c = {"SWITCH": 0, "STOP_B": 0, "NO_RELIABLE_DIFFERENCE": 0, "decided_at_interim": 0,
         "b_leads_interim": 0, "switch_blocked_by_guard": 0}
    for _ in range(runs):
        eA = eB = 0
        g = [[0, 0] for _ in guards]
        prev = 0
        verdict = None
        for i, n in enumerate(sizes):
            step = n - prev
            eA += stats.binomial(step, pA, rng)
            eB += stats.binomial(step, pB, rng)
            for j, (m, base, tol) in enumerate(guards):
                g[j][0] += stats.binomial(step, base, rng)
                g[j][1] += stats.binomial(step, min(1.0, base + truth_guards.get(m, 0.0)), rng)
            prev = n
            final = i == len(sizes) - 1
            if i == 0 and len(sizes) > 1 and eB > eA:
                c["b_leads_interim"] += 1
            gl = [(m, g[j][0], n, g[j][1], n, tol) for j, (m, base, tol) in enumerate(guards)]
            v = stats.decide_lazy((eA, n, eB, n), gl, baseline, rule, final)
            if v in ("SWITCH", "STOP_B") or final:
                verdict = v
                if final and v == "NO_RELIABLE_DIFFERENCE" and guards:
                    # would the primary alone have switched? then a guardrail blocked it
                    if stats.decide_lazy((eA, n, eB, n), [], baseline, rule, True) == "SWITCH":
                        c["switch_blocked_by_guard"] += 1
                if not final:
                    c["decided_at_interim"] += 1
                break
        c[verdict] += 1
    out = {k: v / runs for k, v in c.items()}
    out.update({"runs": runs, "seed": seed, "checkpoint_sizes_per_arm": sizes, "baseline": baseline, "lift": lift})
    return out


def decidability(bet, runs=2000, seed=None):
    """Planned weeks = smallest w <= max_weeks with P(SWITCH | lift = MDE) >= 0.8 (else max_weeks).
    Chance of an answer = P(SWITCH | lift = MDE) at the planned weeks. Also A/A false-switch/stop at that schedule."""
    rule = bet["decision_rule"]
    seed = bet.get("seed", 0) if seed is None else seed
    guards = [(g["metric"], g.get("baseline", B2B_DEFAULTS.get(g["metric"], 0.005)), g["max_harm_abs"])
              for g in bet.get("guardrails", [])]
    weekly, maxw = bet["weekly_volume_per_arm"], bet["max_weeks"]
    by_week = []
    planned, power = maxw, None
    for w in range(1, maxw + 1):
        r = simulate_schedule(bet["baseline_rate"], bet["mde_relative"], w * weekly, bet["checkpoints"], rule, guards,
                              runs=runs, seed=hash_seed(seed, "power", w))
        by_week.append({"weeks": w, "p_answer": r["SWITCH"]})
        if r["SWITCH"] >= 0.8:
            planned, power = w, r
            break
    if power is None:
        power = r
    aa = simulate_schedule(bet["baseline_rate"], 0.0, planned * weekly, bet["checkpoints"], rule, guards,
                           runs=runs, seed=hash_seed(seed, "aa", planned))
    classic = stats.sample_size_two_prop(bet["baseline_rate"], bet["mde_relative"])
    rep = {"stamp": STAMP, "runs": runs, "seed": seed,
           "planned_weeks": planned, "planned_per_arm": planned * weekly,
           "checkpoint_sizes_per_arm": power["checkpoint_sizes_per_arm"],
           "p_answer": power["SWITCH"], "p_wrong_stop": power["STOP_B"], "p_no_difference": power["NO_RELIABLE_DIFFERENCE"],
           "p_switch_blocked_by_guard": power["switch_blocked_by_guard"],
           "aa_false_switch": aa["SWITCH"], "aa_false_stop": aa["STOP_B"], "aa_b_leads_interim": aa["b_leads_interim"],
           "classic_n_per_arm": classic, "classic_weeks": math.ceil(classic / weekly), "by_week": by_week,
           "decidable": power["SWITCH"] >= rule["decidable_min"], "baseline_source": bet["baseline_source"]}
    if not rep["decidable"]:
        rep["suggestions"] = suggest_fixes(bet, runs=max(500, runs // 2))
    return rep


def hash_seed(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def suggest_fixes(bet, runs=1000):
    """Concrete, re-simulated suggestions when a bet is undecidable (all at max_weeks)."""
    rule = bet["decision_rule"]
    weekly, maxw, base = bet["weekly_volume_per_arm"], bet["max_weeks"], bet["baseline_rate"]
    guards = [(g["metric"], g.get("baseline", B2B_DEFAULTS.get(g["metric"], 0.005)), g["max_harm_abs"])
              for g in bet.get("guardrails", [])]

    def chance(baseline, mde, per_arm):
        return simulate_schedule(baseline, mde, per_arm, bet["checkpoints"], rule, guards, runs=runs,
                                 seed=hash_seed(bet.get("seed", 0), "fix", baseline, mde, per_arm))["SWITCH"]

    out = []
    for mde in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0):
        if mde <= bet["mde_relative"] or base * (1 + mde) >= 1:
            continue
        p = chance(base, mde, maxw * weekly)
        if p >= rule["decidable_min"]:
            out.append({"fix": "bolder_variant", "mde_relative": mde, "p_answer": p,
                        "text": "Only a variant bold enough to lift the rate by %d%% or more can be detected in %d weeks."
                                % (round(mde * 100), maxw)})
            break
    if bet["primary_metric"] in ("meeting", "positive_reply"):
        p = chance(B2B_DEFAULTS["reply"], bet["mde_relative"], maxw * weekly)
        out.append({"fix": "higher_volume_metric", "metric": "reply", "assumed_baseline": B2B_DEFAULTS["reply"],
                    "p_answer": p, "caveat": "replies are not meetings: a reply win does not prove a meeting win"})
    n_needed = stats.sample_size_two_prop(base, bet["mde_relative"])
    out.append({"fix": "longer_window", "weeks_needed_classic": math.ceil(n_needed / weekly),
                "text": "At the current volume the classic formula needs about %d weeks." % math.ceil(n_needed / weekly)})
    out.append({"fix": "pool_segments", "weekly_per_arm_needed": math.ceil(n_needed / maxw),
                "caveat": "pooling widens the scope; the belief it tests widens with it"})
    return out


def forecast(eA, nA, eB, nB, final_per_arm, baseline, rule, runs=2000, seed=0):
    """Chance of a verdict (SWITCH or STOP_B) at the final checkpoint, conditioned on the data so far:
    draw (pA, pB) from the current posterior, simulate the rest of the sample, apply the final rule."""
    rng = random.Random(seed)
    aA, bA = stats.posterior(eA, nA)
    aB, bB = stats.posterior(eB, nB)
    rest = max(0, final_per_arm - max(nA, nB))
    hit = 0
    for _ in range(runs):
        pa, pb = rng.betavariate(aA, bA), rng.betavariate(aB, bB)
        fa = eA + stats.binomial(rest, pa, rng)
        fb = eB + stats.binomial(rest, pb, rng)
        v = stats.decide_lazy((fa, nA + rest, fb, nB + rest), [], baseline, rule, True)
        hit += v in ("SWITCH", "STOP_B")
    return hit / runs


def chance_of_gap(baseline, n_per_arm, gap, runs=20000, seed=0):
    """P(|events_B - events_A| >= gap) when both arms truly share `baseline`, n_per_arm sends each (A/A, seeded).
    The fake-winner panel's base rate (CP2 review change 2): 'a lead this big or bigger happens by chance in X%'."""
    rng = random.Random(seed)
    hit = 0
    for _ in range(runs):
        if abs(stats.binomial(n_per_arm, baseline, rng) - stats.binomial(n_per_arm, baseline, rng)) >= gap:
            hit += 1
    return hit / runs


# ------------------------------------------------------------------ calibration (CP2, PROTOCOL Amendment 1)
CAL_SIZES = (1000, 2500, 5000)
CAL_LADDER = (0.95, 0.97, 0.975, 0.98, 0.99)


def calibrate(runs=20000, seed=20261118, baseline=0.03, sizes=CAL_SIZES):
    """A/A false-switch and false-stop with two looks (50% / 100%), primary metric only, for each planned size.
    t_cal = first t on the ladder whose false-switch is <= 5% at every size. All measured rates are kept."""
    rows = []
    t_cal = None
    for t in CAL_LADDER:
        rule = dict(stats.DEFAULT_RULE, p_switch=t, p_stop=round(1 - t, 6))
        per = []
        for n in sizes:
            r = simulate_schedule(baseline, 0.0, n, [0.5, 1.0], rule, (), runs=runs, seed=hash_seed(seed, t, n))
            per.append({"planned_per_arm": n, "false_switch": r["SWITCH"], "false_stop": r["STOP_B"],
                        "b_leads_interim": r["b_leads_interim"],
                        "false_switch_ci95": stats.wilson(round(r["SWITCH"] * runs), runs),
                        "false_stop_ci95": stats.wilson(round(r["STOP_B"] * runs), runs)})
        ok = all(p["false_switch"] <= 0.05 for p in per)
        rows.append({"p_switch": t, "p_stop": round(1 - t, 6), "sizes": per, "meets_5pct": ok})
        if ok:
            t_cal = t
            break
    return {"stamp": STAMP, "runs": runs, "seed": seed, "baseline": baseline, "looks": [0.5, 1.0],
            "ladder_tried": rows, "t_cal": t_cal}


# ------------------------------------------------------------------ contacts and outcomes for the demo
def make_contacts(n, seed):
    rng = random.Random(seed)
    return ["ct_%012x" % rng.getrandbits(48) for _ in range(n)]


def make_outcomes(assignment, truth, week, sent_date, seed, contacts=None):
    """Per-contact outcome rows for one week's sends. assignment: {contact_id: arm}.
    truth: {"A": {metric: rate}, "B": {metric: rate}}. reply is drawn first; positive/negative are sub-shares of
    replies; unsubscribe is independent."""
    rows = []
    for cid in contacts if contacts is not None else sorted(assignment):
        arm = assignment[cid]
        rng = seeded(seed, week, cid)
        t = truth[arm]
        reply = rng.random() < t["reply"]
        pos = reply and rng.random() < t["positive_reply"] / t["reply"]
        neg = reply and not pos and rng.random() < t["negative_reply"] / max(1e-12, t["reply"] - t["positive_reply"])
        unsub = rng.random() < t["unsubscribe"]
        rows.append({"contact_id": cid, "arm_sent": arm, "sent_at": sent_date, "reply": int(reply),
                     "positive_reply": int(pos), "negative_reply": int(neg), "unsubscribe": int(unsub), "stamp": STAMP})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrate"); c.add_argument("--runs", type=int, default=20000); c.add_argument("--out")
    k = sub.add_parser("contacts"); k.add_argument("--n", type=int, required=True); k.add_argument("--seed", type=int, required=True)
    k.add_argument("--out", required=True)
    o = sub.add_parser("outcomes", help="one week of per-contact outcomes for contacts already assigned")
    o.add_argument("--assignment", required=True, help="assignment.csv (contact_id,arm)")
    o.add_argument("--truth", required=True, help='JSON {"A": {metric: rate}, "B": {...}}')
    o.add_argument("--week", type=int, required=True); o.add_argument("--per-arm", type=int, required=True)
    o.add_argument("--date", required=True); o.add_argument("--seed", type=int, required=True); o.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "calibrate":
        res = calibrate(runs=a.runs)
        text = json.dumps(res, indent=2, sort_keys=True) + "\n"
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
        print(text)
    elif a.cmd == "contacts":
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["contact_id", "stamp"])
            for cid in make_contacts(a.n, a.seed):
                w.writerow([cid, STAMP])
        print(json.dumps({"written": a.out, "n": a.n, "stamp": STAMP}))
    elif a.cmd == "outcomes":
        with open(a.assignment, newline="", encoding="utf-8") as f:
            asg = {r["contact_id"]: r["arm"] for r in csv.DictReader(f)}
        truth = json.loads(Path(a.truth).read_text(encoding="utf-8"))
        week_contacts = week_slice(asg, a.week, a.per_arm)
        rows = make_outcomes(asg, truth, a.week, a.date, a.seed, contacts=week_contacts)
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(json.dumps({"written": a.out, "rows": len(rows), "week": a.week, "stamp": STAMP}))
    return 0


def week_slice(asg, week, per_arm):
    """Contacts sent in a given week: the next per_arm contacts of each arm in sorted-ID order, interleaved by ID."""
    by = {"A": sorted(c for c, x in asg.items() if x == "A"), "B": sorted(c for c, x in asg.items() if x == "B")}
    lo, hi = (week - 1) * per_arm, week * per_arm
    if any(len(v) < hi for v in by.values()):
        raise SystemExit("not enough assigned contacts for week %d" % week)
    return sorted(by["A"][lo:hi] + by["B"][lo:hi])


if __name__ == "__main__":
    sys.exit(main())
