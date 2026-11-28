# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 214: Tests for CT county<->planning-region crosswalk, coarse-to-fine BYM2, and SubprocessCrossEncoderReranker."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.disease_mapping import disease_map
from census.geo_crosswalk import ct_county_planning_region_crosswalk, harmonize_ct_county_counts
from census.simulation_multicomponent_bym2 import build_multicomponent_graph
from layer_b_openscholar.claim_grounder import ground_claims
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.neural_bridge import SubprocessCrossEncoderReranker


class TestCTCountyPlanningRegionCrosswalk(unittest.TestCase):
    def test_crosswalk_weights_sum_to_one_both_directions(self):
        cw_fwd = ct_county_planning_region_crosswalk("legacy_to_planning")
        self.assertEqual(cw_fwd["source_geoid"].nunique(), 8)
        self.assertEqual(cw_fwd["target_geoid"].nunique(), 9)
        sums_fwd = cw_fwd.groupby("source_geoid")["weight"].sum()
        np.testing.assert_allclose(sums_fwd.to_numpy(float), 1.0, atol=1e-12)

        cw_rev = ct_county_planning_region_crosswalk("planning_to_legacy")
        self.assertEqual(cw_rev["source_geoid"].nunique(), 9)
        self.assertEqual(cw_rev["target_geoid"].nunique(), 8)
        sums_rev = cw_rev.groupby("source_geoid")["weight"].sum()
        np.testing.assert_allclose(sums_rev.to_numpy(float), 1.0, atol=1e-12)

    def test_harmonize_ct_county_counts_conserves_totals_and_preserves_other_states(self):
        df = pd.DataFrame({
            "GEOID": ["09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015", "26163"],
            "deaths": [1000.0, 900.0, 200.0, 150.0, 850.0, 300.0, 120.0, 110.0, 5000.0],
            "population": [950000.0, 890000.0, 185000.0, 164000.0, 860000.0, 268000.0, 150000.0, 116000.0, 1750000.0],
        })
        out = harmonize_ct_county_counts(df, ["deaths", "population"], direction="legacy_to_planning")
        self.assertEqual(len(out), 10)  # 9 CT planning regions + 1 MI county
        self.assertAlmostEqual(float(out["deaths"].sum()), float(df["deaths"].sum()), places=6)
        self.assertAlmostEqual(float(out["population"].sum()), float(df["population"].sum()), places=6)
        mi_row = out[out["GEOID"] == "26163"].iloc[0]
        self.assertEqual(float(mi_row["deaths"]), 5000.0)


class TestCoarseToFineBYM2(unittest.TestCase):
    def test_coarse_to_fine_matches_full_grid_and_evaluates_fewer_points(self):
        rng = np.random.default_rng(214)
        n, edges = build_multicomponent_graph(grid_side=4, n_islands=2)
        E = rng.uniform(35.0, 65.0, size=n)
        y = rng.poisson(E * np.exp(rng.normal(0.0, 0.25, size=n)))
        df = pd.DataFrame({"GEOID": [f"A{i:03d}" for i in range(n)], "y": y, "E": E})

        full_b1 = disease_map(df, "y", "E", edges, method="B1", allow_disconnected=True, grid="full")
        fast_b1 = disease_map(df, "y", "E", edges, method="B1", allow_disconnected=True, grid="coarse_to_fine")
        self.assertEqual(full_b1["grid_points_evaluated"], 70)
        self.assertLess(fast_b1["grid_points_evaluated"], 35)
        np.testing.assert_allclose(
            fast_b1["table"]["relative_risk"].to_numpy(float),
            full_b1["table"]["relative_risk"].to_numpy(float),
            rtol=0.05,
        )

        fast_b3 = disease_map(df, "y", "E", edges, method="B3", allow_disconnected=True, grid="coarse_to_fine")
        self.assertLess(fast_b3["grid_points_evaluated"], 35)
        self.assertTrue(np.isfinite(fast_b3["table"]["relative_risk"]).all())


class TestSubprocessCrossEncoderReranker(unittest.TestCase):
    def test_subprocess_reranker_stub_and_claim_grounding(self):
        captured = {}

        def _fake_runner(cmd, env):
            captured["cmd"] = cmd
            captured["hf_home"] = env.get("HF_HOME")
            docs = json.loads(cmd[-1])
            # Score higher if "BYM2" appears in doc
            scores = [2.5 if "BYM2" in d else -0.5 for d in docs]
            return json.dumps(scores)

        reranker = SubprocessCrossEncoderReranker(
            model_id="BAAI/bge-reranker-base",
            venv_python="/fake/venv-neural/bin/python",
            hf_home="/fake/hf_cache",
            runner=_fake_runner,
        )
        with TemporaryDirectory() as td:
            db = Path(td) / "index.sqlite"
            pdb = Path(td) / "passages.sqlite"
            vdb = Path(td) / "vectors.sqlite"
            idx = LocalLiteratureIndex(db)
            idx.ingest_papers(
                [
                    {
                        "paperId": "A1",
                        "title": "County mortality spatial smoothing",
                        "abstract": "General small area mortality models.",
                        "year": 2022,
                        "doi": "10.1000/a1",
                    },
                    {
                        "paperId": "A2",
                        "title": "Multi-component BYM2 county mortality",
                        "abstract": "BYM2 scaled ICAR model for disconnected island counties.",
                        "year": 2024,
                        "doi": "10.1000/a2",
                    },
                ],
                source="test",
            )
            rep = ground_claims(
                ["Multi-component BYM2 models handle island counties in mortality mapping."],
                db_path=db,
                passages_db_path=pdb,
                vector_db_path=vdb,
                top_k_papers=2,
                vector_model="none",
                second_stage_reranker=reranker,
            )
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["grounded_count"], 1)
            self.assertEqual(captured["hf_home"], "/fake/hf_cache")
            self.assertIn("rerank2(BAAI/bge-reranker-base)", rep["backend"])
            self.assertEqual(rep["items"][0]["top_papers"][0]["doi"], "10.1000/a2")


if __name__ == "__main__":
    unittest.main()
