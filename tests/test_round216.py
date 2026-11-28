# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 216: Offline unit tests for Spatio-Temporal BYM2 (Knorr-Held Type I)."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.simulation_multicomponent_bym2 import build_multicomponent_graph
from census.spatiotemporal_bym2 import spatiotemporal_bym2


class TestSpatioTemporalBYM2(unittest.TestCase):
    def test_spatiotemporal_bym2_recovers_positive_trend_and_handles_islands_and_suppressed(self):
        rng = np.random.default_rng(216)
        n, edges = build_multicomponent_graph(grid_side=3, n_islands=1)  # 2*9 + 1 = 19 areas, 3 components
        areas = [f"A{i:02d}" for i in range(n)]
        periods = [2019, 2020, 2021, 2022]
        true_spatial = rng.normal(0.0, 0.25, size=n)
        true_slope = 0.20  # strong trend signal over T=4 periods against RW1 random walk

        rows = []
        for t_idx, yr in enumerate(periods):
            for i, gid in enumerate(areas):
                E = float(rng.uniform(40.0, 80.0))
                eta = true_spatial[i] + true_slope * (t_idx - 1.5) + rng.normal(0.0, 0.05)
                y = float(rng.poisson(E * np.exp(eta)))
                rows.append({"GEOID": gid, "year": yr, "deaths": y, "expected": E})
        df = pd.DataFrame(rows)
        # Mask one cell as suppressed (NaN) to verify missing-count prediction
        df.loc[0, "deaths"] = np.nan

        # Strict mode refuses multi-component graph
        with self.assertRaises(ValueError):
            spatiotemporal_bym2(df, "GEOID", "year", "deaths", "expected", areas, edges, allow_disconnected=False)

        res = spatiotemporal_bym2(
            df, "GEOID", "year", "deaths", "expected", areas, edges,
            allow_disconnected=True,
            threshold=1.2,
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["validated"])
        self.assertEqual(res["n_areas"], n)
        self.assertEqual(res["n_periods"], 4)
        self.assertEqual(res["n_components"], 3)
        self.assertEqual(res["n_islands"], 1)

        tab = res["table"]
        self.assertEqual(len(tab), n * 4)
        self.assertTrue(np.isfinite(tab["relative_risk"]).all())
        self.assertTrue((tab["ci_lower"] <= tab["relative_risk"]).all())
        self.assertTrue((tab["relative_risk"] <= tab["ci_upper"]).all())
        self.assertFalse(bool(tab.loc[0, "count_used"]))

        # Global time trend should recover positive slope (CI > 1.0)
        gt = res["global_time_trend"]
        self.assertGreater(gt["rr_per_period"], 1.05)
        self.assertGreater(gt["ci90_lower"], 1.0)
        self.assertEqual(len(res["area_summary"]), n)
        self.assertEqual(len(res["period_summary"]), 4)


if __name__ == "__main__":
    unittest.main()
