#!/usr/bin/env python3
"""Turns the bet drafter's output (demo/drafter-output-2026-11-23-v2.json, verbatim) into bet.json files.
The drafter writes hypothesis + copy only. Test parameters below are set here (by the human side), not by the model.
Every outcome later produced for these bets is SIMULATED (truth known)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULE = {"p_switch": 0.97, "p_stop": 0.03, "el_max_frac_of_baseline": 0.05, "guard_harm_p": 0.8, "guard_pass_p": 0.2,
        "decidable_min": 0.6}
SCOPE = {"segment": "b2b_saas_2_20_reps", "channel": "cold_email", "period": "2026-12..2027-01"}
GUARDS = [{"metric": "unsubscribe", "max_harm_abs": 0.005}, {"metric": "negative_reply", "max_harm_abs": 0.01}]
PARAMS = [
    {"bet_id": "2026-W48-predictable-bill", "primary_metric": "reply", "baseline_rate": 0.03, "seed": 4811},
    {"bet_id": "2026-W48-human-expert-meetings", "primary_metric": "meeting", "baseline_rate": 0.003, "seed": 4812},
]


def main(demo_seed_info=None):
    drafts = json.loads((HERE / "drafter-output-2026-11-23-v2.json").read_text(encoding="utf-8"))["bets"]
    out = []
    for d, p in zip(drafts, PARAMS):
        spec = {"bet_id": p["bet_id"], "hypothesis": d["hypothesis"], "evidence": d["evidence"], "belief_id": d["belief_id"],
                "variants": {"A": dict(d["variants"]["A"], label="control"), "B": dict(d["variants"]["B"], label="challenger")},
                "channel": "cold_email", "scope": SCOPE, "unit": "contact", "primary_metric": p["primary_metric"],
                "guardrails": GUARDS, "baseline_rate": p["baseline_rate"], "baseline_source": "assumed", "mde_relative": 0.5,
                "weekly_volume_per_arm": 1000, "max_weeks": 6, "checkpoints": [0.5, 1.0], "decision_rule": RULE,
                "expected_outcome_lag_days": 7, "seed": p["seed"], "drafted_by": "bet-drafter subagent (Sonnet), 2026-11-23, CP4b rerun (claims_used required for both variants)",
                "expected_effect_by_drafter": d["expected_effect"]}
        if p["bet_id"] == "2026-W48-predictable-bill" and demo_seed_info:
            spec["demo"] = demo_seed_info
        path = HERE / ("bet-%s.json" % p["bet_id"])
        path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        out.append(str(path))
    return out


if __name__ == "__main__":
    info = json.loads((HERE / "demo_seed.json").read_text(encoding="utf-8")) if (HERE / "demo_seed.json").exists() else None
    print(json.dumps(main(info), indent=1))
    sys.exit(0)
