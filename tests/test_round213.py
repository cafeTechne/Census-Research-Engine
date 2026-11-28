# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 213 (N129 + 50-state BYM2 stress): offline tests for second-stage reranking hook in Layer B RAG."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.rag import query_hybrid_rag


class _ReverseScoreReranker:
    """Deterministic stub cross-encoder that reverses candidate order to verify 2nd-stage wiring."""

    model_id = "stub/cross-encoder-v1"
    active_backend = "openscholar"

    def rerank(self, query, papers, top_k=10):
        rev = list(reversed([dict(p) for p in papers]))
        for idx, item in enumerate(rev):
            item["rerank_score"] = float(len(rev) - idx)
            item["rerank_backend"] = "openscholar"
        return rev[:top_k]


class TestSecondStageRerankerHook(unittest.TestCase):
    def test_query_hybrid_rag_applies_second_stage_reranker(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            idx = LocalLiteratureIndex(db)
            idx.ingest_papers(
                [
                    {
                        "paperId": "P1",
                        "title": "County mortality spatial BYM2 small area estimation",
                        "abstract": "BYM2 spatial autocorrelation model for county mortality rates.",
                        "year": 2023,
                        "doi": "10.1000/p1",
                    },
                    {
                        "paperId": "P2",
                        "title": "Small area estimation mortality county spatial models",
                        "abstract": "Empirical Bayes and ICAR spatial smoothing for mortality.",
                        "year": 2024,
                        "doi": "10.1000/p2",
                    },
                    {
                        "paperId": "P3",
                        "title": "County spatial autocorrelation in mortality mapping",
                        "abstract": "Multi-component graphs for island counties in spatial epidemiology.",
                        "year": 2025,
                        "doi": "10.1000/p3",
                    },
                ],
                source="test",
            )
            base = query_hybrid_rag(
                "county mortality spatial BYM2",
                db_path=db,
                passages_db_path=pdb,
                vector_db_path=vdb,
                top_k_papers=3,
                vector_model="none",
            )
            reranked = query_hybrid_rag(
                "county mortality spatial BYM2",
                db_path=db,
                passages_db_path=pdb,
                vector_db_path=vdb,
                top_k_papers=3,
                vector_model="none",
                second_stage_reranker=_ReverseScoreReranker(),
                second_stage_top_n=3,
            )
            base_ids = [c["paperId"] for c in base["citations"] if c["kind"] == "literature"]
            rr_ids = [c["paperId"] for c in reranked["citations"] if c["kind"] == "literature"]
            self.assertEqual(len(base_ids), 3)
            self.assertEqual(rr_ids, list(reversed(base_ids)))
            self.assertIn("rerank2(stub/cross-encoder-v1)", reranked["backend"])


if __name__ == "__main__":
    unittest.main()
