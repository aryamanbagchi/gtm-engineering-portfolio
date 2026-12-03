#!/usr/bin/env python3
"""Validation harness on the Upworthy Research Archive (Matias, Munger, Aubin Le Quere & Ebersole 2021, CC BY 4.0;
2024 Author Correction). Follows validation/PROTOCOL.md, whose hash must match validation/SPLIT.lock.

    python3 tools/upworthy.py check                      # hashes: protocol, data files, calibration
    python3 tools/upworthy.py dev   [--pair-seed 11]     # exploratory split; any number of runs -> validation/dev/
    python3 tools/upworthy.py final                      # confirmatory split; ONE run, frozen -> validation/final/
    python3 tools/upworthy.py hunch-pairs --split dev|final   # writes the model-facing pair file (headlines only)
    python3 tools/upworthy.py hunch-score --split dev|final --answers <model>=<file> ...
    python3 tools/upworthy.py split                      # refuses: the split is locked

Standard library only.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import stats  # noqa: E402

PROJECT = TOOLS.parent
N_GRID = (100, 300, 1000)
REMAINDER_MIN = 1500
TRUTH = (0.99, 0.95)            # primary, sensitivity
PAIR_SEEDS = (11, 22, 33)       # primary, robustness
ERRATUM_EXACT = ("2013-06-25", "2014-01-10")
ERRATUM_BUFFERED = ("2013-06-24", "2014-01-11")
EMO_WORDS = ("amazing incredible shocking heartbreaking heartwarming powerful beautiful hilarious outrageous terrifying "
             "stunning brilliant awesome epic insane unbelievable genius perfect worst best love hate cry tears never "
             "everyone you your this why").split()


class Refused(RuntimeError):
    pass


def vdir():
    return Path(os.environ.get("UPWORTHY_VALIDATION_DIR", PROJECT / "validation"))


def ddir():
    return Path(os.environ.get("UPWORTHY_DATA_DIR", PROJECT / "data" / "upworthy"))


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rng_for(*parts):
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest(), 16))


def lock():
    return json.loads((vdir() / "SPLIT.lock").read_text(encoding="utf-8"))


def expected_protocol_sha(lk):
    am = lk.get("protocol_amendments") or []
    return am[-1]["sha256_after"] if am else lk["protocol"]["sha256"]


def check_protocol():
    lk = lock()
    got = sha_file(vdir() / "PROTOCOL.md")
    if got != expected_protocol_sha(lk):
        raise Refused("PROTOCOL.md hash %s does not match SPLIT.lock (%s). Changes must be appended as an amendment "
                      "and rehashed into SPLIT.lock." % (got[:12], expected_protocol_sha(lk)[:12]))
    return lk


def t_cal(lk):
    cal = vdir() / "calibration.json"
    if "calibration" not in lk or sha_file(cal) != lk["calibration"]["sha256"]:
        raise Refused("calibration.json missing or changed since it was recorded in SPLIT.lock")
    return json.loads(cal.read_text(encoding="utf-8"))["t_cal"]


# ------------------------------------------------------------------ load, hygiene, erratum
def load(path):
    csv.field_size_limit(10 ** 9)
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    tests, bad = {}, 0
    for i, r in enumerate(rows):
        try:
            imp, clk = int(r["impressions"]), int(r["clicks"])
        except (ValueError, KeyError):
            bad += 1
            continue
        if imp <= 0 or clk < 0 or clk > imp:
            bad += 1
            continue
        tests.setdefault(r["clickability_test_id"], []).append(
            {"row": i, "test": r["clickability_test_id"], "date": (r.get("created_at") or "")[:10], "headline": r["headline"],
             "image": r.get("eyecatcher_id") or "", "N": imp, "K": clk, "winner": (r.get("winner") or "").strip()})
    return tests, {"packages": len(rows), "dropped_bad_packages": bad}


def in_window(test, window):
    lo, hi = window
    return any(lo <= p["date"] <= hi for p in test)


def apply_erratum(tests):
    exact = sum(1 for t in tests.values() if in_window(t, ERRATUM_EXACT))
    buffered = {k for k, t in tests.items() if in_window(t, ERRATUM_BUFFERED)}
    kept = {k: t for k, t in tests.items() if k not in buffered}
    return kept, {"tests": len(tests), "dropped_exact_window": exact, "dropped_buffered_window": len(buffered), "kept": len(kept)}


# ------------------------------------------------------------------ pairs
def choose_pairs(tests, pair_seed):
    """PROTOCOL section 1: same non-empty image, different stripped headline; one pair per test; seeded A/B coin."""
    out = []
    for tid in sorted(tests):
        pk = sorted(tests[tid], key=lambda p: p["row"])
        cands = [(x, y) for i, x in enumerate(pk) for y in pk[i + 1:]
                 if x["image"] and x["image"] == y["image"] and x["headline"].strip() != y["headline"].strip()]
        if not cands:
            continue
        r = rng_for(pair_seed, tid)
        x, y = cands[r.randrange(len(cands))]
        a, b = (x, y) if r.random() < 0.5 else (y, x)
        out.append({"test": tid, "A": a, "B": b})
    return out


def truth_label(kA, nA, kB, nB, thr):
    aA, bA = stats.posterior(kA, nA)
    aB, bB = stats.posterior(kB, nB)
    p = stats.prob_b_beats_a(aA, bA, aB, bB)
    return ("B" if p >= thr else "A" if p <= 1 - thr else None), p


# ------------------------------------------------------------------ fake-winner study
def pct_q(xs, q):
    xs = sorted(xs)
    return xs[int(q * (len(xs) - 1))] if xs else None


def prop(k, n):
    lo, hi = stats.wilson(k, n)
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci95": [lo, hi]}


def fake_winner(pairs, n, truth_thr, judge_t, pair_seed):
    sample_seed = pair_seed
    elig = [p for p in pairs if p["A"]["N"] - n >= REMAINDER_MIN and p["B"]["N"] - n >= REMAINDER_MIN]
    rec = []
    for p in elig:
        ks = {}
        for arm in "AB":
            x = p[arm]
            ks[arm] = stats.hypergeometric(x["N"], x["K"], n, rng_for(sample_seed, p["test"], n, arm))
        truth, ptrue = truth_label(p["A"]["K"] - ks["A"], p["A"]["N"] - n, p["B"]["K"] - ks["B"], p["B"]["N"] - n, truth_thr)
        if ks["A"] == ks["B"]:
            naive, tie = ("A" if rng_for("tie", pair_seed, p["test"], n).random() < 0.5 else "B"), True
        else:
            naive, tie = ("B" if ks["B"] > ks["A"] else "A"), False
        judge = stats.judge_single_look(ks["A"], ks["B"], n, judge_t)
        rec.append({"truth": truth, "naive": naive, "tie": tie, "judge": judge, "kA": ks["A"], "kB": ks["B"],
                    "rem_clicks": [p["A"]["K"] - ks["A"], p["B"]["K"] - ks["B"]]})
    dec = [r for r in rec if r["truth"]]
    unc = [r for r in rec if not r["truth"]]
    spoke_dec = [r for r in dec if r["judge"]]
    ev = [r["kA"] for r in rec] + [r["kB"] for r in rec]
    rcd = [c for r in dec for c in r["rem_clicks"]]
    rcu = [c for r in unc for c in r["rem_clicks"]]
    return {
        "n": n, "truth_threshold": truth_thr, "judge_t": judge_t, "pair_seed": pair_seed,
        "eligible": len(rec), "decisive": len(dec), "no_clear_truth": len(unc),
        "events_per_arm_median": pct_q(ev, 0.5), "events_per_arm_p10": pct_q(ev, 0.1), "events_per_arm_p90": pct_q(ev, 0.9),
        "naive_tie_rate": prop(sum(r["tie"] for r in rec), len(rec)),
        "naive_wrong_pick": prop(sum(r["naive"] != r["truth"] for r in dec), len(dec)),
        "judge_decision_rate_all": prop(sum(bool(r["judge"]) for r in rec), len(rec)),
        "judge_decision_rate_decisive": prop(len(spoke_dec), len(dec)),
        "judge_wrong_when_speaks": prop(sum(r["judge"] != r["truth"] for r in spoke_dec), len(spoke_dec)),
        "judge_correct_per_100_decisive": (100 * sum(r["judge"] == r["truth"] for r in spoke_dec) / len(dec)) if dec else None,
        "false_winner_naive_no_clear": prop(len(unc), len(unc)),
        "false_winner_judge_no_clear": prop(sum(bool(r["judge"]) for r in unc), len(unc)),
        "remainder_clicks_decisive": {"p10": pct_q(rcd, 0.1), "median": pct_q(rcd, 0.5), "p90": pct_q(rcd, 0.9)},
        "remainder_clicks_no_clear": {"p10": pct_q(rcu, 0.1), "median": pct_q(rcu, 0.5), "p90": pct_q(rcu, 0.9)},
    }


def fmt_pct(x):
    return "n/a" if x is None else "%.0f%%" % (100 * x)


def fmt_range(rng):
    if not rng:
        return "n/a"
    lo, hi = rng
    a, b = "%.0f" % (100 * lo), "%.0f" % (100 * hi)
    return ("%s%%" % a) if a == b else ("%s–%s%%" % (a, b))


def clicks(e):
    return "about %s click%s" % (e, "" if e == 1 else "s")


def headline(r, spread):
    """Amendment 2 headline (two sentences, matching denominators), with the CP3-review wording rules:
    the 3-seed range is printed next to every seed-11 number, zero error counts are shown as counts with the upper CI
    (never '0%'), and clicks are pluralised."""
    n = r["n"]
    sp = lambda key: fmt_range(spread.get("%s@%d" % (key, n)))  # noqa: E731
    y = r["judge_wrong_when_speaks"]
    if y["n"] == 0:
        ytxt = "made no verdicts"
    elif y["k"] == 0:
        ytxt = "was wrong on 0 of %d verdicts (95%% CI up to %.1f%%; %s across seeds)" % (y["n"], 100 * y["ci95"][1], sp("judge_wrong_when_speaks"))
    else:
        ytxt = "was wrong on %d of %d verdicts (%s; 95%% CI %.0f–%.0f%%; %s across seeds)" % (
            y["k"], y["n"], fmt_pct(y["rate"]), 100 * y["ci95"][0], 100 * y["ci95"][1], sp("judge_wrong_when_speaks"))
    return ("On tests where the true winner is known (%s per arm), naive picking was wrong %s (%s across seeds). "
            "The desk gave a verdict on %s of those (%s across seeds) and %s. "
            "On tests with no clear winner, the desk still declared one %s of the time (%s across seeds); the naive rule always does."
            % (clicks(r["events_per_arm_median"]), fmt_pct(r["naive_wrong_pick"]["rate"]), sp("naive_wrong_pick"),
               fmt_pct(r["judge_decision_rate_decisive"]["rate"]), sp("judge_decision_rate_decisive"), ytxt,
               fmt_pct(r["false_winner_judge_no_clear"]["rate"]), sp("false_winner_judge_no_clear")))


def per_100(r):
    """CP3 review B: out of 100 tests with a known winner (existing metrics only, no new analysis)."""
    x = r["naive_wrong_pick"]["rate"] or 0
    z = r["judge_decision_rate_decisive"]["rate"] or 0
    y = r["judge_wrong_when_speaks"]["rate"] or 0
    return {"naive": {"right": round(100 * (1 - x), 1), "wrong": round(100 * x, 1), "not_yet": 0.0},
            "desk": {"right": round(100 * z * (1 - y), 1), "wrong": round(100 * z * y, 1), "not_yet": round(100 * (1 - z), 1)}}


def run_study(path, pair_seeds=PAIR_SEEDS, tcal=None):
    tests, hyg = load(path)
    kept, err = apply_erratum(tests)
    res = {"file": Path(path).name, "file_sha256": sha_file(path), "hygiene": hyg, "erratum": err, "t_cal": tcal,
           "runs": []}
    for seed in pair_seeds:
        pairs = choose_pairs(kept, seed)
        for thr in TRUTH:
            for jt in sorted({tcal, 0.95}):
                for n in N_GRID:
                    r = fake_winner(pairs, n, thr, jt, seed)
                    r["pairs_total"] = len(pairs)
                    res["runs"].append(r)
    spread = {}
    for n in N_GRID:
        rows = [r for r in res["runs"] if r["n"] == n and r["truth_threshold"] == TRUTH[0] and r["judge_t"] == tcal]
        for key in ("naive_wrong_pick", "judge_decision_rate_decisive", "judge_wrong_when_speaks", "false_winner_judge_no_clear"):
            vals = [r[key]["rate"] for r in rows if r[key]["rate"] is not None]
            spread["%s@%d" % (key, n)] = [min(vals), max(vals)] if vals else None
    res["seed_spread"] = spread
    prim = [r for r in res["runs"] if r["pair_seed"] == PAIR_SEEDS[0] and r["truth_threshold"] == TRUTH[0] and r["judge_t"] == tcal]
    # Amendment 2: matching denominators. Z_dec and Y are both on decisive pairs; U is on no-clear-truth pairs.
    res["fake_winner"] = {"primary": [{"n": r["n"], "events_per_arm_median": r["events_per_arm_median"],
                                       "decisive": r["decisive"], "no_clear_truth": r["no_clear_truth"],
                                       "naive_wrong": r["naive_wrong_pick"]["rate"],
                                       "naive_wrong_ci95": r["naive_wrong_pick"]["ci95"],
                                       "judge_speaks_decisive": r["judge_decision_rate_decisive"]["rate"],
                                       "judge_speaks_decisive_ci95": r["judge_decision_rate_decisive"]["ci95"],
                                       "judge_wrong_when_speaks": r["judge_wrong_when_speaks"]["rate"],
                                       "judge_wrong_when_speaks_ci95": r["judge_wrong_when_speaks"]["ci95"],
                                       "judge_verdicts_decisive": r["judge_wrong_when_speaks"]["n"],
                                       "judge_declares_no_clear": r["false_winner_judge_no_clear"]["rate"],
                                       "judge_declares_no_clear_ci95": r["false_winner_judge_no_clear"]["ci95"],
                                       "judge_declares_no_clear_at_truth095": next(
                                           (x["false_winner_judge_no_clear"]["rate"] for x in res["runs"]
                                            if x["pair_seed"] == r["pair_seed"] and x["truth_threshold"] == TRUTH[1]
                                            and x["judge_t"] == tcal and x["n"] == r["n"]), None),
                                       "per_100_decisive_tests": per_100(r),
                                       "headline": headline(r, spread)} for r in prim]}
    return res


# ------------------------------------------------------------------ hunch study
def hunch_select(path, split):
    tests, _ = load(path)
    kept, _ = apply_erratum(tests)
    pairs = choose_pairs(kept, PAIR_SEEDS[0])
    dec = []
    for p in pairs:
        truth, ptrue = truth_label(p["A"]["K"], p["A"]["N"], p["B"]["K"], p["B"]["N"], TRUTH[0])
        if truth:
            dec.append((p, truth))
    cap = 50 if split == "dev" else 200
    r = rng_for("hunch-dev" if split == "dev" else "hunch-final")
    chosen = sorted(r.sample(dec, min(cap, len(dec))), key=lambda x: x[0]["test"])
    items = []
    for i, (p, truth) in enumerate(chosen, 1):
        first_is_a = rng_for("order", p["test"]).random() < 0.5
        h1, h2 = (p["A"], p["B"]) if first_is_a else (p["B"], p["A"])
        correct = "1" if (truth == "A") == first_is_a else "2"
        items.append({"item": i, "test": p["test"], "h1": h1["headline"].strip(), "h2": h2["headline"].strip(), "truth": correct,
                      # cross-check only: defined when exactly one of the two packages carries the archive's winner flag
                      "archive_winner_agrees": None if (h1["winner"].lower() == "true") == (h2["winner"].lower() == "true") else
                      ((h1["winner"].lower() == "true") == (correct == "1"))})
    return items


def h_len(h1, h2):
    return "1" if len(h1) >= len(h2) else "2"


def emo_count(h):
    return sum(1 for w in re.findall(r"[a-z']+", h.lower()) if w.strip("'") in EMO_WORDS)


def h_emo(h1, h2):
    a, b = emo_count(h1), emo_count(h2)
    return h_len(h1, h2) if a == b else ("1" if a > b else "2")


def parse_answers(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\d+)\s*[:.)-]\s*([12])\s*$", line)
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


def score(items, answers):
    n = len(items)
    got = [answers.get(it["item"]) for it in items]
    correct = sum(g == it["truth"] for g, it in zip(got, items))
    valid = [g for g in got if g in ("1", "2")]
    return {"pairs": n, "correct": correct, "accuracy": prop(correct, n), "invalid_or_missing": n - len(valid),
            "position_bias_share_1": (sum(g == "1" for g in valid) / len(valid)) if valid else None}


# ------------------------------------------------------------------ commands
def cmd_check(a):
    lk = check_protocol()
    out = {"protocol": "ok", "t_cal": t_cal(lk)}
    for key in ("development", "final_run"):
        f = ddir() / lk[key]["file"]
        out[key] = "ok" if f.exists() and sha_file(f) == lk[key]["sha256"] else "MISSING OR CHANGED"
    return out


def data_file(lk, key):
    f = ddir() / lk[key]["file"]
    if sha_file(f) != lk[key]["sha256"]:
        raise Refused("%s does not match its SHA-256 in SPLIT.lock" % f.name)
    return f


def cmd_dev(a):
    lk = check_protocol()
    tc = t_cal(lk)
    res = run_study(data_file(lk, "development"), (a.pair_seed,) if a.pair_seed else PAIR_SEEDS, tc)
    res["split"] = "development (exploratory)"
    res["run_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = vdir() / "dev" / ("fakewinner-%s.json" % res["run_at"].replace(":", ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"written": str(out), "primary": res["fake_winner"]["primary"], "erratum": res["erratum"]}


def cmd_final(a):
    lk = check_protocol()
    tc = t_cal(lk)
    fdir = vdir() / "final"
    if (fdir / "RUN.lock").exists():
        raise Refused("the confirmatory run has already happened (final/RUN.lock). It runs once.")
    fdir.mkdir(parents=True, exist_ok=True)
    (fdir / "RUN.lock").write_text(json.dumps({"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                               "protocol_sha256": expected_protocol_sha(lk)}) + "\n", encoding="utf-8")
    res = run_study(data_file(lk, "final_run"), PAIR_SEEDS, tc)
    res["split"] = "confirmatory (single frozen run)"
    text = json.dumps(res, indent=1, sort_keys=True) + "\n"
    (fdir / "results.json").write_text(text, encoding="utf-8")
    h = hashlib.sha256(text.encode()).hexdigest()
    lk["final_results"] = {"file": "validation/final/results.json", "sha256": h,
                           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    lk["confirmatory_access_log"].append("%s final run: the single confirmatory run (upworthy.py final)" % lk["final_results"]["at"])
    (vdir() / "SPLIT.lock").write_text(json.dumps(lk, indent=2) + "\n", encoding="utf-8")
    return {"written": str(fdir / "results.json"), "sha256": h, "primary": res["fake_winner"]["primary"]}


def cmd_split(a):
    if (vdir() / "SPLIT.lock").exists():
        raise Refused("refused: the split is locked (validation/SPLIT.lock). Re-splitting after looking at data is not allowed.")
    raise Refused("no SPLIT.lock; the split is the archive authors' own (see SOURCE.md)")


def cmd_hunch_pairs(a):
    lk = check_protocol()
    if a.split == "final" and not (vdir() / "final" / "RUN.lock").exists():
        raise Refused("run the fake-winner final run first; the confirmatory file is opened once, in order")
    f = data_file(lk, "development" if a.split == "dev" else "final_run")
    items = hunch_select(f, a.split)
    d = vdir() / "hunch"
    d.mkdir(parents=True, exist_ok=True)
    (d / ("%s-key.json" % a.split)).write_text(json.dumps(items, indent=1) + "\n", encoding="utf-8")
    shown = "\n".join("%d. (1) %s | (2) %s" % (it["item"], it["h1"], it["h2"]) for it in items)
    (d / ("%s-items.txt" % a.split)).write_text(shown + "\n", encoding="utf-8")
    prompt = vdir() / "hunch_prompt.txt"
    if "hunch_prompt" in lk and sha_file(prompt) != lk["hunch_prompt"]["sha256"]:
        raise Refused("hunch_prompt.txt changed since it was registered (Amendment 2)")
    template = prompt.read_text(encoding="utf-8")
    lines = shown.split("\n")
    batches = []
    for b in range(0, len(lines), 50):           # PROTOCOL Amendment 2: at most 50 items per subagent call
        name = "%s-prompt-b%d.txt" % (a.split, b // 50 + 1)
        (d / name).write_text(template.replace("{ITEMS}", "\n".join(lines[b:b + 50])), encoding="utf-8")
        batches.append(str(d / name))
    return {"items": len(items), "prompt_files": batches, "key_file": str(d / ("%s-key.json" % a.split))}


def cmd_hunch_score(a):
    d = vdir() / "hunch"
    items = json.loads((d / ("%s-key.json" % a.split)).read_text(encoding="utf-8"))
    res = {"split": a.split, "models": {}, "comparators": {}}
    answers = {}
    for spec in a.answers or []:
        name, path = spec.split("=", 1)
        answers[name] = parse_answers(Path(path).read_text(encoding="utf-8"))
        res["models"][name] = score(items, answers[name])
    for name, fn in (("H-len", h_len), ("H-emo", h_emo)):
        res["comparators"][name] = score(items, {it["item"]: fn(it["h1"], it["h2"]) for it in items})
    names = sorted(answers)
    if len(names) >= 2:
        x, y = answers[names[0]], answers[names[1]]
        both = [it["item"] for it in items if x.get(it["item"]) in ("1", "2") and y.get(it["item"]) in ("1", "2")]
        res["agreement_%s_%s" % (names[0], names[1])] = prop(sum(x[i] == y[i] for i in both), len(both))
    ag = [it["archive_winner_agrees"] for it in items if it["archive_winner_agrees"] is not None]
    res["archive_winner_flag_agrees_with_truth"] = prop(sum(ag), len(ag))
    (d / ("%s-scores.json" % a.split)).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("dev"); s.add_argument("--pair-seed", type=int)
    sub.add_parser("final")
    sub.add_parser("split")
    s = sub.add_parser("hunch-pairs"); s.add_argument("--split", choices=("dev", "final"), required=True)
    s = sub.add_parser("hunch-score"); s.add_argument("--split", choices=("dev", "final"), required=True)
    s.add_argument("--answers", nargs="*")
    a = ap.parse_args(argv)
    try:
        out = {"check": cmd_check, "dev": cmd_dev, "final": cmd_final, "split": cmd_split,
               "hunch-pairs": cmd_hunch_pairs, "hunch-score": cmd_hunch_score}[a.cmd](a)
    except Refused as e:
        print(json.dumps({"ok": False, "refused": str(e)}, indent=2))
        return 2
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
