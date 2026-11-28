# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 279 (simulate_facility_closure) and Round 280 (real_purchasing_power_gap)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import real_purchasing_power_gap, simulate_facility_closure


def test_simulate_facility_closure_creates_desert_and_neighbor_surge():
    demand = pd.DataFrame(
        {
            "geoid": ["A1", "A2", "B1", "B2"],
            "lat": [35.0, 35.1, 35.0, 35.05],
            "lon": [-90.0, -90.1, -89.2, -89.15],
            "population": [10_000, 8_000, 15_000, 12_000],
        }
    )
    facilities = pd.DataFrame(
        {
            "facility_id": ["H_RURAL", "H_METRO"],
            "lat": [35.02, 35.02],
            "lon": [-90.02, -89.18],
            "beds": [40, 200],
        }
    )
    res = simulate_facility_closure(
        demand,
        facilities,
        closed_facility_ids=["H_RURAL"],
        capacity_col="beds",
        catchment_km=50.0,
    )
    assert res["ok"] is True
    assert res["n_affected_areas"] == 2
    assert res["affected_population"] == 18_000
    assert res["n_newly_desert_areas"] == 2
    assert res["pop_weighted_mean_added_km_affected"] > 60.0
    assert len(res["neighbor_surge_facilities"]) == 1
    assert res["neighbor_surge_facilities"][0]["facility_id"] == "H_METRO"
    assert res["neighbor_surge_facilities"][0]["added_pop"] == 18_000


def test_real_purchasing_power_gap_detects_hidden_col_squeeze_with_sdr():
    rng = np.random.default_rng(280)
    # Area 1 has high nominal income (85k) but very high RPP (125) -> real = 68k (below median)
    # Area 2 has modest nominal income (65k) and low RPP (85) -> real = 76.5k (above median)
    data = {
        "geoid": ["C1", "C2", "C3", "C4", "C5", "C6"],
        "income": [45_000.0, 55_000.0, 65_000.0, 85_000.0, 95_000.0, 110_000.0],
        "rpp": [88.0, 90.0, 85.0, 125.0, 100.0, 115.0],
        "population": [20_000, 20_000, 20_000, 20_000, 20_000, 20_000],
    }
    base = np.array(data["income"])
    for r in range(1, 81):
        data[f"income_rep{r}"] = base + rng.normal(0.0, 1200.0, size=len(base))
    df = pd.DataFrame(data)

    res = real_purchasing_power_gap(
        df,
        income_col="income",
        rpp_col="rpp",
        population_col="population",
        low_real_income_threshold=65_000.0,
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["real_gini_se"] is not None and res["real_gini_se"] > 0
    assert res["n_hidden_col_squeeze_areas"] >= 1
    assert res["real_gini"] < res["nominal_gini"]
    assert res["population_below_real_threshold"] == 40_000
