# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 244 & 245 tests: SNAP participation gap diagnostic & 2SFCA healthcare spatial accessibility."""
from __future__ import annotations

import unittest

import pandas as pd

from census.food_access_gap import snap_participation_gap
from census.spatial_access import two_step_floating_catchment


class TestR244SnapParticipationGap(unittest.TestCase):
    def test_identifies_under_enrolled_community_and_estimates_unreached_households(self):
        df = pd.DataFrame({
            "GEOID": ["UNDER", "MATCHED", "HIGH_UPTAKE"],
            "snap": [0.10, 0.20, 0.22],
            "snap_se": [0.01, 0.01, 0.01],
            "elig": [0.25, 0.20, 0.18],
            "elig_se": [0.01, 0.01, 0.01],
            "hh": [10_000, 10_000, 10_000],
        })
        rep = snap_participation_gap(
            df, "GEOID", "snap", "elig",
            snap_se_col="snap_se", eligible_se_col="elig_se", households_col="hh",
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["top_outreach_targets"][0]["GEOID"], "UNDER")
        self.assertAlmostEqual(rep["top_outreach_targets"][0]["under_enrollment_gap_pp"], 15.0, places=1)
        self.assertAlmostEqual(rep["top_outreach_targets"][0]["estimated_unreached_households"], 1500.0, places=0)
        self.assertGreater(rep["top_outreach_targets"][0]["p_under_enrolled"], 0.99)


class TestR245TwoStepFloatingCatchment(unittest.TestCase):
    def test_e2sfca_identifies_healthcare_desert_and_ranks_proximity(self):
        dem = pd.DataFrame({
            "GEOID": ["URBAN_NEAR", "SUBURB_MID", "REMOTE_DESERT"],
            "lat": [42.33, 42.50, 46.50],
            "lon": [-83.05, -83.10, -87.40],
            "population": [50_000, 30_000, 10_000],
        })
        sup = pd.DataFrame({
            "lat": [42.34],
            "lon": [-83.05],
            "providers": [100.0],
        })
        rep = two_step_floating_catchment(dem, sup, catchment_km=50.0, gaussian_decay=True)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["n_zero_access_deserts"], 1)
        self.assertEqual(rep["most_underserved"][0]["GEOID"], "REMOTE_DESERT")
        tab = rep["table"].set_index("GEOID")
        self.assertGreater(tab.loc["URBAN_NEAR", "accessibility_score"], tab.loc["SUBURB_MID", "accessibility_score"])
        self.assertEqual(tab.loc["REMOTE_DESERT", "accessibility_score"], 0.0)


if __name__ == "__main__":
    unittest.main()
