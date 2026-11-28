# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 240 & 241 tests: Layer B evidence tension synthesizer & empirical-Bayes rare-rate stabilizer."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.rate_stabilizer import stabilize_rare_rates
from layer_b_openscholar.evidence_synthesis import synthesize_evidence_tensions


class TestR240EvidenceSynthesis(unittest.TestCase):
    def test_detects_directional_and_cross_level_tensions(self):
        papers = [
            {
                "paperId": "P1",
                "title": "County-level poverty and mortality",
                "abstract": "An ecologic county-level study found a positive association and elevated mortality.",
                "year": 2022,
            },
            {
                "paperId": "P2",
                "title": "Individual-level PUMS microdata analysis",
                "abstract": "Using longitudinal survey respondents, the association disappeared after adjusting for age.",
                "year": 2024,
            },
            {
                "paperId": "P3",
                "title": "BYM2 spatial disease mapping",
                "abstract": "Bayesian BYM2 small-area model showed higher risk in rural counties.",
                "year": 2025,
            },
        ]
        rep = synthesize_evidence_tensions(papers, query="poverty mortality")
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["tension_detected"])
        self.assertEqual(len(rep["tensions"]), 2)
        self.assertEqual(rep["design_breakdown"]["spatial_sae"], 1)


class TestR241RareRateStabilizer(unittest.TestCase):
    def test_poisson_gamma_and_beta_binomial_shrink_small_areas_more_than_large(self):
        df = pd.DataFrame({
            "GEOID": ["SMALL_HI", "SMALL_LO", "LARGE_MID", "MED_1", "MED_2"],
            "events": [5, 0, 60, 12, 18],
            "births": [100, 100, 10000, 2000, 2500],
        })
        pg = stabilize_rare_rates(df, "GEOID", "events", "births", model="poisson_gamma", rate_multiplier=1000.0)
        bb = stabilize_rare_rates(df, "GEOID", "events", "births", model="beta_binomial", rate_multiplier=1000.0)
        for rep in (pg, bb):
            self.assertTrue(rep["ok"])
            self.assertLess(rep["eb_rate_sd"], rep["raw_rate_sd"])
            tab = rep["table"].set_index("GEOID")
            # Small-denominator area shrinks much more than 10,000-birth metro area
            self.assertGreater(tab.loc["SMALL_HI", "shrinkage_weight"], tab.loc["LARGE_MID", "shrinkage_weight"])
            self.assertTrue((tab["ci_lower"] <= tab["eb_rate"]).all())
            self.assertTrue((tab["eb_rate"] <= tab["ci_upper"]).all())


if __name__ == "__main__":
    unittest.main()
