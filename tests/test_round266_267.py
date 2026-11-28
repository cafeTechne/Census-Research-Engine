# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 266 & 267 tests: Layer B research landscape matrix & Atkinson/Gini spatial equity."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from census.atkinson_equity import atkinson_gini_equity
from layer_b_openscholar.landscape_matrix import build_landscape_matrix
from layer_b_openscholar.local_index import LocalLiteratureIndex


class TestR266LandscapeMatrix(unittest.TestCase):
    def test_landscape_matrix_flags_sparse_gap_vs_covered_query(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [
                    {"paperId": f"M{i}", "title": f"County mortality BYM2 study {i}", "abstract": "Spatial smoothing", "year": 2024, "doi": f"10.1/m{i}"}
                    for i in range(4)
                ],
                source="test",
            )
            rep = build_landscape_matrix(
                ["county mortality BYM2", "unstudied antarctic glacier economics"],
                db_path=db, passages_db_path=pdb, vector_db_path=vdb, vector_model="none",
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["n_queries"], 2)
            self.assertIn("unstudied antarctic glacier economics", rep["sparse_gap_queries"])
            self.assertNotIn("county mortality BYM2", rep["sparse_gap_queries"])


class TestR267AtkinsonGiniEquity(unittest.TestCase):
    def test_atkinson_increases_with_aversion_epsilon_and_computes_sdr_cis(self):
        incomes = np.array([28_000, 42_000, 58_000, 85_000, 140_000], dtype=float)
        pops = np.array([50_000, 100_000, 120_000, 90_000, 40_000], dtype=float)
        rng = np.random.default_rng(267)
        reps = np.maximum(incomes[:, None] + rng.normal(0.0, 2000.0, (5, 80)), 1000.0)

        rep = atkinson_gini_equity(incomes, weights=pops, epsilons=(0.5, 1.0, 2.0), replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertGreater(rep["weighted_gini"], 0.15)
        self.assertLess(rep["atkinson"]["eps_0.5"], rep["atkinson"]["eps_1"])
        self.assertLess(rep["atkinson"]["eps_1"], rep["atkinson"]["eps_2"])
        self.assertIsNotNone(rep["weighted_gini_ci"])


if __name__ == "__main__":
    unittest.main()
