# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 302 (displacement_pressure_screen) and Round 303 (dental_care_desert_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import dental_care_desert_screen, displacement_pressure_screen


def test_displacement_pressure_screen_classifies_acute_gentrification():
    df = pd.DataFrame(
        {
            "geoid": ["G1", "G2", "G3", "G4"],
            "pop": [12_000, 15_000, 10_000, 20_000],
            "rent0": [950.0, 1_000.0, 900.0, 1_500.0],
            "rent1": [1_350.0, 1_260.0, 980.0, 1_560.0],
            "rent0_se": [35.0, 40.0, 30.0, 45.0],
            "rent1_se": [40.0, 45.0, 35.0, 50.0],
            "ba0": [0.18, 0.22, 0.14, 0.50],
            "ba1": [0.30, 0.28, 0.15, 0.52],
            "renter0": [0.65, 0.45, 0.55, 0.25],
            "pov0": [0.28, 0.12, 0.30, 0.06],
        }
    )
    res = displacement_pressure_screen(
        df,
        rent_t0_col="rent0",
        rent_t1_col="rent1",
        ba_share_t0_col="ba0",
        ba_share_t1_col="ba1",
        renter_share_t0_col="renter0",
        poverty_t0_col="pov0",
        population_col="pop",
        rent_t0_se_col="rent0_se",
        rent_t1_se_col="rent1_se",
    )
    assert res["ok"] is True
    assert res["n_acute_displacement_pressure"] == 1
    assert res["acute_displacement_population"] == 12_000
    assert res["table"].iloc[0]["geoid"] == "G1"
    assert bool(res["table"].iloc[0]["rent_increase_significant_90"]) is True


def test_dental_care_desert_screen_with_replicates():
    rng = np.random.default_rng(303)
    n = 8
    data = {
        "geoid": [f"77{i:03d}" for i in range(n)],
        "pop": np.array([15_000, 20_000, 25_000, 12_000, 18_000, 10_000, 14_000, 22_000]),
        "dentists": np.array([5.0, 4.0, 3.0, 2.0, 1.0, 0.0, 0.0, 0.0]),
        "poverty": np.linspace(0.06, 0.36, n),
        "uninsured": np.linspace(0.04, 0.26, n),
    }
    for col in ("poverty", "uninsured"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = dental_care_desert_screen(
        df,
        population_col="pop",
        dentists_fte_col="dentists",
        poverty_col="poverty",
        uninsured_col="uninsured",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_zero_dentist_areas"] == 3
    assert res["total_deficit_fte"] > 10.0
    assert res["table"].iloc[0]["geoid"] == f"77{n - 1:03d}"
