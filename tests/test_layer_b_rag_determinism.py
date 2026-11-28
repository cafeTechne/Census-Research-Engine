# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 275: Layer B offline RAG determinism, DOI dedupe, passage-vector isolation, and reranker tests."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.pdf_indexer import LocalPassageIndex
from layer_b_openscholar.rag import query_hybrid_rag
from layer_b_openscholar.vector_store import HashProjectionEmbedder, sync_all_vectors


class _StubReranker:
    model_id = "stub/determinism-ce"
    active_backend = "openscholar"

    def rerank(self, query, papers, top_k=10):
        out = sorted([dict(p) for p in papers], key=lambda x: str(x.get("paperId") or ""), reverse=True)
        for idx, it in enumerate(out):
            it["rerank_score"] = float(len(out) - idx)
            it["rerank_backend"] = "openscholar"
        return out[:top_k]


class TestLayerBRAGDeterminism(unittest.TestCase):
    def test_rag_sha256_is_byte_deterministic_and_isolates_passages_and_collapses_dois(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"

            LocalLiteratureIndex(db).ingest_papers(
                [
                    {"paperId": "W1", "title": "County BYM2 mortality", "abstract": "Spatial ICAR smoothing", "year": 2024, "doi": "10.1/dup"},
                    {"paperId": "PMC1", "title": "County BYM2 mortality (PMC)", "abstract": "Spatial ICAR", "year": 2024, "doi": "https://doi.org/10.1/DUP"},
                    {"paperId": "W2", "title": "Small area poverty estimation", "abstract": "Fay-Herriot BYM2", "year": 2025, "doi": "10.1/uniq2"},
                ],
                source="test",
            )
            pfile = Path(td) / "appendix.md"
            pfile.write_text("Full-text passage detailing BYM2 spatial ICAR scaling on island counties.", encoding="utf-8")
            LocalPassageIndex(pdb).index_file(pfile)

            emb = HashProjectionEmbedder(dim=64)
            sync_all_vectors(db_path=db, passages_db_path=pdb, vector_db_path=vdb, embedder=emb)

            r1 = query_hybrid_rag(
                "county BYM2 spatial ICAR", db_path=db, passages_db_path=pdb, vector_db_path=vdb,
                embedder=emb, second_stage_reranker=_StubReranker(), top_k_papers=5, top_k_passages=3,
            )
            r2 = query_hybrid_rag(
                "county BYM2 spatial ICAR", db_path=db, passages_db_path=pdb, vector_db_path=vdb,
                embedder=emb, second_stage_reranker=_StubReranker(), top_k_papers=5, top_k_passages=3,
            )
            self.assertEqual(r1["rag_sha256"], r2["rag_sha256"])
            lit = [c for c in r1["citations"] if c["kind"] == "literature"]
            self.assertEqual(len(lit), 2)  # W1 & PMC1 collapsed to 1 DOI + W2
            self.assertTrue(all(not str(c["paperId"]).startswith("psg:") for c in lit))
            self.assertIn("rerank2(stub/determinism-ce)", r1["backend"])


if __name__ == "__main__":
    unittest.main()
