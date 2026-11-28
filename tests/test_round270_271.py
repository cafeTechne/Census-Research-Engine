# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 270 & 271 tests: Spatial vintage alignment checker & Layer B landscape_matrix MCP/CLI."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from census.vintage_checker import check_vintage_alignment
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import landscape_matrix, list_tool_names


class TestR270VintageChecker(unittest.TestCase):
    def test_detects_ct_vintage_mismatch_and_historical_county_rename(self):
        wonder_2020 = pd.DataFrame({"GEOID": ["26163", "09001", "46113"]})
        acs_2024 = pd.DataFrame({"GEOID": ["26163", "09110", "46102"]})
        rep = check_vintage_alignment(wonder_2020, acs_2024)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["overlap_count"], 1)
        self.assertTrue(rep["ct_vintage_mismatch"])
        self.assertEqual(len(rep["known_historical_transitions"]), 1)
        self.assertEqual(rep["known_historical_transitions"][0]["old_fips"], "46113")
        self.assertGreaterEqual(len(rep["recommendations"]), 2)


class TestR271LandscapeMatrixMCP(unittest.TestCase):
    def test_landscape_matrix_registered_in_layer_b_mcp(self):
        self.assertIn("landscape_matrix", list_tool_names())
        self.assertGreaterEqual(len(list_tool_names()), 26)
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "L1", "title": "Small area poverty mapping", "year": 2024, "doi": "10.1/l1"}],
                source="test",
            )
            rep = landscape_matrix(
                ["small area poverty mapping"],
                db_path=str(db), passages_db_path=str(Path(td) / "p.sqlite"), vector_db_path=str(Path(td) / "v.sqlite"),
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["n_queries"], 1)


if __name__ == "__main__":
    unittest.main()
