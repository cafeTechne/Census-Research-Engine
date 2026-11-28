# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 276 (respiratory_burden_screen) and Round 278 (maternal_care_desert_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import maternal_care_desert_screen, respiratory_burden_screen


def test_respiratory_burden_screen_recovers_positive_rr_and_evalue():
    rng = np.random.default_rng(276)
    n = 90
    pm25 = rng.uniform(5.0, 18.0, size=n)
    poverty = 0.08 + 0.01 * (pm25 - 10.0) + rng.normal(0.0, 0.03, size=n)
    poverty = np.clip(poverty, 0.02, 0.40)
    elderly = rng.uniform(0.10, 0.28, size=n)
    pop = rng.integers(25_000, 150_000, size=n)
    # True RR per 5 ug/m3 PM2.5 = exp(0.25) ~= 1.284
    log_rate = -7.8 + 0.05 * pm25 + 1.2 * poverty
    deaths = rng.poisson(pop * np.exp(log_rate))

    df = pd.DataFrame(
        {
            "geoid": [f"10{i:03d}" for i in range(n)],
            "deaths": deaths,
            "pop": pop,
            "pm25": pm25,
            "poverty": poverty,
            "elderly": elderly,
        }
    )

    res = respiratory_burden_screen(
        df,
        deaths_col="deaths",
        population_col="pop",
        exposure_col="pm25",
        confounders=("poverty",),
        sensitive_cols=("elderly",),
        exposure_scale=5.0,
    )
    assert res["ok"] is True
    assert res["n_obs"] == n
    assert res["unadjusted"]["rr"] > 1.15
    assert res["adjusted"]["rr"] > 1.10
    assert res["adjusted"]["e_value_point"] > 1.4
    assert res["n_dual_burden_areas"] > 0
    # Ensure raw deaths are never emitted in top_dual_burden_areas
    for row in res["top_dual_burden_areas"]:
        assert "deaths" not in row


def test_maternal_care_desert_screen_with_replicates():
    rng = np.random.default_rng(278)
    n = 12
    data = {
        "geoid": [f"20{i:03d}" for i in range(n)],
        "wra_pop": rng.integers(3_000, 30_000, size=n),
        "poverty": np.linspace(0.06, 0.35, n),
        "uninsured": np.linspace(0.04, 0.26, n),
        "no_vehicle": np.linspace(0.02, 0.18, n),
        "dist_km": np.linspace(5.0, 60.0, n),
    }
    for col in ("poverty", "uninsured", "no_vehicle"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = maternal_care_desert_screen(
        df,
        wra_pop_col="wra_pop",
        poverty_col="poverty",
        uninsured_col="uninsured",
        no_vehicle_col="no_vehicle",
        distance_km_col="dist_km",
        desert_distance_km=40.0,
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_desert_or_high_barrier"] >= 4
    tbl = res["table"]
    assert tbl.iloc[0]["geoid"] == f"20{n - 1:03d}"
    assert tbl["score_se"].notna().all()
    assert (tbl["ci_upper_90"] >= tbl["ci_lower_90"]).all()
