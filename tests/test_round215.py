# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 215: Offline unit tests for persistent Layer B neural worker client & bridge integration."""
from __future__ import annotations

import unittest

import numpy as np

from layer_b_openscholar.neural_bridge import SubprocessCrossEncoderReranker, SubprocessNeuralEmbedder
from layer_b_openscholar.neural_worker import NeuralWorkerClient, _handle_request


class TestNeuralWorkerProtocolAndClient(unittest.TestCase):
    def test_ping_and_shutdown_handlers(self):
        p = _handle_request({"op": "ping"}, {"m1": object()}, {"r1": object()})
        self.assertTrue(p["ok"])
        self.assertEqual(p["loaded_embedders"], ["m1"])
        self.assertEqual(p["loaded_rerankers"], ["r1"])

        s = _handle_request({"op": "shutdown"}, {}, {})
        self.assertTrue(s["ok"])
        self.assertTrue(s["shutting_down"])

        bad = _handle_request({"op": "unknown_op"}, {}, {})
        self.assertFalse(bad["ok"])

    def test_embedder_and_reranker_use_worker_client_transport(self):
        calls = []

        def _fake_transport(payload):
            calls.append(payload["op"])
            if payload["op"] == "ping":
                return {"ok": True}
            if payload["op"] == "embed":
                return {"ok": True, "vectors": [[0.5, 0.5, 0.5, 0.5] for _ in payload["texts"]]}
            if payload["op"] == "rerank":
                return {"ok": True, "scores": [1.0 + i for i in range(len(payload["docs"]))]}
            return {"ok": False, "error": "bad"}

        client = NeuralWorkerClient("/fake/py", "/fake/hf", transport=_fake_transport)
        emb = SubprocessNeuralEmbedder(model_name="BAAI/bge-small-en-v1.5", worker_client=client)
        vecs = emb.embed(["hello world"])
        self.assertEqual(vecs.shape, (1, 4))
        self.assertTrue(np.allclose(vecs[0], 0.5))

        rr = SubprocessCrossEncoderReranker(model_id="BAAI/bge-reranker-base", worker_client=client)
        ranked = rr.rerank(
            "mortality",
            [
                {"paperId": "P1", "title": "First", "abstract": "A"},
                {"paperId": "P2", "title": "Second", "abstract": "B"},
            ],
            top_k=2,
        )
        self.assertEqual([r["paperId"] for r in ranked], ["P2", "P1"])
        self.assertIn("embed", calls)
        self.assertIn("rerank", calls)


class TestDOIAwareDeduplication(unittest.TestCase):
    def test_dedupe_and_rag_collapse_cross_source_doi_duplicates(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from layer_b_openscholar.local_index import LocalLiteratureIndex
        from layer_b_openscholar.maintenance import dedupe_title_duplicates, normalize_doi
        from layer_b_openscholar.rag import query_hybrid_rag

        self.assertEqual(normalize_doi("https://doi.org/10.1080/ABC.123 "), "10.1080/abc.123")
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            idx = LocalLiteratureIndex(db)
            idx.ingest_papers(
                [
                    {
                        "paperId": "W1",
                        "title": "Spatial analysis of lung cancer mortality in Kansas",
                        "abstract": "Detailed BYM2 spatial mortality study across 105 counties.",
                        "venue": "Preventive Oncology",
                        "year": 2026,
                        "doi": "10.1080/28322134.2026.2617701",
                        "citationCount": 5,
                    },
                    {
                        "paperId": "PMC1",
                        "title": "Spatial Analysis of Lung Cancer Mortality in Kansas (EPMC)",
                        "abstract": "Short abstract",
                        "venue": "",
                        "year": 2026,
                        "doi": "https://doi.org/10.1080/28322134.2026.2617701",
                        "citationCount": 0,
                    },
                ],
                source="test",
            )
            # Even before dedupe-corpus, rag.py collapses same-DOI hits
            rag = query_hybrid_rag(
                "lung cancer mortality Kansas BYM2",
                db_path=db,
                passages_db_path=pdb,
                vector_db_path=vdb,
                top_k_papers=5,
                vector_model="none",
            )
            lit = [c for c in rag["citations"] if c["kind"] == "literature"]
            self.assertEqual(len(lit), 1)

            rep = dedupe_title_duplicates(db_path=db, vector_db_path=vdb)
            self.assertEqual(rep["doi_duplicate_rows_removed"], 1)
            self.assertEqual(rep["paper_count"], 1)


if __name__ == "__main__":
    unittest.main()
