# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 310 (preschool_enrollment_gap_screen) and Round 311 (harm_reduction_priority_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import harm_reduction_priority_screen, preschool_enrollment_gap_screen


def test_preschool_enrollment_gap_screen_with_replicates():
    rng = np.random.default_rng(310)
    n = 8
    data = {
        "geoid": [f"82{i:03d}" for i in range(n)],
        "kids34": rng.integers(300, 3_000, size=n),
        "enrolled": np.linspace(0.70, 0.20, n),
        "cpov": np.linspace(0.06, 0.42, n),
        "wpar": np.linspace(0.55, 0.80, n),
    }
    for col in ("enrolled", "cpov", "wpar"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = preschool_enrollment_gap_screen(
        df,
        age3_4_pop_col="kids34",
        preschool_enrolled_share_col="enrolled",
        child_poverty_col="cpov",
        working_parent_col="wpar",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_head_start_priority"] >= 3
    assert res["total_est_unenrolled_3_4"] > 0
    assert res["table"].iloc[0]["geoid"] == f"82{n - 1:03d}"


def test_harm_reduction_priority_screen_with_replicates():
    rng = np.random.default_rng(311)
    n = 10
    data = {
        "geoid": [f"83{i:03d}" for i in range(n)],
        "pop": rng.integers(5_000, 40_000, size=n),
        "od_rate": np.linspace(10.0, 75.0, n),
        "unins": np.linspace(0.05, 0.26, n),
        "hosp_km": np.linspace(5.0, 55.0, n),
        "rural": np.array([0, 0, 0, 0, 0, 1, 1, 1, 1, 1]),
    }
    base = data["unins"]
    for r in range(1, 81):
        data[f"unins_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = harm_reduction_priority_screen(
        df,
        population_col="pop",
        overdose_rate_100k_col="od_rate",
        uninsured_col="unins",
        hospital_distance_km_col="hosp_km",
        rural_col="rural",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_urgent_naloxone_priority"] >= 3
    assert res["urgent_priority_population"] > 0
    assert res["table"].iloc[0]["geoid"] == f"83{n - 1:03d}"
    assert "deaths" not in res["table"].columns
