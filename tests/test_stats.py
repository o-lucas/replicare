from __future__ import annotations

import unittest

from api.stats import beta_cdf, beta_interval, beta_moments, beta_ppf


class BetaStatsTest(unittest.TestCase):
    def test_uniform_interval_is_symmetric(self):
        low, high = beta_interval(1.0, 1.0)
        self.assertAlmostEqual(low, 0.025, places=4)
        self.assertAlmostEqual(high, 0.975, places=4)

    def test_ppf_is_inverse_of_cdf(self):
        for probability in (0.05, 0.25, 0.50, 0.75, 0.95):
            quantile = beta_ppf(probability, 3.0, 7.0)
            self.assertGreater(quantile, 0.0)
            self.assertLess(quantile, 1.0)
            self.assertAlmostEqual(beta_cdf(quantile, 3.0, 7.0), probability, places=5)

    def test_cdf_is_monotonic(self):
        values = [beta_cdf(x, 3.0, 7.0) for x in (0.0, 0.1, 0.3, 0.5, 0.9, 1.0)]
        self.assertEqual(values, sorted(values))
        self.assertEqual(values[0], 0.0)
        self.assertEqual(values[-1], 1.0)

    def test_moments_match_uniform_distribution(self):
        mean, variance = beta_moments(1.0, 1.0)
        self.assertAlmostEqual(mean, 0.5)
        self.assertAlmostEqual(variance, 1.0 / 12.0)

    def test_invalid_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            beta_cdf(0.5, 0.0, 1.0)
        with self.assertRaises(ValueError):
            beta_cdf(0.5, 1.0, -1.0)


if __name__ == "__main__":
    unittest.main()
