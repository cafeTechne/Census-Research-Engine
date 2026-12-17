# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 213 tests: MCP wiring & schema standardization for pro-social screens and Layer A engines."""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
import pytest

import mcp_server
from census import screen_catalog


def test_screen_catalog_all_entries_resolve_and_include_round213_additions():
    items = screen_catalog.list_prosocial_screens()
    names = {i["name"] for i in items}
    for expected in (
        "behavioral_health_desert_screen",
        "dental_care_desert_screen",
        "broadband_affordability_screen",
        "telehealth_chronic_dual_gap_screen",
        "harm_reduction_priority_screen",
        "commuter_burden_equity_screen",
        "preschool_enrollment_gap_screen",
        "child_nutrition_cep_screen",
        "homeownership_equity_gap",
        "aging_in_place_vulnerability_screen",
        "pharmacy_desert_screen",
        "disaster_resilience_gap_screen",
        "energy_burden_liheap_screen",
        "utility_infrastructure_screen",
        "hard_to_count_outreach_screen",
    ):
        assert expected in names
    # Verify every catalog entry resolves to a callable without error
    for item in items:
        fn = screen_catalog.get_prosocial_screen(item["name"])
        assert callable(fn)


def test_mcp_round213_tools_end_to_end_json_safe(tmp_path):
    # 1. list_equity_screens
    lst = mcp_server.list_equity_screens()
    assert lst["ok"] is True
    assert lst["count"] >= 65
    json.dumps(lst)

    # 2. run_equity_screen + dental_care_desert_screen
    df_den = pd.DataFrame({
        "GEOID": [f"2600{i}" for i in range(1, 7)],
        "pop": [10000, 15000, 20000, 5000, 8000, 12000],
        "dentists": [1, 3, 5, 0, 1, 2],
        "pov": [0.22, 0.15, 0.10, 0.28, 0.18, 0.12],
        "unins": [0.12, 0.08, 0.06, 0.15, 0.10, 0.07],
    })
    p_den = tmp_path / "dental.csv"
    df_den.to_csv(p_den, index=False)
    out_den = tmp_path / "dental_out.csv"

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        r_scr = mcp_server.run_equity_screen(
            "dental_care_desert_screen",
            str(p_den),
            params={"population_col": "pop", "dentists_fte_col": "dentists", "poverty_col": "pov", "uninsured_col": "unins", "id_col": "geoid"},
            output_path=str(out_den),
        )
        assert r_scr["ok"] is True
        assert out_den.exists()
        assert "validated" in r_scr
        json.dumps(r_scr)

        # 3. spatial_spillover with explicit edges file
        df_sp = pd.DataFrame({
            "geoid": [f"g{i}" for i in range(6)],
            "y": [72.0, 74.0, 75.5, 77.0, 78.2, 79.5],
            "x": [25.0, 20.0, 18.0, 12.0, 10.0, 8.0],
        })
        p_sp = tmp_path / "sp.csv"
        p_ed = tmp_path / "edges.csv"
        df_sp.to_csv(p_sp, index=False)
        pd.DataFrame({"a": ["g0", "g1", "g2", "g3", "g4"], "b": ["g1", "g2", "g3", "g4", "g5"]}).to_csv(p_ed, index=False)
        r_sp = mcp_server.spatial_spillover(str(p_sp), "y", "x", edges_path=str(p_ed), geoid_col="GEOID")
        assert r_sp["ok"] is True
        assert r_sp["n_edges"] == 5
        json.dumps(r_sp)

        # 4. spatial_accessibility
        df_acc = pd.DataFrame({
            "geoid": ["01001", "01003", "01005"],
            "lat": [38.0, 38.1, 38.2],
            "lon": [-83.0, -83.0, -83.0],
            "population": [10000, 15000, 20000],
            "providers": [0, 5, 10],
        })
        p_acc = tmp_path / "acc.csv"
        df_acc.to_csv(p_acc, index=False)
        r_acc = mcp_server.spatial_accessibility(str(p_acc), geoid_col="GEOID", catchment_km=50.0)
        assert r_acc["ok"] is True
        json.dumps(r_acc)

        # 5. syndemic_screen
        df_syn = pd.DataFrame({
            "geoid": [f"0100{i}" for i in range(8)],
            "a": [10, 12, 15, 18, 22, 25, 30, 35],
            "b": [5, 6, 8, 9, 12, 13, 17, 20],
            "c": [1, 1, 1, 1, 1, 1, 1, 1],  # constant column guarded by Bug #14 fix
        })
        p_syn = tmp_path / "syn.csv"
        df_syn.to_csv(p_syn, index=False)
        r_syn = mcp_server.syndemic_screen(str(p_syn), ["a", "b", "c"], geoid_col="GEOID")
        assert r_syn["ok"] is True
        json.dumps(r_syn)

        # 6. ej_cumulative_burden
        r_ej = mcp_server.ej_cumulative_burden(str(p_syn), ["a"], ["b"], geoid_col="GEOID")
        assert r_ej["ok"] is True
        json.dumps(r_ej)

        # 7. poverty_severity_fgt
        df_fgt = pd.DataFrame({
            "geoid": ["01001", "01003", "01005"],
            "total": [1000, 2000, 1500],
            "u50": [50, 120, 0],
            "u99": [100, 180, 0],
        })
        p_fgt = tmp_path / "fgt.csv"
        df_fgt.to_csv(p_fgt, index=False)
        r_fgt = mcp_server.poverty_severity_fgt(str(p_fgt), "total", "u50", "u99", geoid_col="GEOID")
        assert r_fgt["ok"] is True
        json.dumps(r_fgt)

        # 8. real_income_gap
        df_rig = pd.DataFrame({
            "GEOID": ["01001", "01003", "01005", "01007"],
            "income": [55000, 75000, 95000, 120000],
            "rpp": [90.0, 98.0, 112.0, 125.0],
            "pop": [50000, 80000, 120000, 200000],
        })
        p_rig = tmp_path / "rig.csv"
        df_rig.to_csv(p_rig, index=False)
        r_rig = mcp_server.real_income_gap(str(p_rig), "income", "rpp", "pop", id_col="geoid")
        assert r_rig["ok"] is True
        json.dumps(r_rig)

        # 9. stabilize_rates (both models -> strict JSON float check)
        df_sr = pd.DataFrame({
            "geoid": ["01001", "01003", "01005", "01007"],
            "events": [5, 12, 3, 25],
            "births": [1000, 2000, 800, 4000],
        })
        p_sr = tmp_path / "sr.csv"
        df_sr.to_csv(p_sr, index=False)
        for mod in ("poisson_gamma", "beta_binomial"):
            r_sr = mcp_server.stabilize_rates(str(p_sr), "events", "births", geoid_col="GEOID", model=mod)
            assert r_sr["ok"] is True
            json.dumps(r_sr)

        # 10. hotspot_persistence
        p_t0 = tmp_path / "t0.csv"
        p_t1 = tmp_path / "t1.csv"
        pd.DataFrame({"geoid": ["01001", "01003", "01005"], "p_exceed": [0.9, 0.2, 0.85], "relative_risk": [1.4, 0.9, 1.3]}).to_csv(p_t0, index=False)
        pd.DataFrame({"GEOID": ["01001", "01003", "01005"], "p_exceed": [0.95, 0.88, 0.40], "relative_risk": [1.5, 1.3, 1.0]}).to_csv(p_t1, index=False)
        r_hp = mcp_server.hotspot_persistence(str(p_t0), str(p_t1))
        assert r_hp["ok"] is True
        assert r_hp["trajectory_counts"]["persistent_hotspot"] == 1
        assert r_hp["trajectory_counts"]["emerging_hotspot"] == 1
        assert r_hp["trajectory_counts"]["improving"] == 1
        json.dumps(r_hp)
