# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 272 & 273 tests: Affordable housing deficit & HRSA health-workforce shortage screen."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.housing_gap import affordable_housing_deficit
from census.workforce_shortage import workforce_shortage_screen


class TestR272AffordableHousingDeficit(unittest.TestCase):
    def test_computes_units_per_100_deficit_and_sdr_ses(self):
        df = pd.DataFrame({
            "GEOID": ["TIGHT", "BALANCED"],
            "renters": [10_000.0, 5_000.0],
            "units": [3_500.0, 5_500.0],
        })
        rng = np.random.default_rng(272)
        reps = {
            "renters": np.maximum(df["renters"].to_numpy()[:, None] + rng.normal(0.0, 200.0, (2, 80)), 100.0),
            "units": np.maximum(df["units"].to_numpy()[:, None] + rng.normal(0.0, 150.0, (2, 80)), 100.0),
        }
        rep = affordable_housing_deficit(df, "GEOID", "renters", "units", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["most_severe_shortages"][0]["GEOID"], "TIGHT")
        self.assertAlmostEqual(rep["most_severe_shortages"][0]["affordable_units_per_100"], 35.0, places=1)
        self.assertAlmostEqual(rep["most_severe_shortages"][0]["unit_deficit"], 6500.0, places=0)


class TestR273WorkforceShortage(unittest.TestCase):
    def test_computes_exact_primary_care_fte_deficit_and_zero_provider_count(self):
        df = pd.DataFrame({
            "GEOID": ["NO_DOC", "SHORT", "ADEQUATE"],
            "pop": [14_000.0, 35_000.0, 35_000.0],
            "fte": [0.0, 4.0, 15.0],
        })
        rep = workforce_shortage_screen(df, "GEOID", "pop", "fte", discipline="primary_care")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["n_shortage_areas"], 2)
        self.assertEqual(rep["n_zero_provider_areas"], 1)
        # NO_DOC needs 4.0 FTE; SHORT needs 10 - 4 = 6.0 FTE -> total deficit = 10.0 FTE
        self.assertAlmostEqual(rep["total_fte_deficit"], 10.0, places=2)
        self.assertEqual(rep["top_shortage_areas"][0]["GEOID"], "SHORT")


if __name__ == "__main__":
    unittest.main()
