# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 236 tests: Counterfactual excess-mortality & population-attributable deaths estimator."""
from __future__ import annotations

import unittest

import pandas as pd

from census.excess_mortality import excess_mortality_counterfactual


class TestR236ExcessMortality(unittest.TestCase):
    def test_excess_mortality_exact_arithmetic_and_paf_ci(self):
        # Reference Q1 rate = 500 / 100,000 = 0.005; Q2 rate = 1000 / 100,000 = 0.010
        # Total deaths = 1500, Expected at Q1 = 200,000 * 0.005 = 1000 -> Excess = 500, PAF = 33.33%
        df = pd.DataFrame({
            "stratum": ["Q1", "Q2"],
            "deaths": [500.0, 1000.0],
            "pop": [100_000.0, 100_000.0],
        })
        rep = excess_mortality_counterfactual(df, "deaths", "pop", stratum_col="stratum", reference_stratum="Q1")
        self.assertTrue(rep["ok"])
        self.assertAlmostEqual(rep["excess_deaths"], 500.0, places=2)
        self.assertAlmostEqual(rep["attributable_fraction_pct"], 33.33, places=1)
        self.assertGreater(rep["excess_deaths_ci"][0], 400.0)
        self.assertLess(rep["excess_deaths_ci"][1], 600.0)


if __name__ == "__main__":
    unittest.main()
