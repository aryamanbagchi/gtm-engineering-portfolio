#!/usr/bin/env python3
"""Pure math for the Growth Bet Desk. No I/O, standard library only, Python 3.10+.

Every random function takes an explicit random.Random, so the same seed always gives the same output.
Python 3.10 has no random.binomialvariate, so binomial() and hypergeometric() below are exact stdlib samplers.
"""
import math
import random
from statistics import NormalDist

_N = NormalDist()


# ------------------------------------------------------------------ Beta posteriors
def lbeta(a, b):
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def posterior(events, n, prior=(1, 1)):
    """Beta(prior_a + events, prior_b + n - events). Integer parameters with the default Beta(1,1) prior."""
    if not (0 <= events <= n):
        raise ValueError("need 0 <= events <= n (got %r of %r)" % (events, n))
    return prior[0] + events, prior[1] + n - events


def prob_b_beats_a(aA, bA, aB, bB):
    """Exact P(pB > pA) for pA ~ Beta(aA,bA), pB ~ Beta(aB,bB), integer aB (closed form, Evan Miller).
    Sums over the smaller of aA/aB using P(B>A) = 1 - P(A>B) (ties have probability 0)."""
    if int(aA) != aA or int(aB) != aB:
        raise ValueError("closed form needs integer alpha parameters")
    if aB > aA:
        return 1.0 - prob_b_beats_a(aB, bB, aA, bA)
    base = lbeta(aA, bA)
    total = 0.0
    for i in range(int(aB)):
        total += math.exp(lbeta(aA + i, bA + bB) - math.log(bB + i) - lbeta(1 + i, bB) - base)
    return min(1.0, max(0.0, total))


def expected_loss(aA, bA, aB, bB):
    """(loss of choosing B, loss of choosing A) = (E[max(pA-pB,0)], E[max(pB-pA,0)]), closed form.
    E[max(pA-pB,0)] = E[pA]*P(Beta(aA+1,bA) > pB) - E[pB]*P(pA > Beta(aB+1,bB))."""
    mA, mB = aA / (aA + bA), aB / (aB + bB)
    loss_b = mA * (1 - prob_b_beats_a(aA + 1, bA, aB, bB)) - mB * (1 - prob_b_beats_a(aA, bA, aB + 1, bB))
    loss_b = max(0.0, loss_b)
    loss_a = max(0.0, loss_b + mB - mA)   # identity: E[max(B-A,0)] - E[max(A-B,0)] = E[B-A]
    return loss_b, loss_a


# ------------------------------------------------------------------ incomplete beta (for guardrails)
def _betacf(a, b, x, itmax=300, eps=3e-14):
    """Continued fraction for the incomplete beta (modified Lentz; Numerical Recipes betacf)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c; c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c; c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < eps:
            break
    return h


def betainc(a, b, x):
    """Regularized incomplete beta I_x(a, b), i.e. the Beta(a,b) CDF at x."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def beta_pdf(a, b, x):
    if x <= 0 or x >= 1:
        return 0.0
    return math.exp((a - 1) * math.log(x) + (b - 1) * math.log1p(-x) - lbeta(a, b))


def prob_diff_exceeds(aA, bA, aB, bB, tol, steps=160):
    """P(pB - pA > tol), deterministic. Stieltjes sum over pA's CDF (mean +- 10 sd, clipped):
    sum_i [F_A(x_i+1) - F_A(x_i)] * P(pB > mid_i + tol). Using CDF differences keeps it accurate when pA's density
    piles up at 0 (very few events). Tests compare it with Monte Carlo."""
    if tol < 0:
        raise ValueError("tolerance must be >= 0")
    if tol == 0:
        return prob_b_beats_a(aA, bA, aB, bB)
    mean = aA / (aA + bA)
    sd = math.sqrt(aA * bA / ((aA + bA) ** 2 * (aA + bA + 1)))
    lo, hi = max(0.0, mean - 10 * sd), min(1.0 - tol, mean + 10 * sd)
    if hi <= lo:
        return 0.0
    h = (hi - lo) / steps
    total = 0.0
    f_prev = betainc(aA, bA, lo)
    for i in range(steps):
        x1 = lo + (i + 1) * h
        f1 = betainc(aA, bA, x1)
        mid = lo + (i + 0.5) * h
        total += (f1 - f_prev) * (1.0 - betainc(aB, bB, mid + tol))
        f_prev = f1
    return min(1.0, max(0.0, total))


def credible_interval_diff(aA, bA, aB, bB, level=0.90, draws=50000, rng=None):
    """Equal-tailed interval of pB - pA from seeded Monte Carlo draws."""
    rng = rng or random.Random(0)
    d = sorted(rng.betavariate(aB, bB) - rng.betavariate(aA, bA) for _ in range(draws))
    lo = d[int((1 - level) / 2 * (draws - 1))]
    hi = d[int((1 - (1 - level) / 2) * (draws - 1))]
    return lo, hi


# ------------------------------------------------------------------ classic statistics
def wilson(k, n, z=1.959963984540054):
    """Wilson score interval for k successes out of n. Returns (low, high); (0, 1) when n == 0."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def sample_size_two_prop(p, mde_relative, alpha=0.05, power=0.8):
    """Classic two-proportion n per arm (two-sided alpha, unpooled variance)."""
    q = p * (1 + mde_relative)
    if not (0 < p < 1 and 0 < q < 1):
        raise ValueError("rates must be in (0,1)")
    z = _N.inv_cdf(1 - alpha / 2) + _N.inv_cdf(power)
    return math.ceil(z * z * (p * (1 - p) + q * (1 - q)) / (q - p) ** 2)


def srm_pvalue(n_a, n_b, expected_share_a=0.5):
    """Chi-square goodness of fit (df = 1) of sent counts against the planned split."""
    n = n_a + n_b
    if n == 0:
        return 1.0
    ea, eb = n * expected_share_a, n * (1 - expected_share_a)
    chi2 = (n_a - ea) ** 2 / ea + (n_b - eb) ** 2 / eb
    return math.erfc(math.sqrt(chi2 / 2))


# ------------------------------------------------------------------ samplers (stdlib, seeded)
def _binom_inversion(n, p, rng):
    if p == 0 or n == 0:
        return 0
    q = 1 - p
    s = p / q
    a = (n + 1) * s
    r = q ** n
    u = rng.random()
    x = 0
    while u > r:
        u -= r
        x += 1
        if x > n:
            return n
        r *= (a / x - s)
    return x


def binomial(n, p, rng):
    """Exact binomial draw by inversion. Large n*p is split into chunks (sum of binomials is binomial)
    so q**n never underflows. p > 0.5 uses symmetry."""
    if not (0 <= p <= 1) or n < 0:
        raise ValueError("bad binomial parameters")
    if p > 0.5:
        return n - binomial(n, 1 - p, rng)
    total, left = 0, n
    chunk = max(1, int(100 / p)) if p > 0 else n   # chunk mean <= ~100
    while left > 0:
        m = min(chunk, left)
        total += _binom_inversion(m, p, rng)
        left -= m
    return total


def hypergeometric(N, K, n, rng):
    """Successes in n draws without replacement from N items of which K are successes (sequential draw)."""
    if not (0 <= K <= N and 0 <= n <= N):
        raise ValueError("bad hypergeometric parameters")
    k = 0
    for _ in range(n):
        if rng.random() * N < K:
            k += 1
            K -= 1
        N -= 1
    return k


# ------------------------------------------------------------------ the decision rule (pure)
# p_switch 0.97 / p_stop 0.03: tightened from the build prompt's 0.95 / 0.05 by the CP2 A/A calibration
# (validation/calibration.json: 0.95 gave 7.7-7.9% false switches with two looks; 0.97 gives 4.7-4.9%).
DEFAULT_RULE = {"p_switch": 0.97, "p_stop": 0.03, "el_max_frac_of_baseline": 0.05,
                "guard_harm_p": 0.8, "guard_pass_p": 0.2, "decidable_min": 0.6}

VERDICTS = ("SWITCH", "STOP_B", "KEEP_RUNNING", "NO_RELIABLE_DIFFERENCE")


def guardrail_state(eA, nA, eB, nB, tol, rule):
    """'harm' if P(pB - pA > tol) >= guard_harm_p, 'pass' if <= guard_pass_p, else 'inconclusive'.
    Cheap exact pre-screen: P(diff > tol) <= P(diff > 0), so a small P(B>A) settles 'pass' without quadrature."""
    aA, bA = posterior(eA, nA)
    aB, bB = posterior(eB, nB)
    upper = prob_b_beats_a(aA, bA, aB, bB)
    if upper <= rule["guard_pass_p"]:
        return "pass", upper
    if upper < rule["guard_harm_p"]:
        # cannot be harm; is it a pass?
        p = prob_diff_exceeds(aA, bA, aB, bB, tol)
        return ("pass" if p <= rule["guard_pass_p"] else "inconclusive"), p
    p = prob_diff_exceeds(aA, bA, aB, bB, tol)
    if p >= rule["guard_harm_p"]:
        return "harm", p
    return ("pass" if p <= rule["guard_pass_p"] else "inconclusive"), p


def decide(primary, guards, baseline, rule, final, integrity_ok=True, lag_ok=True):
    """The locked decision rule at a checkpoint.

    primary = (eA, nA, eB, nB); guards = [(name, eA, nA, eB, nB, tol), ...].
    Returns dict(verdict, p_b_better, loss_b, loss_a, guards=[...], blocked=[...]).
    A verdict is only issued when integrity and outcome lag are OK; otherwise verdict=None with reasons."""
    eA, nA, eB, nB = primary
    aA, bA = posterior(eA, nA)
    aB, bB = posterior(eB, nB)
    p = prob_b_beats_a(aA, bA, aB, bB)
    loss_b, loss_a = expected_loss(aA, bA, aB, bB)
    gstates = []
    for name, gA, gnA, gB, gnB, tol in guards:
        state, gp = guardrail_state(gA, gnA, gB, gnB, tol, rule)
        gstates.append({"metric": name, "state": state, "p_harm": gp, "tolerance": tol})
    out = {"p_b_better": p, "loss_b": loss_b, "loss_a": loss_a, "guards": gstates, "blocked": []}
    if not integrity_ok:
        out["blocked"].append("integrity")
    if not lag_ok:
        out["blocked"].append("outcome_lag")
    if out["blocked"]:
        out["verdict"] = None
        return out
    harm = any(g["state"] == "harm" for g in gstates)
    all_pass = all(g["state"] == "pass" for g in gstates)
    if p <= rule["p_stop"] or harm:
        out["verdict"] = "STOP_B"
        out["why"] = "guardrail_harm" if harm and p > rule["p_stop"] else "b_worse"
    elif p >= rule["p_switch"] and loss_b <= rule["el_max_frac_of_baseline"] * baseline and all_pass:
        out["verdict"] = "SWITCH"
    else:
        out["verdict"] = "NO_RELIABLE_DIFFERENCE" if final else "KEEP_RUNNING"
        if p >= rule["p_switch"] and not all_pass:
            out["why"] = "guardrail_inconclusive"
        elif p >= rule["p_switch"]:
            out["why"] = "expected_loss_too_high"
    return out


def decide_lazy(primary, guards, baseline, rule, final):
    """Same verdict as decide() (tests check this), but only computes the guardrail quadrature when it can
    change the verdict. Used by the simulator, where decide() would be called tens of thousands of times."""
    eA, nA, eB, nB = primary
    aA, bA = posterior(eA, nA)
    aB, bB = posterior(eB, nB)
    gpost = []
    for name, gA, gnA, gB, gnB, tol in guards:
        ga, gb = posterior(gA, gnA)
        hb, hbb = posterior(gB, gnB)
        gpost.append((ga, gb, hb, hbb, tol, prob_b_beats_a(ga, gb, hb, hbb)))
    for ga, gb, hb, hbb, tol, upper in gpost:
        if upper >= rule["guard_harm_p"] and prob_diff_exceeds(ga, gb, hb, hbb, tol) >= rule["guard_harm_p"]:
            return "STOP_B"
    p = prob_b_beats_a(aA, bA, aB, bB)
    if p <= rule["p_stop"]:
        return "STOP_B"
    if p >= rule["p_switch"] and expected_loss(aA, bA, aB, bB)[0] <= rule["el_max_frac_of_baseline"] * baseline:
        if all(upper <= rule["guard_pass_p"] or prob_diff_exceeds(ga, gb, hb, hbb, tol) <= rule["guard_pass_p"]
               for ga, gb, hb, hbb, tol, upper in gpost):
            return "SWITCH"
    return "NO_RELIABLE_DIFFERENCE" if final else "KEEP_RUNNING"


def judge_single_look(kA, kB, n, t, el_frac=0.05):
    """Symmetric single-look judge used in the Upworthy validation (PROTOCOL section 2).
    Returns 'B', 'A' or None ('not yet')."""
    aA, bA = posterior(kA, n)
    aB, bB = posterior(kB, n)
    p = prob_b_beats_a(aA, bA, aB, bB)
    pooled = (kA + kB + 1) / (2 * n + 2)
    loss_b, loss_a = expected_loss(aA, bA, aB, bB)
    if p >= t and loss_b <= el_frac * pooled:
        return "B"
    if p <= 1 - t and loss_a <= el_frac * pooled:
        return "A"
    return None
