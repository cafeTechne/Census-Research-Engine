# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 232 & 233 tests: Multiplicity/FDR controller & Layer B citation-hubs CLI/MCP parity."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from census.multiplicity import adjust_multiplicity
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import citation_hubs, list_tool_names


class TestR232MultiplicityController(unittest.TestCase):
    def test_bh_by_and_holm_ordering_and_monotonicity(self):
        pvals = [0.001, 0.012, 0.04, 0.08, 0.35, 0.72]
        labels = [f"cause_{i}" for i in range(1, 7)]
        bh = adjust_multiplicity(pvals, labels=labels, method="bh", alpha=0.10)
        by = adjust_multiplicity(pvals, labels=labels, method="by", alpha=0.10)
        hl = adjust_multiplicity(pvals, labels=labels, method="holm", alpha=0.10)

        self.assertTrue(bh["ok"] and by["ok"] and hl["ok"])
        # BY is strictly more conservative than BH (q_by >= q_bh)
        self.assertTrue((by["table"]["q_value"] >= bh["table"]["q_value"] - 1e-9).all())
        # Holm is strictly more conservative than BH
        self.assertTrue((hl["table"]["q_value"] >= bh["table"]["q_value"] - 1e-9).all())
        self.assertIn("cause_1", bh["significant_labels"])
        self.assertIn("cause_1", by["significant_labels"])
        self.assertIn("cause_1", hl["significant_labels"])
        self.assertNotIn("cause_6", bh["significant_labels"])


class TestR233LayerBCitationHubsMCP(unittest.TestCase):
    def test_citation_hubs_registered_in_layer_b_mcp(self):
        self.assertIn("citation_hubs", list_tool_names())
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "H1", "title": "Foundational SAE", "year": 2018, "doi": "10.1/h1", "citationCount": 500}],
                source="miner:sae:p1",
            )
            rep = citation_hubs(db_path=str(db), top_k_seminal=3)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["seminal"][0]["paperId"], "H1")


if __name__ == "__main__":
    unittest.main()
