# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 274 tests: Non-parametric cross-tier opportunity-gap comparison."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.mobility_gap import tier_opportunity_comparison


class TestR274TierOpportunityComparison(unittest.TestCase):
    def test_detects_urban_suburban_rural_gradient_with_by_multiplicity(self):
        rng = np.random.default_rng(274)
        df = pd.DataFrame({
            "tier": ["urban"] * 15 + ["suburban"] * 15 + ["rural"] * 15,
            "broadband_pct": np.concatenate([
                rng.normal(88.0, 3.0, 15),
                rng.normal(84.0, 3.0, 15),
                rng.normal(68.0, 4.0, 15),
            ]),
        })
        rep = tier_opportunity_comparison(df, "broadband_pct", "tier", alpha=0.10)
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["omnibus_heterogeneity"])
        self.assertEqual(len(rep["pairwise_comparisons"]), 3)
        rural_pairs = [p for p in rep["pairwise_comparisons"] if "rural" in (p["tier_a"], p["tier_b"])]
        self.assertTrue(all(p["significant_by"] for p in rural_pairs))


if __name__ == "__main__":
    unittest.main()
