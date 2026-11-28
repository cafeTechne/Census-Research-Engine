# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 226 & 227 tests: Plain-language public-health brief generator & ACS/WONDER schema validator."""
from __future__ import annotations

import unittest

import pandas as pd

from census.plain_language import summarize_plain_language
from census.schema_validator import validate_analysis_frame
from census.suppression_audit import suppression_audit


class TestR226PlainLanguage(unittest.TestCase):
    def test_plain_language_translates_confounding_flip_and_suppression_audit(self):
        conf = {
            "n_obs": 129,
            "confounders": ["pct_65_plus", "log_pop_density"],
            "crude": {"rr": 0.91, "ci_lower": 0.85, "ci_upper": 0.97},
            "adjusted": {"rr": 1.18, "ci_lower": 1.10, "ci_upper": 1.26},
            "sign_flipped": True,
            "validated": False,
        }
        brief = summarize_plain_language(conf, topic="Heart Disease Mortality")
        self.assertTrue(brief["ok"])
        self.assertEqual(brief["kind"], "confounding_screen")
        self.assertIn("reversed the apparent direction", brief["markdown"])
        self.assertIn("ecologic fallacy", brief["markdown"])

        sup = suppression_audit(
            pd.DataFrame({"GEOID": ["01001", "01003"], "deaths": [50, "Suppressed"], "pop": [50000, 10000]}),
            "deaths", "pop",
        )
        sb = summarize_plain_language(sup, topic="Rural Overdose")
        self.assertEqual(sb["kind"], "suppression_audit")
        self.assertIn("worst-case assumptions", sb["markdown"])


class TestR227SchemaValidator(unittest.TestCase):
    def test_schema_validator_catches_unpadded_fips_sentinels_negative_se_and_ct_mix(self):
        bad = pd.DataFrame({
            "GEOID": ["1001", "09001", "09110", "09110"],
            "estimate": [12.0, -666666666.0, 15.0, 16.0],
            "se": [1.2, -0.5, 1.0, 1.1],
            "pop": [50000, 900000, 0, 100000],
        })
        rep = validate_analysis_frame(bad, se_cols=["se"], population_col="pop")
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["ct_coding"], "mixed_legacy_and_planning")
        self.assertEqual(rep["sentinel_hits"]["estimate"], 1)
        self.assertGreaterEqual(len(rep["errors"]), 5)

        good = pd.DataFrame({
            "GEOID": ["01001", "09110", "26163"],
            "estimate": [12.0, 15.0, 18.0],
            "se": [1.2, 1.0, 0.8],
            "pop": [50000, 900000, 1750000],
        })
        ok_rep = validate_analysis_frame(good, se_cols=["se"], population_col="pop")
        self.assertTrue(ok_rep["ok"])
        self.assertEqual(ok_rep["ct_coding"], "planning_regions")


if __name__ == "__main__":
    unittest.main()
