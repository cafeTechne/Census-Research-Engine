# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 222 & 223 tests: WCAG web map accessibility and grid-integrated Spatio-Temporal BYM2."""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from census.simulation_multicomponent_bym2 import build_multicomponent_graph
from census.spatiotemporal_bym2 import spatiotemporal_bym2
from census.web_maps import side_by_side_choropleth, web_choropleth


class TestR222WebMapAccessibility(unittest.TestCase):
    def test_web_choropleth_and_side_by_side_include_wcag_landmarks_and_a11y_table(self):
        gdf = gpd.GeoDataFrame(
            {
                "GEOID": [f"9900{i}" for i in range(6)],
                "NAME": [f"County {i}" for i in range(6)],
                "smr": [0.8, 0.9, 1.0, 1.1, 1.25, 1.4],
                "bym2": [0.85, 0.92, 1.0, 1.08, 1.20, 1.31],
            },
            geometry=[box(i, 0, i + 1, 1) for i in range(6)],
            crs="EPSG:4326",
        )
        with TemporaryDirectory() as td:
            p1 = Path(td) / "single.html"
            web_choropleth(gdf, "smr", out_path=p1, title="Test Map")
            h1 = p1.read_text(encoding="utf-8")
            self.assertIn('<main role="main">', h1)
            self.assertIn('aria-live="polite"', h1)
            self.assertIn("Accessible data summary", h1)
            self.assertIn('<th scope="col">', h1)

            p2 = Path(td) / "dual.html"
            res = side_by_side_choropleth(gdf, "smr", "bym2", out_path=p2, left_title="Raw SMR", right_title="BYM2 RR")
            self.assertTrue(res["colorblind_safe"])
            h2 = p2.read_text(encoding="utf-8")
            self.assertIn('<main role="main">', h2)
            self.assertIn('title="Raw SMR"', h2)
            self.assertIn('title="BYM2 RR"', h2)


class TestR223SpatioTemporalGridIntegration(unittest.TestCase):
    def test_grid_integration_widens_or_matches_eb_uncertainty(self):
        rng = np.random.default_rng(223)
        n, edges = build_multicomponent_graph(grid_side=3, n_islands=1)
        areas = [f"A{i:02d}" for i in range(n)]
        rows = []
        for t_idx, yr in enumerate([2019, 2020, 2021, 2022]):
            for i, gid in enumerate(areas):
                E = 45.0
                y = float(rng.poisson(E * np.exp(0.1 * (t_idx - 1.5))))
                rows.append({"GEOID": gid, "year": yr, "deaths": y, "expected": E})
        df = pd.DataFrame(rows)

        eb = spatiotemporal_bym2(df, "GEOID", "year", "deaths", "expected", areas, edges, allow_disconnected=True, method="eb")
        gr = spatiotemporal_bym2(df, "GEOID", "year", "deaths", "expected", areas, edges, allow_disconnected=True, method="grid")
        self.assertEqual(eb["method"], "spatiotemporal_bym2_type1_eb")
        self.assertEqual(gr["method"], "spatiotemporal_bym2_type1_grid")
        self.assertGreaterEqual(gr["grid_points_integrated"], 1)
        self.assertGreaterEqual(gr["global_time_trend"]["se"], eb["global_time_trend"]["se"] - 1e-6)


if __name__ == "__main__":
    unittest.main()
