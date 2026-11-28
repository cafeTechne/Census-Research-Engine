# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 250 & 251 tests: Layer B evidence_synthesis MCP/CLI & education equity diagnostic."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.education_equity import education_equity_diagnostic
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import evidence_synthesis, list_tool_names


class TestR250EvidenceSynthesisMCP(unittest.TestCase):
    def test_evidence_synthesis_registered_and_runs_offline(self):
        self.assertIn("evidence_synthesis", list_tool_names())
        self.assertGreaterEqual(len(list_tool_names()), 24)
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [
                    {
                        "paperId": "E1",
                        "title": "County-level poverty and mortality",
                        "abstract": "Ecologic county-level analysis showed elevated risk.",
                        "year": 2023,
                    },
                    {
                        "paperId": "E2",
                        "title": "Individual-level PUMS poverty mortality",
                        "abstract": "Longitudinal microdata showed null association after adjusting.",
                        "year": 2024,
                    },
                ],
                source="test",
            )
            rep = evidence_synthesis("poverty mortality", db_path=str(db), passages_db_path=str(pdb))
            self.assertTrue(rep["ok"])
            self.assertTrue(rep["tension_detected"])


class TestR251EducationEquity(unittest.TestCase):
    def test_education_equity_computes_theil_gap_and_sdr_ci(self):
        df = pd.DataFrame({
            "GEOID": ["LOW_ED", "MID_ED", "HIGH_ED"],
            "ba": [0.12, 0.30, 0.62],
            "nohs": [0.24, 0.11, 0.04],
            "pop": [50_000, 100_000, 80_000],
        })
        rng = np.random.default_rng(251)
        reps = {"ba": np.clip(df["ba"].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)}
        rep = education_equity_diagnostic(df, "GEOID", "ba", "nohs", adult_pop_col="pop", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertGreater(rep["theil_bachelors"], 0.0)
        self.assertIsNotNone(rep["theil_bachelors_ci"])
        self.assertEqual(rep["highest_deficit_areas"][0]["GEOID"], "LOW_ED")


if __name__ == "__main__":
    unittest.main()
