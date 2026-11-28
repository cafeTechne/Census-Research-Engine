# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 268 & 269 tests: Syndemic co-occurrence screen & youth opportunity index."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.syndemic_screen import syndemic_cooccurrence_screen
from census.youth_opportunity import youth_opportunity_index


class TestR268SyndemicScreen(unittest.TestCase):
    def test_detects_correlated_syndemic_outcomes_and_full_overlap_areas(self):
        rng = np.random.default_rng(268)
        n = 25
        latent = np.linspace(0.0, 3.0, n)
        df = pd.DataFrame({
            "GEOID": [f"S{i:02d}" for i in range(n)],
            "overdose": latent + rng.normal(0.0, 0.2, n),
            "suicide": latent + rng.normal(0.0, 0.25, n),
            "alcohol": latent + rng.normal(0.0, 0.25, n),
        })
        rep = syndemic_cooccurrence_screen(df, "GEOID", ["overdose", "suicide", "alcohol"], top_percentile=75.0)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["n_significant_pairs_by"], 3)
        self.assertGreaterEqual(rep["n_full_syndemic_areas"], 4)


class TestR269YouthOpportunity(unittest.TestCase):
    def test_youth_opportunity_ranks_highest_deficit_area_lowest_with_sdr(self):
        df = pd.DataFrame({
            "GEOID": ["LOW_OPP", "MID", "HIGH_OPP"],
            "cpov": [0.42, 0.16, 0.05],
            "disc": [0.18, 0.07, 0.02],
            "nobb": [0.30, 0.12, 0.04],
            "nohs": [0.26, 0.10, 0.03],
        })
        rng = np.random.default_rng(269)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)
            for c in ("cpov", "disc", "nobb", "nohs")
        }
        rep = youth_opportunity_index(
            df, "GEOID", "cpov", "disc", "nobb", less_than_hs_pct_col="nohs", replicates=reps
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["lowest_opportunity_areas"][0]["GEOID"], "LOW_OPP")


if __name__ == "__main__":
    unittest.main()
