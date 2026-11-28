# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 264 & 265 tests: Veteran/senior service-need screen & disclosure-safe table formatter."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.disclosure_table import format_disclosure_safe_table
from census.veteran_senior_need import veteran_senior_need_screen


class TestR264VeteranSeniorNeed(unittest.TestCase):
    def test_ranks_high_need_veteran_senior_area_with_sdr(self):
        df = pd.DataFrame({
            "GEOID": ["VA_HIGH", "MID", "LOW"],
            "vpov": [0.18, 0.08, 0.03],
            "vdis": [0.42, 0.25, 0.14],
            "salone": [0.35, 0.22, 0.12],
            "noveh": [0.20, 0.07, 0.02],
        })
        rng = np.random.default_rng(264)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)
            for c in ("vpov", "vdis", "salone", "noveh")
        }
        rep = veteran_senior_need_screen(
            df, "GEOID", "vpov", "vdis", "salone", no_vehicle_pct_col="noveh", replicates=reps
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_outreach_areas"][0]["GEOID"], "VA_HIGH")


class TestR265DisclosureSafeTable(unittest.TestCase):
    def test_redacts_counts_1_to_9_applies_complementary_suppression_and_flags_high_cv(self):
        df = pd.DataFrame({
            "GEOID": ["A", "B", "C"],
            "deaths": [5, 14, 120],
            "rate": [12.0, 15.0, 18.0],
            "rate_se": [5.0, 1.0, 1.2],  # A has CV = 41.7% > 30%
        })
        rep = format_disclosure_safe_table(
            df,
            count_cols=["deaths"],
            estimate_se_pairs=[("rate", "rate_se")],
            suppression_cap=9,
            max_cv_pct=30.0,
            complementary_suppress=True,
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["redacted_small_cells"]["deaths"], 1)
        self.assertEqual(rep["complementary_redactions"]["deaths"], 1)
        self.assertEqual(rep["high_cv_flagged"]["rate"], 1)
        tab = rep["table"].set_index("GEOID")
        self.assertEqual(tab.loc["A", "deaths"], "Suppressed")
        self.assertEqual(tab.loc["B", "deaths"], "Suppressed")  # complementary suppression
        self.assertEqual(tab.loc["C", "deaths"], 120)
        self.assertTrue(str(tab.loc["A", "rate"]).endswith("*"))
        self.assertNotIn("| 5 |", rep["markdown"])


if __name__ == "__main__":
    unittest.main()
