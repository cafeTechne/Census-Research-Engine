# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 228 & 229 tests: Bivariate EJ dual-burden screen & Layer B citation hub detector."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from census.ej_screen import bivariate_ej_screen
from layer_b_openscholar.citation_hubs import detect_citation_hubs
from layer_b_openscholar.local_index import LocalLiteratureIndex


class TestR228BivariateEJScreen(unittest.TestCase):
    def test_bivariate_ej_screen_independent_and_correlated_errors(self):
        df = pd.DataFrame({
            "GEOID": ["A", "B", "C", "D"],
            "poverty": [0.35, 0.30, 0.12, 0.08],
            "poverty_se": [0.02, 0.12, 0.01, 0.01],
            "pm25": [14.0, 13.5, 13.8, 7.0],
            "pm25_se": [0.5, 0.5, 0.5, 0.5],
        })
        ind = bivariate_ej_screen(
            df, "GEOID", "poverty", "pm25",
            x_se_col="poverty_se", y_se_col="pm25_se",
            x_threshold=0.20, y_threshold=11.0, error_corr=0.0,
        )
        self.assertTrue(ind["ok"])
        self.assertEqual(ind["top_dual_burden"][0]["GEOID"], "A")
        self.assertGreater(ind["top_dual_burden"][0]["p_joint_exceed"], 0.99)
        self.assertEqual(ind["n_high_cv_flagged"], 1)  # B has poverty CV = 40%

        corr = bivariate_ej_screen(
            df, "GEOID", "poverty", "pm25",
            x_se_col="poverty_se", y_se_col="pm25_se",
            x_threshold=0.20, y_threshold=11.0, error_corr=0.5,
        )
        self.assertTrue(corr["ok"])
        self.assertEqual(corr["top_dual_burden"][0]["GEOID"], "A")


class TestR229CitationHubs(unittest.TestCase):
    def test_detect_citation_hubs_ranks_seminal_and_rising_papers(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [
                    {"paperId": "P1", "title": "Classic BYM2 Paper", "year": 2016, "doi": "10.1/c1", "citationCount": 1200},
                    {"paperId": "P2", "title": "Recent Spatial Health Equity", "year": 2025, "doi": "10.1/r1", "citationCount": 45},
                    {"paperId": "P3", "title": "Older Small Note", "year": 2012, "doi": "", "citationCount": 5},
                ],
                source="miner:spatial_bym2:p1",
            )
            rep = detect_citation_hubs(db_path=db, top_k_seminal=2, top_k_rising=2, recent_cutoff_year=2023)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["seminal"][0]["paperId"], "P1")
            self.assertEqual(rep["rising"][0]["paperId"], "P2")
            self.assertEqual(rep["by_topic_top"][0]["topic"], "spatial_bym2")


if __name__ == "__main__":
    unittest.main()
