# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 289 (broadband_affordability_screen) and Round 290 (utility_infrastructure_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import broadband_affordability_screen, utility_infrastructure_screen


def test_broadband_affordability_screen_with_replicates():
    rng = np.random.default_rng(289)
    n = 10
    data = {
        "geoid": [f"70{i:03d}" for i in range(n)],
        "hh": rng.integers(2_000, 20_000, size=n),
        "no_bb": np.linspace(0.05, 0.45, n),
        "pov": np.linspace(0.05, 0.40, n),
        "cell_only": np.linspace(0.04, 0.30, n),
    }
    for col in ("no_bb", "pov", "cell_only"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = broadband_affordability_screen(
        df,
        households_col="hh",
        no_broadband_col="no_bb",
        poverty_col="pov",
        smartphone_only_col="cell_only",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_subsidy_priority"] >= 2
    assert res["total_est_no_broadband_households"] > 0
    assert res["table"].iloc[0]["geoid"] == f"70{n - 1:03d}"


def test_utility_infrastructure_screen_with_replicates():
    rng = np.random.default_rng(290)
    n = 10
    data = {
        "geoid": [f"71{i:03d}" for i in range(n)],
        "hh": rng.integers(1_500, 15_000, size=n),
        "no_plumb": np.linspace(0.002, 0.12, n),
        "no_kitch": np.linspace(0.003, 0.10, n),
        "pov": np.linspace(0.06, 0.38, n),
        "high_util": np.linspace(0.05, 0.35, n),
    }
    for col in ("no_plumb", "no_kitch", "pov", "high_util"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.008, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = utility_infrastructure_screen(
        df,
        households_col="hh",
        no_plumbing_col="no_plumb",
        no_kitchen_col="no_kitch",
        poverty_col="pov",
        high_utility_burden_col="high_util",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_infra_priority"] >= 3
    assert res["total_est_no_plumbing_households"] > 0
    assert res["table"].iloc[0]["geoid"] == f"71{n - 1:03d}"
