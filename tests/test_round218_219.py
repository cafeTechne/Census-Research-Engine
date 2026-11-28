# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 218 & 219 tests: Spatio-Temporal BYM2 calibration and equity targeting diagnostics."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.equity_diagnostics import equity_priority_screen, erreygers_concentration_index
from census.simulation_spatiotemporal_bym2 import run_spatiotemporal_bym2_calibration


class TestR218SpatioTemporalCalibration(unittest.TestCase):
    def test_spatiotemporal_calibration_beats_raw_smr_and_recovers_trend(self):
        rep = run_spatiotemporal_bym2_calibration(n_draws=4, n_periods=4, median_e=50.0, seed=218)
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["beats_raw_smr"])
        self.assertGreaterEqual(rep["coverage_observed_90"], 0.70)
        self.assertLess(abs(rep["global_trend_bias"]), 0.08)


class TestR219EquityDiagnostics(unittest.TestCase):
    def test_erreygers_concentration_index_direction_and_sdr_replicates(self):
        # Health burden (e.g. uninsured rate) strictly decreasing with income -> negative concentration index
        income = np.array([25000, 35000, 45000, 55000, 65000, 75000, 85000, 95000], dtype=float)
        uninsured = np.array([0.28, 0.24, 0.20, 0.16, 0.12, 0.09, 0.06, 0.04], dtype=float)
        rng = np.random.default_rng(219)
        reps = np.clip(uninsured[:, None] + rng.normal(0.0, 0.015, size=(len(uninsured), 80)), 0.0, 1.0)

        res = erreygers_concentration_index(uninsured, income, outcome_replicates=reps)
        self.assertTrue(res["ok"])
        self.assertLess(res["erreygers_index"], -0.15)
        self.assertIsNotNone(res["se_erreygers"])
        self.assertLess(res["ci_erreygers"][1], 0.0)
        self.assertEqual(res["se_basis"], "acs_sdr_80_replicates")

    def test_equity_priority_screen_ranks_by_exceedance_and_flags_high_cv(self):
        df = pd.DataFrame({
            "GEOID": ["A", "B", "C", "D"],
            "pov_rate": [0.35, 0.30, 0.25, 0.10],
            "pov_se": [0.18, 0.02, 0.03, 0.01],  # A has huge CV (51%), B is reliably high (CV 6.7%)
        })
        res = equity_priority_screen(df, "GEOID", "pov_rate", "pov_se", threshold=0.20, top_k=2, max_cv_pct=30.0)
        self.assertTrue(res["ok"])
        # B (0.30 +/- 0.02 -> P(>0.20) = 1.000) should outrank noisy A (0.35 +/- 0.18 -> P(>0.20) = 0.798)
        self.assertEqual(res["top_priority"][0]["GEOID"], "B")
        self.assertEqual(res["top_priority"][0]["reliability_tier"], "reliable")
        self.assertEqual(res["n_unreliable_high_cv"], 1)


if __name__ == "__main__":
    unittest.main()
