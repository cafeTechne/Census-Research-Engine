# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 258 & 259 tests: Uninsured outreach screen & two-window BYM2 hotspot persistence."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.hotspot_persistence import classify_hotspot_persistence
from census.insurance_gap import uninsured_outreach_screen


class TestR258UninsuredOutreach(unittest.TestCase):
    def test_uninsured_screen_ranks_by_benchmark_exceedance_and_sdr_ses(self):
        df = pd.DataFrame({
            "GEOID": ["HIGH_UNINS", "LOW_UNINS", "BORDER"],
            "unins": [0.22, 0.05, 0.11],
            "pop": [80_000, 120_000, 40_000],
        })
        rng = np.random.default_rng(258)
        reps = np.clip(df["unins"].to_numpy()[:, None] + rng.normal(0.0, 0.015, (3, 80)), 0.0, 1.0)
        rep = uninsured_outreach_screen(df, "GEOID", "unins", population_col="pop", replicates=reps, benchmark_pct=10.0)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_outreach_areas"][0]["GEOID"], "HIGH_UNINS")
        self.assertGreater(rep["top_outreach_areas"][0]["p_above_benchmark"], 0.99)
        self.assertAlmostEqual(rep["top_outreach_areas"][0]["estimated_uninsured_residents"], 17600.0, places=0)


class TestR259HotspotPersistence(unittest.TestCase):
    def test_classifies_all_four_trajectories(self):
        t0 = pd.DataFrame({
            "GEOID": ["PERSIST", "EMERGE", "IMPROVE", "STABLE"],
            "p_exceed": [0.92, 0.35, 0.88, 0.15],
            "relative_risk": [1.35, 1.05, 1.28, 0.85],
        })
        t1 = pd.DataFrame({
            "GEOID": ["PERSIST", "EMERGE", "IMPROVE", "STABLE"],
            "p_exceed": [0.95, 0.89, 0.40, 0.12],
            "relative_risk": [1.40, 1.32, 1.02, 0.82],
        })
        rep = classify_hotspot_persistence(t0, t1, prob_cutoff=0.80)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["trajectory_counts"], {
            "persistent_hotspot": 1, "emerging_hotspot": 1, "improving": 1, "stable_low": 1
        })
        self.assertEqual(rep["top_emerging_hotspots"][0]["GEOID"], "EMERGE")
        self.assertEqual(rep["top_persistent_hotspots"][0]["GEOID"], "PERSIST")


if __name__ == "__main__":
    unittest.main()
