# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 248 & 249 tests: Heat-vulnerability index & disability/caregiver support gap screen."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.climate_vulnerability import heat_vulnerability_index
from census.disability_access import disability_support_screen


class TestR248HeatVulnerability(unittest.TestCase):
    def test_heat_vulnerability_index_ranks_high_risk_area_and_propagates_sdr_ses(self):
        df = pd.DataFrame({
            "GEOID": ["HEAT_RISK", "MOD", "LOW"],
            "eld": [0.30, 0.16, 0.10],
            "pov": [0.32, 0.14, 0.06],
            "old_h": [0.75, 0.45, 0.20],
            "no_veh": [0.28, 0.09, 0.03],
        })
        rng = np.random.default_rng(248)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)
            for c in ("eld", "pov", "old_h", "no_veh")
        }
        rep = heat_vulnerability_index(df, "GEOID", "eld", "pov", "old_h", "no_veh", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_priority_areas"][0]["GEOID"], "HEAT_RISK")
        self.assertGreater(rep["table"]["score_se"].iloc[0], 0.0)


class TestR249DisabilitySupportScreen(unittest.TestCase):
    def test_disability_support_screen_ranks_compounding_barriers_and_flags_cv(self):
        df = pd.DataFrame({
            "GEOID": ["HIGH_NEED", "LOW_NEED", "NOISY"],
            "dis": [0.24, 0.08, 0.10],
            "dis_se": [0.02, 0.01, 0.05],
            "pov": [0.26, 0.07, 0.12],
            "no_veh": [0.18, 0.03, 0.05],
            "no_bb": [0.25, 0.05, 0.08],
        })
        rep = disability_support_screen(
            df, "GEOID", "dis", "pov",
            no_vehicle_pct_col="no_veh", no_broadband_pct_col="no_bb", disability_se_col="dis_se",
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["top_support_areas"][0]["GEOID"], "HIGH_NEED")
        self.assertEqual(rep["n_high_cv_flagged"], 1)


if __name__ == "__main__":
    unittest.main()
