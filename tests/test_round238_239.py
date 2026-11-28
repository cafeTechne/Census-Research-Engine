# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 238 & 239 tests: Housing vulnerability index & SLX spatial spillover decomposition."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.housing_vulnerability import housing_vulnerability_index
from census.simulation_multicomponent_bym2 import build_multicomponent_graph
from census.spatial_spillover import spatial_spillover_decomposition


class TestR238HousingVulnerability(unittest.TestCase):
    def test_housing_vulnerability_ranks_burdened_areas_and_propagates_sdr_ses(self):
        df = pd.DataFrame({
            "GEOID": ["H1", "H2", "H3"],
            "cb30": [0.55, 0.30, 0.15],
            "cb50": [0.32, 0.12, 0.04],
            "renter": [0.70, 0.40, 0.20],
        })
        rng = np.random.default_rng(238)
        reps = {
            c: np.clip(df[c].to_numpy()[:, None] + rng.normal(0.0, 0.03, (3, 80)), 0.0, 1.0)
            for c in ("cb30", "cb50", "renter")
        }
        rep = housing_vulnerability_index(df, "GEOID", "cb30", "cb50", "renter", replicates=reps)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["se_basis"], "acs_sdr_80_replicates")
        self.assertEqual(rep["top_vulnerable"][0]["GEOID"], "H1")
        self.assertGreater(rep["table"]["score_se"].iloc[0], 0.0)


class TestR239SpatialSpillover(unittest.TestCase):
    def test_slx_recovers_direct_and_neighbor_spillover_effects(self):
        rng = np.random.default_rng(239)
        n, edges = build_multicomponent_graph(grid_side=4, n_islands=2)
        x = rng.normal(0.0, 1.0, size=n)
        # Compute true neighbor mean WX
        adj = [[] for _ in range(n)]
        for a, b in edges:
            adj[a].append(b)
            adj[b].append(a)
        wx = np.array([float(np.mean(x[adj[i]])) if adj[i] else float(np.mean(x)) for i in range(n)])
        y = 10.0 + 2.0 * x + 1.5 * wx + rng.normal(0.0, 0.25, size=n)
        df = pd.DataFrame({"y": y, "x": x})

        rep = spatial_spillover_decomposition(df, "y", "x", edges)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["n_islands"], 2)
        self.assertTrue(rep["spillover_significant"])
        self.assertAlmostEqual(rep["direct_effect"]["estimate"], 2.0, delta=0.3)
        self.assertAlmostEqual(rep["spillover_effect"]["estimate"], 1.5, delta=0.4)
        self.assertAlmostEqual(rep["total_effect"]["estimate"], 3.5, delta=0.5)


if __name__ == "__main__":
    unittest.main()
