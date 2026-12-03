#!/usr/bin/env python3
"""DISCLOSED seed search for the scripted demo. Truth: B is NOT better (both arms share the B2B default rates).

CRITERION (pre-declared at CP4b, written and hashed before the search was run; the CP4 run 1 criterion was only
"B leads", kept in demo/demo_seed-cp4-run-1.json):
  (a) at the interim checkpoint (1,500 per arm) B leads A by at least MIN_REL_LEAD relative (replies_B >= 1.25 * replies_A)
      and the verdict there is KEEP_RUNNING, and
  (b) the final checkpoint (3,000 per arm) gives NO_RELIABLE_DIFFERENCE.
Searches outcome seeds 1, 2, 3, ... and keeps the first that meets it. Also computes, by A/A simulation at the same size
and baseline, how often a B lead at least that large happens with no true difference. Writes demo/demo_seed.json."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import betdesk  # noqa: E402
import simulate  # noqa: E402
import stats  # noqa: E402

BET, SEED, PER_WEEK, CONTACT_SEED, N_CONTACTS = "2026-W48-predictable-bill", 4811, 1000, 48, 6400
TRUTH = {"A": dict(simulate.B2B_DEFAULTS), "B": dict(simulate.B2B_DEFAULTS)}
GUARDS = [("unsubscribe", 0.005), ("negative_reply", 0.01)]
MIN_REL_LEAD = 0.25          # pre-declared: B ahead by >= 25% relative at the interim look
AA_RUNS = 20000


def counts(rows, n):
    take = {"A": [], "B": []}
    for r in rows:
        if len(take[r["arm_sent"]]) < n:
            take[r["arm_sent"]].append(r)
    return {arm: {m: sum(x[m] for x in rs) for m in ("reply", "unsubscribe", "negative_reply")} for arm, rs in take.items()}


def main():
    contacts = simulate.make_contacts(N_CONTACTS, CONTACT_SEED)
    asg = {c: betdesk.arm_for(BET, SEED, c) for c in contacts}
    for s in range(1, 501):
        rows = []
        for w in (1, 2, 3):
            rows += simulate.make_outcomes(asg, TRUTH, w, "2026-12-0%d" % w, s, contacts=simulate.week_slice(asg, w, PER_WEEK))
        ok = True
        for n, final in ((1500, False), (3000, True)):
            c = counts(rows, n)
            g = [(m, c["A"][m], n, c["B"][m], n, tol) for m, tol in GUARDS]
            v = stats.decide((c["A"]["reply"], n, c["B"]["reply"], n), g, 0.03, stats.DEFAULT_RULE, final)["verdict"]
            if not final and not (c["B"]["reply"] > c["A"]["reply"] and c["B"]["reply"] >= (1 + MIN_REL_LEAD) * c["A"]["reply"]
                                  and v == "KEEP_RUNNING"):
                ok = False
                break
            if final and v != "NO_RELIABLE_DIFFERENCE":
                ok = False
        if ok:
            rng = __import__("random").Random(20261118)
            hits = 0
            for _ in range(AA_RUNS):
                a_, b_ = stats.binomial(1500, 0.03, rng), stats.binomial(1500, 0.03, rng)
                hits += b_ > a_ and b_ >= (1 + MIN_REL_LEAD) * a_
            info = {"seed_chosen": True, "outcome_seed": s, "seeds_tried": s, "contacts_seed": CONTACT_SEED,
                    "n_contacts": N_CONTACTS, "truth": "no difference",
                    "criterion": "B leads by >= %d%% relative at the interim look (1,500 per arm) with KEEP_RUNNING; "
                                 "final NO_RELIABLE_DIFFERENCE" % round(100 * MIN_REL_LEAD),
                    "criterion_min_relative_lead": MIN_REL_LEAD,
                    "aa_p_lead_at_least_criterion": hits / AA_RUNS, "aa_runs": AA_RUNS,
                    "aa_note": "P(B >= 1.25 x A and B > A) with both arms at 3%, 1,500 per arm, seeded 20261118",
                    "choose_seed_sha256": __import__("hashlib").sha256(Path(__file__).read_bytes()).hexdigest(),
                    "stamp": simulate.STAMP}
            (HERE / "demo_seed.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(info, indent=2))
            return 0
    print("no seed found in 500")
    return 1


if __name__ == "__main__":
    sys.exit(main())
