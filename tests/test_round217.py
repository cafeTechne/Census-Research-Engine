# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 217 tests: TOOL_SOURCES live diagram count, age-standardized excess mortality, gravity hospital closure."""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from census.excess_mortality import excess_mortality_counterfactual
from census.hospital_impact import simulate_facility_closure
from census.references import TOOL_SOURCES


def test_tool_sources_includes_round213_215_mcp_tools():
    assert len(TOOL_SOURCES) >= 96
    for name in (
        "list_equity_screens",
        "run_equity_screen",
        "spatial_spillover",
        "spatial_accessibility",
        "syndemic_screen",
        "ej_cumulative_burden",
        "poverty_severity_fgt",
        "real_income_gap",
        "stabilize_rates",
        "hotspot_persistence",
        "doubly_robust_did_workflow",
    ):
        assert name in TOOL_SOURCES


def test_excess_mortality_age_standardized_removes_age_structure_confounding():
    # Region A (reference, young): 80% young (rate 1/1000), 20% old (rate 20/1000) -> crude = 4.8/1000
    # Region B (old, IDENTICAL age-specific rates!): 20% young (1/1000), 80% old (20/1000) -> crude = 16.2/1000
    df = pd.DataFrame({
        "region": ["Ref", "Ref", "Older", "Older"],
        "age_grp": ["young", "old", "young", "old"],
        "pop": [80000.0, 20000.0, 20000.0, 80000.0],
        "deaths": [80.0, 400.0, 20.0, 1600.0],
    })
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        crude = excess_mortality_counterfactual(df, "deaths", "pop", stratum_col="region", reference_stratum="Ref")
        age_std = excess_mortality_counterfactual(
            df, "deaths", "pop", stratum_col="region", reference_stratum="Ref", age_group_col="age_grp"
        )
    # Crude falsely reports massive excess deaths (+1,140), whereas age-standardized recovers exact 0.0 excess (SMR=1.0)
    assert crude["excess_deaths"] > 1000.0
    assert age_std["standardization"] == "indirect_age_standardized"
    assert abs(age_std["excess_deaths"]) < 1e-6
    assert abs(age_std["smr"] - 1.0) < 1e-6
    assert abs(age_std["attributable_fraction_pct"]) < 1e-6
    json.dumps(age_std)


def test_hospital_impact_gravity_reassignment_and_circuity_factor():
    demand = pd.DataFrame({
        "geoid": ["A", "B", "C"],
        "lat": [38.0, 38.0, 38.0],
        "lon": [-83.0, -82.8, -83.25],
        "population": [50000.0, 20000.0, 20000.0],
    })
    fac = pd.DataFrame({
        "facility_id": ["H_closed", "H_east", "H_west"],
        "lat": [38.0, 38.0, 38.0],
        "lon": [-83.0, -82.8, -83.25],
        "beds": [50.0, 100.0, 100.0],
    })
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        r_near = simulate_facility_closure(demand, fac, ["H_closed"], capacity_col="beds", catchment_km=50.0, reassignment="nearest", circuity_factor=1.0)
        r_grav = simulate_facility_closure(demand, fac, ["H_closed"], capacity_col="beds", catchment_km=50.0, reassignment="gravity", circuity_factor=1.35)

    # Nearest dumps all 50k onto 1 facility (H_east); gravity splits load across BOTH H_east and H_west
    assert len(r_near["neighbor_surge_facilities"]) == 1
    assert len(r_grav["neighbor_surge_facilities"]) == 2
    assert sum(r["added_pop"] for r in r_grav["neighbor_surge_facilities"]) == 50000
    assert r_grav["neighbor_surge_facilities"][0]["added_pop"] < 50000
    # Circuity factor scales added distance by exactly 1.35x
    assert abs(r_grav["max_added_km"] - round(r_near["max_added_km"] * 1.35, 2)) <= 0.05
    json.dumps({k: v for k, v in r_grav.items() if k != "area_table"})
