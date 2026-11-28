# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 304 (homeownership_equity_gap) and Round 305 (commuter_burden_equity_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import commuter_burden_equity_screen, homeownership_equity_gap


def test_homeownership_equity_gap_with_replicates():
    rng = np.random.default_rng(304)
    n = 8
    data = {
        "geoid": [f"78{i:03d}" for i in range(n)],
        "hh": rng.integers(3_000, 25_000, size=n),
        "own_rate": np.linspace(0.75, 0.30, n),
        "home_val": np.linspace(220_000.0, 480_000.0, n),
        "income": np.linspace(90_000.0, 42_000.0, n),
    }
    base = data["own_rate"]
    for r in range(1, 81):
        data[f"own_rate_rep{r}"] = np.clip(base + rng.normal(0.0, 0.02, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = homeownership_equity_gap(
        df,
        households_col="hh",
        owner_rate_col="own_rate",
        median_home_value_col="home_val",
        median_income_col="income",
        benchmark_owner_rate=0.65,
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_gap_low_affordability"] >= 3
    assert res["table"].iloc[0]["geoid"] == f"78{n - 1:03d}"


def test_commuter_burden_equity_screen_with_replicates():
    rng = np.random.default_rng(305)
    n = 8
    data = {
        "geoid": [f"79{i:03d}" for i in range(n)],
        "workers": rng.integers(4_000, 30_000, size=n),
        "transit_min": np.linspace(28.0, 68.0, n),
        "auto_min": np.linspace(22.0, 26.0, n),
        "no_veh": np.linspace(0.03, 0.35, n),
        "low_wage": np.linspace(0.10, 0.45, n),
    }
    for col in ("no_veh", "low_wage"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = commuter_burden_equity_screen(
        df,
        workers_col="workers",
        transit_commute_min_col="transit_min",
        auto_commute_min_col="auto_min",
        no_vehicle_col="no_veh",
        low_wage_col="low_wage",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_commuter_burden"] >= 2
    assert res["high_burden_workers"] > 0
    assert res["table"].iloc[0]["geoid"] == f"79{n - 1:03d}"
