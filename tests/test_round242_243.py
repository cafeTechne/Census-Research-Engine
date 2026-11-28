# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 242 & 243 tests: End-to-end public-health audit pipeline & telehealth readiness screen."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from census.digital_divide import telehealth_readiness_screen
from census.public_health_audit import run_public_health_audit


class TestR242PublicHealthAuditPipeline(unittest.TestCase):
    def test_end_to_end_audit_pipeline_runs_all_six_stages_and_hashes_report(self):
        rng = np.random.default_rng(242)
        n = 30
        pov = rng.uniform(6.0, 28.0, n)
        age65 = rng.uniform(10.0, 26.0, n)
        pop = rng.uniform(25_000, 350_000, n)
        deaths = rng.poisson(pop * 0.008 * np.exp(0.25 * (pov / 10.0) + 0.04 * age65)).astype(float)
        deaths[0] = np.nan  # 1 suppressed county
        df = pd.DataFrame({
            "GEOID": [f"26{i:03d}" for i in range(1, n + 1)],
            "deaths": deaths,
            "population": pop,
            "poverty_pct": pov,
            "pct_65_plus": age65,
            "urbanicity": ["rural" if p < 80_000 else "urban" for p in pop],
        })
        rep = run_public_health_audit(
            df,
            deaths_col="deaths",
            population_col="population",
            exposure_col="poverty_pct",
            confounders=["pct_65_plus"],
            stratum_col="urbanicity",
            topic="Michigan County Mortality Audit",
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(len(rep["audit_sha256"]), 64)
        self.assertTrue(rep["schema_validation"]["ok"])
        self.assertEqual(rep["suppression_audit"]["overall"]["n_suppressed"], 1)
        self.assertGreater(rep["confounding_screen"]["adjusted"]["rr"], 1.0)
        self.assertIn("Michigan County Mortality Audit", rep["plain_language"]["markdown"])


class TestR243DigitalDivideTelehealth(unittest.TestCase):
    def test_telehealth_readiness_screen_ranks_high_barrier_rural_areas(self):
        df = pd.DataFrame({
            "GEOID": ["RURAL_GAP", "SUBURB", "METRO"],
            "no_bb": [0.38, 0.14, 0.08],
            "no_pc": [0.22, 0.08, 0.05],
            "age65": [0.28, 0.17, 0.12],
            "pov": [0.25, 0.10, 0.09],
        })
        rep = telehealth_readiness_screen(df, "GEOID", "no_bb", "no_pc", "age65", poverty_col="pov")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["highest_barrier_areas"][0]["GEOID"], "RURAL_GAP")
        self.assertGreater(rep["highest_barrier_areas"][0]["telehealth_barrier_score"], 25.0)


if __name__ == "__main__":
    unittest.main()
