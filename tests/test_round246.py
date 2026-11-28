# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 246 tests: Layer B corpus health & growth telemetry digest."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from layer_b_openscholar.corpus_report import build_corpus_digest
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.pdf_indexer import LocalPassageIndex
from layer_b_openscholar.vector_store import HashProjectionEmbedder, sync_all_vectors


class TestR246CorpusDigest(unittest.TestCase):
    def test_build_corpus_digest_writes_markdown_and_reports_counts(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            md = Path(td) / "digest.md"

            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "D1", "title": "Spatial Health Equity", "abstract": "BYM2 study", "year": 2025, "doi": "10.1/d1", "citationCount": 20}],
                source="miner:spatial:p1",
            )
            doc = Path(td) / "note.md"
            doc.write_text("Full text passage on small-area spatial health disparities.", encoding="utf-8")
            LocalPassageIndex(pdb).index_file(doc)
            sync_all_vectors(db_path=db, passages_db_path=pdb, vector_db_path=vdb, embedder=HashProjectionEmbedder(dim=32))

            rep = build_corpus_digest(db_path=db, passages_db_path=pdb, vector_db_path=vdb, out_md_path=md)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["paper_count"], 1)
            self.assertGreaterEqual(rep["passage_count"], 1)
            self.assertTrue(md.exists())
            self.assertIn("Layer B Corpus Health & Growth Digest", md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
