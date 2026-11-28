# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 260 & 261 tests: Layer B corpus_digest MCP/CLI & transit equity screen."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.transit_equity import transit_equity_screen
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import corpus_digest, list_tool_names


class TestR260CorpusDigestMCP(unittest.TestCase):
    def test_corpus_digest_registered_in_layer_b_mcp(self):
        self.assertIn("corpus_digest", list_tool_names())
        self.assertGreaterEqual(len(list_tool_names()), 25)
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "C1", "title": "Transit Equity Study", "year": 2025, "doi": "10.1/t1"}],
                source="test",
            )
            rep = corpus_digest(db_path=str(db), passages_db_path=str(Path(td) / "p.sqlite"), vector_db_path=str(Path(td) / "v.sqlite"))
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["paper_count"], 1)


class TestR261TransitEquity(unittest.TestCase):
    def test_transit_equity_ranks_transit_burdened_community_with_sdr(self):
        df = pd.DataFrame({
            "GEOID": ["TRANSIT_NEED", "SUBURB", "LOW"],
            "lc60": [0.28, 0.12, 0.04],
            "noveh": [0.35, 0.06, 0.02],
            "pov": [0.26, 0.09, 0.05],
        })
        rng = np.random.default_rng(261)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.02, (3, 80)), 0.0, 1.0)
            for c in ("lc60", "noveh", "pov")
        }
        rep = transit_equity_screen(df, "GEOID", "lc60", "noveh", poverty_pct_col="pov", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_transit_need_areas"][0]["GEOID"], "TRANSIT_NEED")


if __name__ == "__main__":
    unittest.main()
