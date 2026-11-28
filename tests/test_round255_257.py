# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 255 & 257 tests: Language access (LEP) screen & asset-based community resilience balance sheet."""
from __future__ import annotations

import unittest

import pandas as pd

from census.community_resilience import community_resilience_balance_sheet
from census.language_access import language_access_screen


class TestR255LanguageAccess(unittest.TestCase):
    def test_language_access_identifies_safe_harbor_and_primary_language_group(self):
        df = pd.DataFrame({
            "GEOID": ["TR1", "TR2", "TR3"],
            "lep": [0.18, 0.07, 0.02],
            "lep_se": [0.02, 0.03, 0.01],
            "hh": [5000, 4000, 6000],
            "spanish": [0.14, 0.02, 0.01],
            "asian_pacific": [0.03, 0.05, 0.01],
        })
        rep = language_access_screen(
            df, "GEOID", "lep",
            lep_se_col="lep_se", households_col="hh",
            language_group_cols=["spanish", "asian_pacific"],
            threshold_pct=5.0,
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["n_exceeding_threshold"], 2)
        self.assertEqual(rep["top_translation_priority"][0]["GEOID"], "TR1")
        self.assertEqual(rep["top_translation_priority"][0]["primary_language_group"], "spanish")
        self.assertEqual(rep["top_translation_priority"][1]["primary_language_group"], "asian_pacific")


class TestR257CommunityResilience(unittest.TestCase):
    def test_resilience_balance_sheet_classifies_four_quadrants(self):
        df = pd.DataFrame({
            "GEOID": ["RESILIENT", "BUFFERED", "WATCH", "ACUTE"],
            "insured": [0.96, 0.94, 0.80, 0.72],
            "broadband": [0.92, 0.88, 0.70, 0.60],
            "poverty": [0.05, 0.25, 0.08, 0.34],
            "burden": [0.18, 0.42, 0.20, 0.52],
        })
        rep = community_resilience_balance_sheet(
            df, "GEOID",
            asset_cols=["insured", "broadband"],
            vulnerability_cols=["poverty", "burden"],
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["quadrant_counts"]["low_asset_high_vuln"], 1)
        self.assertEqual(rep["acute_priority_areas"][0]["GEOID"], "ACUTE")


if __name__ == "__main__":
    unittest.main()
