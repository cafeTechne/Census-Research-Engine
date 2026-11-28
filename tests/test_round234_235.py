# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 234 & 235 tests: Rural-urban effect modification & FGT poverty depth/severity indices."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.poverty_severity import fgt_poverty_severity
from census.urban_rural_gradient import urban_rural_effect_modification


class TestR234UrbanRuralGradient(unittest.TestCase):
    def test_detects_rural_vs_urban_slope_divergence(self):
        rng = np.random.default_rng(234)
        n_each = 25
        pov_u = rng.uniform(5.0, 25.0, n_each)
        pov_r = rng.uniform(5.0, 25.0, n_each)
        pop_u = rng.uniform(100_000, 300_000, n_each)
        pop_r = rng.uniform(20_000, 60_000, n_each)
        # Urban: weak positive slope (+0.05 per 10pp); Rural: strong positive slope (+0.45 per 10pp)
        y_u = rng.poisson(pop_u * 0.005 * np.exp(0.05 * (pov_u / 10.0)))
        y_r = rng.poisson(pop_r * 0.005 * np.exp(0.45 * (pov_r / 10.0)))
        df = pd.DataFrame({
            "deaths": np.concatenate([y_u, y_r]),
            "pop": np.concatenate([pop_u, pop_r]),
            "pov": np.concatenate([pov_u, pov_r]),
            "is_rural": np.concatenate([np.zeros(n_each), np.ones(n_each)]),
        })
        rep = urban_rural_effect_modification(df, "deaths", "pop", "pov", "is_rural", exposure_scale=10.0)
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["heterogeneity_detected"])
        self.assertGreater(rep["rural_rr"]["rr"], rep["urban_rr"]["rr"])
        self.assertGreater(rep["ratio_of_rrs_rural_vs_urban"]["rr"], 1.2)


class TestR235FGTPovertySeverity(unittest.TestCase):
    def test_fgt_distinguishes_deep_poverty_with_identical_headcount_and_sdr_ses(self):
        # Both counties have exact 20% headcount poverty (P0 = 0.20), but County A has 80% deep poverty (<0.50 FPL)
        df = pd.DataFrame({
            "GEOID": ["A", "B"],
            "tot": [10000.0, 10000.0],
            "u50": [1600.0, 400.0],
            "u99": [400.0, 1600.0],
        })
        rng = np.random.default_rng(235)
        reps = {
            "tot": np.full((2, 80), 10000.0),
            "u50": np.maximum(df["u50"].to_numpy()[:, None] + rng.normal(0.0, 50.0, (2, 80)), 0.0),
            "u99": np.maximum(df["u99"].to_numpy()[:, None] + rng.normal(0.0, 50.0, (2, 80)), 0.0),
        }
        rep = fgt_poverty_severity(df, "GEOID", "tot", "u50", "u99", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        tab = rep["table"]
        self.assertAlmostEqual(tab.loc[0, "fgt_p0_headcount"], tab.loc[1, "fgt_p0_headcount"], places=5)
        self.assertGreater(tab.loc[0, "fgt_p1_depth"], tab.loc[1, "fgt_p1_depth"])
        self.assertGreater(tab.loc[0, "fgt_p2_severity"], tab.loc[1, "fgt_p2_severity"])
        self.assertGreater(tab.loc[0, "fgt_p1_se"], 0.0)


if __name__ == "__main__":
    unittest.main()
