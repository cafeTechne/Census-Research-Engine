# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regression tests for Layer A bugs caught during nationwide CHR 2025 stress-testing."""
import warnings

import numpy as np
import pandas as pd

from census.ej_screen import bivariate_ej_screen
from census.equity_diagnostics import equity_priority_screen
from census.excess_mortality import excess_mortality_counterfactual
from census.food_access_gap import snap_participation_gap
from census.insurance_gap import uninsured_outreach_screen
from census.public_health_audit import run_public_health_audit


def _sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "GEOID": [f"26{i:03d}" for i in range(1, 31)],
            "deaths": [20 + (i % 7) * 5 for i in range(30)],
            "pop": [10000 + i * 500 for i in range(30)],
            "pm25": [7.0 + (i % 6) * 0.8 for i in range(30)],
            "pov": [0.10 + (i % 5) * 0.04 for i in range(30)],
            "pov_se": [0.0] + [0.015] * 29,
            "unins": [8.0 + (i % 6) * 2.5 for i in range(30)],
            "unins_se": [0.0] + [1.2] * 29,
            "snap": [0.07 + (i % 5) * 0.02 for i in range(30)],
            "snap_se": [0.0] * 30,
            "smok": [0.14 + (i % 4) * 0.02 for i in range(30)],
        }
    )


def test_zero_se_screens_emit_no_runtime_warnings():
    df = _sample_frame()
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        r_ej = bivariate_ej_screen(df, "GEOID", "pm25", "pov", y_se_col="pov_se")
        r_eq = equity_priority_screen(df, "GEOID", "pov", "pov_se")
        r_un = uninsured_outreach_screen(df, "GEOID", "unins", uninsured_se_col="unins_se", population_col="pop")
        r_sn = snap_participation_gap(df, "GEOID", "snap", "pov", snap_se_col="snap_se", eligible_se_col="pov_se")

    assert r_ej["ok"] is True
    assert r_eq["ok"] is True
    assert r_un["ok"] is True
    assert r_sn["ok"] is True


def test_excess_mortality_no_negative_zero_and_audit_exposure_label():
    df = _sample_frame()
    res_ex = excess_mortality_counterfactual(df, "deaths", "pop", exposure_col="pov", n_quantiles=4)
    ref_row = [r for r in res_ex["by_stratum"] if r["stratum"] == res_ex["reference_stratum"]][0]
    assert ref_row["excess_deaths"] == 0.0
    assert str(ref_row["excess_deaths"]) != "-0.0"

    res_pha = run_public_health_audit(
        df,
        geoid_col="GEOID",
        deaths_col="deaths",
        population_col="pop",
        exposure_col="pm25",
        confounders=["smok"],
        exposure_scale=1.0,
    )
    assert "a 1-unit increase in pm25" in res_pha["plain_language"]["markdown"]
    assert "10-percentage-point" not in res_pha["plain_language"]["markdown"]
