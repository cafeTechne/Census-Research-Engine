# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 298 (pharmacy_desert_screen) and Round 299 (child_nutrition_cep_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import child_nutrition_cep_screen, pharmacy_desert_screen


def test_pharmacy_desert_screen_with_replicates():
    rng = np.random.default_rng(298)
    areas = {
        "geoid": ["P1", "P2", "P3", "P4"],
        "lat": [38.0, 38.05, 38.25, 38.30],
        "lon": [-85.0, -85.0, -85.0, -85.0],
        "population": [8_000, 7_000, 5_000, 4_000],
        "elderly": np.array([0.12, 0.15, 0.24, 0.28]),
        "no_vehicle": np.array([0.04, 0.06, 0.14, 0.18]),
        "poverty": np.array([0.08, 0.12, 0.24, 0.30]),
    }
    for col in ("elderly", "no_vehicle", "poverty"):
        base = areas[col]
        for r in range(1, 81):
            areas[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=4), 0.0, 1.0)
    pharms = pd.DataFrame({"pharmacy_id": ["RX1"], "lat": [38.01], "lon": [-85.0]})

    res = pharmacy_desert_screen(pd.DataFrame(areas), pharms, desert_distance_km=16.0)
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_pharmacy_desert_areas"] == 2
    assert res["pharmacy_desert_population"] == 9_000
    assert res["table"].iloc[0]["geoid"] == "P4"


def test_child_nutrition_cep_screen_with_replicates():
    rng = np.random.default_rng(299)
    n = 8
    data = {
        "geoid": [f"75{i:03d}" for i in range(n)],
        "kids": rng.integers(1_000, 8_000, size=n),
        "cpov": np.linspace(0.08, 0.42, n),
        "snap": np.linspace(0.07, 0.22, n),
    }
    for col in ("cpov", "snap"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = child_nutrition_cep_screen(
        df,
        school_age_pop_col="kids",
        child_poverty_col="cpov",
        snap_rate_col="snap",
        cep_threshold=0.25,
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_cep_eligible_areas"] >= 4
    assert res["total_est_unreached_children"] > 0
    assert res["table"].iloc[0]["geoid"] == f"75{n - 1:03d}"
