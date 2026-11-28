# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 217: Tests for Stage 3 multi-component B3 validation gate & Stage 4 MCP/manifest parity."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

import census
from census.disease_mapping import disease_map
from census.manifest.methods import _check_disease_map
from census.simulation_multicomponent_bym2 import build_multicomponent_graph


class TestStage3AndStage4Parity(unittest.TestCase):
    def test_multicomponent_b3_validation_gate_matches_500_draw_audit(self):
        rng = np.random.default_rng(217)
        n, edges = build_multicomponent_graph(grid_side=4, n_islands=2)  # n=34 >= 20
        E = np.full(n, 45.0)
        y = rng.poisson(E * np.exp(rng.normal(0.0, 0.25, size=n)))
        df = pd.DataFrame({"GEOID": [f"M{i:03d}" for i in range(n)], "y": y, "E": E})

        res_full = disease_map(df, "y", "E", edges, method="B3", allow_disconnected=True, grid="full")
        self.assertTrue(res_full["validated"])

        res_fast = disease_map(df, "y", "E", edges, method="B3", allow_disconnected=True, grid="coarse_to_fine")
        self.assertFalse(res_fast["validated"])

    def test_manifest_disease_map_check_accepts_allow_disconnected_and_gates_grid(self):
        errs_ok = []
        _check_disease_map(
            "before_spatial",
            {
                "a": {"id": "a1", "observed": "deaths", "expected": "exp",
                      "args": {"method": "B3", "allow_disconnected": True, "grid": "full"}},
                "names": {"deaths", "exp"},
                "ext_names": set(),
                "exploratory": False,
                "errors": errs_ok,
            },
        )
        self.assertEqual(errs_ok, [])

        errs_bad = []
        _check_disease_map(
            "before_spatial",
            {
                "a": {"id": "a1", "observed": "deaths", "expected": "exp",
                      "args": {"method": "B3", "allow_disconnected": True, "grid": "coarse_to_fine"}},
                "names": {"deaths", "exp"},
                "ext_names": set(),
                "exploratory": False,
                "errors": errs_bad,
            },
        )
        self.assertTrue(any("grid='full'" in e for e in errs_bad))

    def test_top_level_exports_and_make_web_map_side_by_side_signature(self):
        import inspect
        from census.workflows_geo import spatial_model
        from census.workflows_microdata import make_web_map

        for sym in (
            "ct_county_planning_region_crosswalk",
            "harmonize_ct_county_counts",
            "spatiotemporal_bym2",
            "side_by_side_choropleth",
            "lint_latex",
            "compile_latex_pdf",
        ):
            self.assertTrue(hasattr(census, sym), f"missing census.{sym}")

        self.assertIn("right_column", inspect.signature(make_web_map).parameters)
        sm_params = inspect.signature(spatial_model).parameters
        self.assertIn("grid", sm_params)
        self.assertIn("period_col", sm_params)
        self.assertIn("allow_disconnected", sm_params)


if __name__ == "__main__":
    unittest.main()
