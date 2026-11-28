# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 230 & 231 tests: Ecologic weighting sensitivity & cryptographic audit-bundle diff."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from census.bundle_diff import diff_results_bundles
from census.report_tables import results_bundle
from census.weighting_sensitivity import weighting_sensitivity


class TestR230WeightingSensitivity(unittest.TestCase):
    def test_weighting_sensitivity_detects_sign_reversal_between_small_and_large_counties(self):
        # 20 small rural counties with negative slope, 5 huge urban counties with strong positive slope
        rng = np.random.default_rng(230)
        x_rural = np.linspace(5.0, 25.0, 20)
        y_rural = 200.0 - 2.0 * x_rural + rng.normal(0.0, 1.0, 20)
        p_rural = np.full(20, 10_000.0)

        x_urban = np.linspace(5.0, 25.0, 5)
        y_urban = 100.0 + 4.0 * x_urban + rng.normal(0.0, 1.0, 5)
        p_urban = np.full(5, 2_000_000.0)

        df = pd.DataFrame({
            "rate": np.concatenate([y_rural, y_urban]),
            "poverty": np.concatenate([x_rural, x_urban]),
            "pop": np.concatenate([p_rural, p_urban]),
            "se": np.full(25, 2.0),
        })
        rep = weighting_sensitivity(df, "rate", "poverty", "pop", outcome_se_col="se")
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["sign_diverges"])
        self.assertEqual(rep["sensitivity_flag"], "sign_reversal_under_weighting")
        self.assertLess(rep["unweighted_ols"]["slope"], 0.0)
        self.assertGreater(rep["population_weighted_wls"]["slope"], 0.0)
        self.assertIsNotNone(rep["inverse_variance_wls"])


class TestR231BundleDiff(unittest.TestCase):
    def test_diff_results_bundles_detects_exact_numeric_change_and_identical_match(self):
        with TemporaryDirectory() as td:
            b1 = Path(td) / "b1"
            b2 = Path(td) / "b2"
            results_bundle(
                str(b1),
                methods="BYM2",
                results={"summary": {"rr": 1.15, "n": 100}},
                provenance={"engine": "0.208.0"},
                citation="Test Citation",
                references={"references.md": "Riebler et al. (2016)."},
            )
            results_bundle(
                str(b2),
                methods="BYM2",
                results={"summary": {"rr": 1.22, "n": 100}},
                provenance={"engine": "0.208.0"},
                citation="Test Citation",
                references={"references.md": "Riebler et al. (2016)."},
            )
            same = diff_results_bundles(b1, b1)
            self.assertTrue(same["byte_identical"])
            self.assertTrue(same["before_valid"])

            diff = diff_results_bundles(b1, b2)
            self.assertFalse(diff["byte_identical"])
            self.assertIn("results/summary.json", diff["modified_files"])
            rr_diff = [d for d in diff["json_diffs"]["results/summary.json"] if d["path"] == "rr"][0]
            self.assertAlmostEqual(rr_diff["delta"], 0.07, places=5)


if __name__ == "__main__":
    unittest.main()
