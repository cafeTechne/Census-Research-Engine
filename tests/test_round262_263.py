# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 262 & 263 tests: League-table rank intervals & CalEnviroScreen-style EJ cumulative burden."""
from __future__ import annotations

import unittest

import pandas as pd

from census.cumulative_burden import ej_cumulative_burden_index
from census.rank_intervals import league_table_rank_intervals


class TestR262RankIntervals(unittest.TestCase):
    def test_rank_intervals_separate_clear_leader_from_noisy_middle(self):
        df = pd.DataFrame({
            "GEOID": ["CLEAR_1", "MID_A", "MID_B", "CLEAR_LAST"],
            "val": [50.0, 20.0, 19.0, 2.0],
            "se": [1.0, 6.0, 6.0, 0.5],
        })
        rep = league_table_rank_intervals(df, "GEOID", "val", "se", top_k=2, n_draws=2000)
        self.assertTrue(rep["ok"])
        tab = rep["table"].set_index("GEOID")
        self.assertEqual(tab.loc["CLEAR_1", "point_rank"], 1)
        self.assertEqual(tab.loc["CLEAR_1", "rank_ci_lower"], 1.0)
        self.assertEqual(tab.loc["CLEAR_1", "rank_ci_upper"], 1.0)
        self.assertGreater(tab.loc["MID_A", "rank_ci_width"], 0.0)


class TestR263CumulativeBurden(unittest.TestCase):
    def test_multiplicative_index_prioritizes_dual_exposure_and_sensitivity(self):
        df = pd.DataFrame({
            "GEOID": ["DUAL_HIGH", "EXP_ONLY", "SENS_ONLY", "LOW_BOTH"],
            "pm25": [15.0, 14.5, 6.0, 5.5],
            "heat": [95.0, 92.0, 70.0, 68.0],
            "poverty": [32.0, 5.0, 30.0, 4.0],
            "asthma": [14.0, 6.0, 13.5, 5.5],
        })
        rep = ej_cumulative_burden_index(
            df, "GEOID",
            exposure_cols=["pm25", "heat"],
            sensitivity_cols=["poverty", "asthma"],
            top_percentile_cutoff=75.0,
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["top_cumulative_burden"][0]["GEOID"], "DUAL_HIGH")
        self.assertEqual(rep["n_designated_ej_priority"], 1)


if __name__ == "__main__":
    unittest.main()
