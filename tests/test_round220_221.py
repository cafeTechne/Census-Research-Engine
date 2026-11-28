# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 220 & 221 tests: Layer B sync_all_vectors (with psg:* orphan preservation) and BYM2 spatial block CV."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.disease_mapping import disease_map_cv
from census.simulation_multicomponent_bym2 import build_multicomponent_graph
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.maintenance import audit_and_compact_corpus
from layer_b_openscholar.pdf_indexer import LocalPassageIndex
from layer_b_openscholar.vector_store import HashProjectionEmbedder, sync_all_vectors


class TestR220SyncAllVectors(unittest.TestCase):
    def test_sync_all_embeds_papers_and_passages_and_compact_preserves_psg_vectors(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            LocalLiteratureIndex(db).ingest_papers(
                [{"paperId": "W1", "title": "Spatial BYM2", "abstract": "County disease mapping", "year": 2025}],
                source="test",
            )
            doc = Path(td) / "study.md"
            doc.write_text("# BYM2 Study\nCounty mortality spatial autocorrelation across rural areas.", encoding="utf-8")
            LocalPassageIndex(pdb).index_file(doc)

            rep = sync_all_vectors(
                db_path=db, passages_db_path=pdb, vector_db_path=vdb,
                embedder=HashProjectionEmbedder(dim=64),
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["papers_synced"], 1)
            self.assertGreaterEqual(rep["passages_synced"], 1)

            # Audit/compact must NOT prune psg:* vectors as orphans!
            comp = audit_and_compact_corpus(db_path=db, vector_db_path=vdb, vacuum=False)
            self.assertEqual(comp["orphan_vectors_removed"], 0)
            self.assertEqual(comp["vector_count"], 1 + rep["passages_synced"])


class TestR221DiseaseMapSpatialCV(unittest.TestCase):
    def test_disease_map_cv_improves_over_null_on_spatially_structured_counts(self):
        rng = np.random.default_rng(221)
        n, edges = build_multicomponent_graph(grid_side=4, n_islands=2)
        # Smooth within-component spatial gradient (west=high, east=low) so ICAR borrows strength from neighbors
        true_rr = np.ones(n)
        for block in (0, 16):
            for r in range(4):
                for c in range(4):
                    true_rr[block + r * 4 + c] = float(np.exp(0.6 - 0.4 * c))
        E = np.full(n, 50.0)
        y = rng.poisson(E * true_rr)
        df = pd.DataFrame({"GEOID": [f"CV{i:03d}" for i in range(n)], "y": y, "E": E})

        cv = disease_map_cv(df, "y", "E", edges, k_folds=6, method="B3", allow_disconnected=True, grid="coarse_to_fine")
        self.assertTrue(cv["ok"])
        self.assertEqual(cv["n_evaluated"], n)
        self.assertTrue(cv["improves_over_null_log_score"])
        self.assertLess(cv["rmse_count"], cv["null_rmse_count"])
        self.assertGreaterEqual(cv["predictive_coverage_90"], 0.70)


if __name__ == "__main__":
    unittest.main()
