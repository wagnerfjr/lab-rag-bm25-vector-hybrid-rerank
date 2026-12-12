"""Testes do src/evaluation/paired_stats.py.   python -m unittest tests.test_paired_stats -v"""
import itertools
import random
import unittest

from src.evaluation.paired_stats import bootstrap_ci, compare, components, holm, sign_flip_p


class SignFlip(unittest.TestCase):
    def test_zero_differences_give_p_one(self):
        rng = random.Random(1)
        self.assertEqual(sign_flip_p([0.0] * 50, 1000, rng), 1.0)
        r = compare([0.5] * 30, [0.5] * 30, 500, 500, rng)
        self.assertEqual((r["diff"], r["lo"], r["hi"], r["p"]), (0.0, 0.0, 0.0, 1.0))
        self.assertEqual(r["ties"], 30)

    def test_never_zero(self):
        # efeito enorme: nenhuma inversão chega ao observado -> p = 1/(B+1), nunca 0
        p = sign_flip_p([1.0] * 200, 999, random.Random(2))
        self.assertAlmostEqual(p, 1 / 1000)

    def test_matches_exact_enumeration(self):
        d = [0.3, -0.1, 0.25, 0.05, -0.2, 0.4, 0.15, 0.0, 0.1, -0.05]
        obs = abs(sum(d))
        exact = sum(abs(sum(s * x for s, x in zip(signs, d))) >= obs - 1e-12
                    for signs in itertools.product((1, -1), repeat=len(d))) / 2 ** len(d)
        mc = sign_flip_p(d, 40_000, random.Random(3))
        self.assertAlmostEqual(mc, exact, delta=0.01)

    def test_type_one_error_under_null(self):
        # dados simulados sob H0 (diferenças simétricas em torno de 0): taxa de rejeição a 5% ≈ 5%
        rng = random.Random(4)
        sims, rej = 400, 0
        for _ in range(sims):
            d = [rng.gauss(0, 0.15) for _ in range(60)]
            rej += sign_flip_p(d, 400, rng) <= 0.05
        self.assertTrue(0.02 <= rej / sims <= 0.09, rej / sims)

    def test_power_under_alternative(self):
        rng = random.Random(5)
        d = [rng.gauss(0.05, 0.13) for _ in range(250)]
        self.assertLess(sign_flip_p(d, 2000, rng), 0.01)

    def test_grouped_single_group_is_never_significant(self):
        # um grupo só: a única inversão possível é o sinal da soma -> p = 1
        self.assertEqual(sign_flip_p([0.2] * 40, 500, random.Random(6), groups=[0] * 40), 1.0)

    def test_grouped_singletons_equal_ungrouped(self):
        d = [0.1, -0.05, 0.2, 0.15, -0.1, 0.05]
        a = sign_flip_p(d, 3000, random.Random(7))
        b = sign_flip_p(d, 3000, random.Random(7), groups=list(range(len(d))))
        self.assertEqual(a, b)


class CI(unittest.TestCase):
    def test_ci_covers_true_mean(self):
        rng = random.Random(8)
        cover, sims = 0, 150
        for _ in range(sims):
            d = [rng.gauss(0.04, 0.15) for _ in range(120)]
            lo, hi = bootstrap_ci(d, 400, rng)
            cover += lo <= 0.04 <= hi
        self.assertTrue(0.88 <= cover / sims <= 0.99, cover / sims)

    def test_clustered_ci_is_wider_when_clusters_are_correlated(self):
        rng = random.Random(9)
        d, g = [], []
        for c in range(40):               # 40 grupos de 5 perguntas com efeito de grupo forte
            u = rng.gauss(0, 0.2)
            for _ in range(5):
                d.append(u + rng.gauss(0, 0.03))
                g.append(c)
        lo1, hi1 = bootstrap_ci(d, 2000, random.Random(10))
        lo2, hi2 = bootstrap_ci(d, 2000, random.Random(10), groups=g)
        self.assertGreater(hi2 - lo2, 1.5 * (hi1 - lo1))


class Holm(unittest.TestCase):
    def test_known_example(self):
        out = holm([0.01, 0.04, 0.03, 0.005])
        self.assertEqual([round(x, 6) for x in out], [0.03, 0.06, 0.06, 0.02])

    def test_monotone_and_capped(self):
        out = holm([0.5, 0.9, 0.001])
        self.assertEqual(out[2], 0.003)
        self.assertTrue(all(x <= 1 for x in out))


class Components(unittest.TestCase):
    def test_shared_documents_merge(self):
        g = components([["a"], ["b"], ["a", "c"], ["c", "d"], ["e"]])
        self.assertEqual(g[0], g[2])
        self.assertEqual(g[2], g[3])
        self.assertNotEqual(g[0], g[1])
        self.assertEqual(len(set(g)), 3)


if __name__ == "__main__":
    unittest.main()
