# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 294 (energy_burden_liheap_screen) and Round 295 (hard_to_count_outreach_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import energy_burden_liheap_screen, hard_to_count_outreach_screen


def test_energy_burden_liheap_screen_with_replicates():
    rng = np.random.default_rng(294)
    n = 10
    data = {
        "geoid": [f"73{i:03d}" for i in range(n)],
        "hh": rng.integers(2_000, 18_000, size=n),
        "energy_cost": np.linspace(1_600.0, 3_600.0, n),
        "income": np.linspace(95_000.0, 28_000.0, n),
        "pre1980": np.linspace(0.20, 0.85, n),
        "poverty": np.linspace(0.05, 0.36, n),
    }
    for col, scale in (("income", 1500.0), ("pre1980", 0.02), ("poverty", 0.015)):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.maximum(base + rng.normal(0.0, scale, size=n), 0.001)
    df = pd.DataFrame(data)

    res = energy_burden_liheap_screen(
        df,
        households_col="hh",
        annual_energy_cost_col="energy_cost",
        median_income_col="income",
        pre1980_housing_col="pre1980",
        poverty_col="poverty",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_or_severe_burden"] >= 3
    assert res["table"].iloc[0]["geoid"] == f"73{n - 1:03d}"
    assert res["table"].iloc[0]["burden_tier"] == "severe_energy_burden"


def test_hard_to_count_outreach_screen_with_replicates():
    rng = np.random.default_rng(295)
    n = 10
    data = {
        "geoid": [f"74{i:03d}" for i in range(n)],
        "pop": rng.integers(3_000, 25_000, size=n),
        "renter": np.linspace(0.15, 0.80, n),
        "multi": np.linspace(0.05, 0.65, n),
        "lep": np.linspace(0.01, 0.35, n),
        "poverty": np.linspace(0.05, 0.40, n),
        "no_bb": np.linspace(0.04, 0.38, n),
    }
    for col in ("renter", "multi", "lep", "poverty", "no_bb"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = hard_to_count_outreach_screen(
        df,
        population_col="pop",
        renter_col="renter",
        multi_unit_col="multi",
        lep_col="lep",
        poverty_col="poverty",
        no_broadband_col="no_bb",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_hardest_to_count"] >= 2
    assert res["table"].iloc[0]["geoid"] == f"74{n - 1:03d}"
