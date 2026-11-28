# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 253 & 254 tests: Childcare burden screen & multi-period inequality convergence tracker."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.childcare_burden import childcare_burden_screen
from census.inequality_trends import inequality_convergence_test


class TestR253ChildcareBurden(unittest.TestCase):
    def test_childcare_burden_ranks_high_need_family_areas_with_sdr(self):
        df = pd.DataFrame({
            "GEOID": ["FAM_NEED", "MID", "LOW"],
            "u5": [0.10, 0.06, 0.04],
            "sp": [0.45, 0.22, 0.10],
            "cpov": [0.38, 0.14, 0.05],
            "cb": [0.48, 0.25, 0.12],
        })
        rng = np.random.default_rng(253)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)
            for c in ("u5", "sp", "cpov", "cb")
        }
        rep = childcare_burden_screen(df, "GEOID", "u5", "sp", "cpov", cost_burden_pct_col="cb", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_priority_areas"][0]["GEOID"], "FAM_NEED")


class TestR254InequalityConvergence(unittest.TestCase):
    def test_detects_clear_divergence_when_high_baseline_areas_worsen_faster(self):
        rng = np.random.default_rng(254)
        n = 30
        y0 = np.linspace(5.0, 25.0, n)
        # Diverging: higher baseline areas increase even more
        y1 = y0 + 0.30 * (y0 - 5.0) + rng.normal(0.0, 0.5, n)
        df = pd.DataFrame({"GEOID": [f"A{i:02d}" for i in range(n)], "y0": y0, "y1": y1})

        rep = inequality_convergence_test(df, "GEOID", "y0", "y1")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["sigma_convergence"]["verdict"], "sigma_diverging")
        self.assertEqual(rep["beta_convergence"]["verdict"], "beta_diverging")
        self.assertGreater(rep["beta_convergence"]["beta_slope"], 0.2)


if __name__ == "__main__":
    unittest.main()
