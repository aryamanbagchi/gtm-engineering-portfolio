import random
import statistics
import unittest

import helpers  # noqa: F401  (sets sys.path)
import stats


class TestPosterior(unittest.TestCase):
    def test_closed_form_matches_monte_carlo(self):
        for aA, bA, aB, bB in [(31, 971, 46, 956), (2, 99, 5, 96), (1, 1001, 1, 1001), (60, 2000, 55, 2005)]:
            exact = stats.prob_b_beats_a(aA, bA, aB, bB)
            r = random.Random(7)
            n = 200000
            mc = sum(r.betavariate(aB, bB) > r.betavariate(aA, bA) for _ in range(n)) / n
            self.assertAlmostEqual(exact, mc, delta=0.005)

    def test_symmetry(self):
        p = stats.prob_b_beats_a(12, 300, 20, 290)
        self.assertAlmostEqual(p + stats.prob_b_beats_a(20, 290, 12, 300), 1.0, places=9)

    def test_expected_loss_matches_monte_carlo(self):
        aA, bA, aB, bB = 31, 971, 40, 962
        lb, la = stats.expected_loss(aA, bA, aB, bB)
        r = random.Random(11)
        n = 200000
        d = [r.betavariate(aB, bB) - r.betavariate(aA, bA) for _ in range(n)]
        self.assertAlmostEqual(lb, sum(max(-x, 0) for x in d) / n, delta=0.0002)
        self.assertAlmostEqual(la, sum(max(x, 0) for x in d) / n, delta=0.0002)

    def test_guardrail_probability_matches_monte_carlo(self):
        for c in [(1, 100, 2, 99, 0.01), (8, 1494, 12, 1490, 0.005), (13, 2500, 30, 2483, 0.005)]:
            exact = stats.prob_diff_exceeds(*c)
            r = random.Random(5)
            n = 100000
            mc = sum(r.betavariate(c[2], c[3]) - r.betavariate(c[0], c[1]) > c[4] for _ in range(n)) / n
            self.assertAlmostEqual(exact, mc, delta=0.006)


class TestClassic(unittest.TestCase):
    def test_wilson_known_values(self):
        lo, hi = stats.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)
        lo, hi = stats.wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=3)

    def test_sample_size_known_values(self):
        self.assertEqual(stats.sample_size_two_prop(0.03, 0.5), 2515)
        self.assertEqual(stats.sample_size_two_prop(0.03, 0.3), 6452)
        # hand check, unpooled: (1.959964 + 0.841621)^2 * (0.09 + 0.1056) / 0.02^2 = 3838.1 -> 3839
        self.assertEqual(stats.sample_size_two_prop(0.10, 0.2), 3839)

    def test_srm(self):
        self.assertLess(stats.srm_pvalue(1000, 1200), 0.001)
        self.assertGreater(stats.srm_pvalue(1000, 1010), 0.5)


class TestSamplers(unittest.TestCase):
    def test_binomial_mean_variance_and_determinism(self):
        r = random.Random(3)
        xs = [stats.binomial(1000, 0.03, r) for _ in range(20000)]
        self.assertAlmostEqual(statistics.mean(xs), 30, delta=0.25)
        self.assertAlmostEqual(statistics.variance(xs), 1000 * 0.03 * 0.97, delta=1.5)
        a = [stats.binomial(50000, 0.2, random.Random(9)) for _ in range(3)]
        b = [stats.binomial(50000, 0.2, random.Random(9)) for _ in range(3)]
        self.assertEqual(a, b)
        self.assertEqual(stats.binomial(10, 0.0, r), 0)
        self.assertEqual(stats.binomial(10, 1.0, r), 10)

    def test_hypergeometric_without_replacement(self):
        r = random.Random(4)
        xs = [stats.hypergeometric(3000, 40, 1000, r) for _ in range(5000)]
        self.assertAlmostEqual(statistics.mean(xs), 40 * 1000 / 3000, delta=0.15)
        self.assertTrue(all(0 <= x <= 40 for x in xs))
        self.assertEqual(stats.hypergeometric(100, 100, 30, r), 30)   # cannot draw more successes than exist


class TestRule(unittest.TestCase):
    R = stats.DEFAULT_RULE

    def test_switch(self):
        d = stats.decide((60, 2000, 120, 2000), [("unsubscribe", 10, 2000, 10, 2000, 0.005)], 0.03, self.R, final=True)
        self.assertEqual(d["verdict"], "SWITCH")

    def test_stop_b_when_worse(self):
        d = stats.decide((120, 2000, 60, 2000), [], 0.03, self.R, final=False)
        self.assertEqual(d["verdict"], "STOP_B")

    def test_guardrail_harm_stops_b(self):
        d = stats.decide((60, 2000, 120, 2000), [("unsubscribe", 5, 2000, 60, 2000, 0.005)], 0.03, self.R, final=True)
        self.assertEqual(d["verdict"], "STOP_B")
        self.assertEqual(d["why"], "guardrail_harm")

    def test_guardrail_inconclusive_blocks_switch(self):
        d = stats.decide((60, 2000, 120, 2000), [("unsubscribe", 10, 2000, 22, 2000, 0.005)], 0.03, self.R, final=True)
        self.assertEqual(d["guards"][0]["state"], "inconclusive")
        self.assertEqual(d["verdict"], "NO_RELIABLE_DIFFERENCE")
        self.assertEqual(d["why"], "guardrail_inconclusive")

    def test_keep_running_and_no_difference(self):
        self.assertEqual(stats.decide((30, 1000, 33, 1000), [], 0.03, self.R, final=False)["verdict"], "KEEP_RUNNING")
        self.assertEqual(stats.decide((30, 1000, 33, 1000), [], 0.03, self.R, final=True)["verdict"], "NO_RELIABLE_DIFFERENCE")

    def test_blocked_without_integrity_or_lag(self):
        self.assertIsNone(stats.decide((60, 2000, 120, 2000), [], 0.03, self.R, True, integrity_ok=False)["verdict"])
        self.assertIsNone(stats.decide((60, 2000, 120, 2000), [], 0.03, self.R, True, lag_ok=False)["verdict"])

    def test_lazy_equals_full(self):
        r = random.Random(1)
        for _ in range(300):
            n = r.choice([200, 1000, 2500])
            prim = (stats.binomial(n, 0.03, r), n, stats.binomial(n, r.choice([0.03, 0.045]), r), n)
            g = [("unsubscribe", stats.binomial(n, 0.005, r), n, stats.binomial(n, r.choice([0.005, 0.012]), r), n, 0.005)]
            final = r.random() < 0.5
            self.assertEqual(stats.decide(prim, g, 0.03, self.R, final)["verdict"], stats.decide_lazy(prim, g, 0.03, self.R, final))

    def test_single_look_judge_is_symmetric(self):
        self.assertEqual(stats.judge_single_look(5, 25, 1000, 0.97), "B")
        self.assertEqual(stats.judge_single_look(25, 5, 1000, 0.97), "A")
        self.assertIsNone(stats.judge_single_look(1, 2, 100, 0.97))


if __name__ == "__main__":
    unittest.main()
