# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 224 & 225 tests: Small-cell suppression Manski bounds & Layer B semantic passage RRF."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.suppression_audit import suppression_audit
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.pdf_indexer import LocalPassageIndex
from layer_b_openscholar.rag import query_hybrid_rag
from layer_b_openscholar.vector_store import HashProjectionEmbedder, sync_all_vectors


class TestR224SuppressionAudit(unittest.TestCase):
    def test_suppression_audit_computes_exact_manski_bounds_by_stratum(self):
        df = pd.DataFrame({
            "GEOID": ["A", "B", "C", "D"],
            "deaths": [100, "Suppressed", 40, np.nan],
            "population": [100_000, 10_000, 50_000, 10_000],
            "urbanicity": ["urban", "rural", "urban", "rural"],
        })
        rep = suppression_audit(df, "deaths", "population", stratum_col="urbanicity", suppression_cap=9)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["overall"]["n_suppressed"], 2)
        self.assertEqual(rep["overall"]["suppression_area_pct"], 50.0)
        self.assertEqual(rep["risk_flag"], "high_suppression_bias_risk")
        # Lower bound: 140 / 170,000 * 100k = 82.353; Upper bound: (140 + 18) / 170,000 * 100k = 92.941
        self.assertAlmostEqual(rep["overall"]["manski_rate_lower"], 82.353, places=2)
        self.assertAlmostEqual(rep["overall"]["manski_rate_upper"], 92.941, places=2)
        self.assertEqual(len(rep["by_stratum"]), 2)


class TestR225SemanticPassageRRF(unittest.TestCase):
    def test_paper_vector_search_excludes_passages_and_rag_fuses_passage_vectors(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "W1", "title": "County mortality BYM2", "abstract": "Spatial smoothing", "year": 2025}],
                source="test",
            )
            doc = Path(td) / "methods_note.md"
            doc.write_text("Small-area disease mapping with scaled ICAR and island counties.", encoding="utf-8")
            LocalPassageIndex(pdb).index_file(doc)

            emb = HashProjectionEmbedder(dim=64)
            sync_all_vectors(db_path=db, passages_db_path=pdb, vector_db_path=vdb, embedder=emb)

            rag = query_hybrid_rag(
                "scaled ICAR island counties disease mapping",
                db_path=db, passages_db_path=pdb, vector_db_path=vdb,
                embedder=emb, top_k_papers=3, top_k_passages=3,
            )
            lit_ids = [c["paperId"] for c in rag["citations"] if c["kind"] == "literature"]
            psg_hits = [c for c in rag["citations"] if c["kind"] == "passage"]
            self.assertTrue(all(not str(pid).startswith("psg:") for pid in lit_ids))
            self.assertGreaterEqual(len(psg_hits), 1)


if __name__ == "__main__":
    unittest.main()
