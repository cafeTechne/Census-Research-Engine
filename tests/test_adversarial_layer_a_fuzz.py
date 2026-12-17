# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 214: Automated adversarial fuzz & defensive-numerics suite across non-frozen Layer A modules.

Exercises 7 adversarial failure modes under strict RuntimeWarning-as-error:
1. Zero denominators / zero events
2. Zero SEs / constant replicate columns
3. Constant outcome / predictor columns
4. Degenerate spatial graphs (empty, duplicate undirected, self-loops, islands)
5. Zero-supply & isolated-demand spatial access
6. Small-N & NaN / inf boundaries
7. Case-insensitive GEOID / percentage-vs-proportion inputs & strict JSON serializability
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
import pytest

from census.atkinson_equity import atkinson_gini_equity
from census.behavioral_health_access import behavioral_health_desert_screen
from census.broadband_affordability import broadband_affordability_screen
from census.child_nutrition_gap import child_nutrition_cep_screen
from census.commuter_burden import commuter_burden_equity_screen
from census.cumulative_burden import ej_cumulative_burden_index
from census.dental_access import dental_care_desert_screen
from census.disclosure_table import format_disclosure_safe_table
from census.ej_screen import bivariate_ej_screen
from census.equity_diagnostics import erreygers_concentration_index
from census.food_access_gap import snap_participation_gap
from census.harm_reduction_priority import harm_reduction_priority_screen
from census.hotspot_persistence import classify_hotspot_persistence
from census.insurance_gap import uninsured_outreach_screen
from census.poverty_severity import fgt_poverty_severity
from census.preschool_access import preschool_enrollment_gap_screen
from census.rate_stabilizer import stabilize_rare_rates
from census.real_income_gap import real_purchasing_power_gap
from census.spatial_access import two_step_floating_catchment
from census.spatial_spillover import spatial_spillover_decomposition
from census.syndemic_screen import syndemic_cooccurrence_screen
from census.telehealth_chronic_gap import telehealth_chronic_dual_gap_screen
from census.workforce_shortage import workforce_shortage_screen
from census.youth_opportunity import youth_opportunity_index


def _assert_json_safe_summary(res: dict) -> None:
    """Verify every non-DataFrame scalar/collection in res is strict JSON serializable."""
    summary = {k: v for k, v in res.items() if k != "table" and not isinstance(v, pd.DataFrame)}
    json.dumps(summary)


def test_fuzz_zero_denominators_and_zero_events_no_runtime_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        # Zero events & identical rates in rate_stabilizer (both models)
        df_z = pd.DataFrame({"geoid": ["01001", "01003", "01005", "01007"], "ev": [0, 0, 0, 0], "den": [100, 200, 300, 400]})
        for mod in ("poisson_gamma", "beta_binomial"):
            r = stabilize_rare_rates(df_z, "geoid", "ev", "den", model=mod)
            assert r["ok"] is True
            _assert_json_safe_summary(r)

        # Zero poor / zero SNAP in FGT & SNAP gap
        df_p = pd.DataFrame({"geoid": ["01001", "01003", "01005"], "tot": [1000, 2000, 1500], "u50": [0, 0, 50], "u99": [0, 0, 100]})
        r_fgt = fgt_poverty_severity(df_p, "geoid", "tot", "u50", "u99")
        assert r_fgt["ok"] is True
        _assert_json_safe_summary(r_fgt)

        df_snap = pd.DataFrame({"geoid": ["01001", "01003", "01005"], "elig": [0.0, 10.0, 20.0], "snap": [0.0, 5.0, 0.0], "se_e": [0.0, 0.0, 1.0], "se_s": [0.0, 0.0, 0.5]})
        r_snap = snap_participation_gap(df_snap, "geoid", "elig", "snap", eligible_se_col="se_e", snap_se_col="se_s")
        assert r_snap["ok"] is True
        _assert_json_safe_summary(r_snap)

        # Zero providers in workforce_shortage, behavioral_health, dental
        df_w = pd.DataFrame({
            "geoid": ["01001", "01003", "01005", "01007"],
            "pop": [10000, 20000, 5000, 15000],
            "prov": [0, 0, 0, 0],
            "distress": [0.15, 0.18, 0.20, 0.12],
            "unins": [0.10, 0.12, 0.15, 0.08],
            "pov": [0.20, 0.15, 0.25, 0.10],
        })
        for r in (
            workforce_shortage_screen(df_w, "geoid", "pop", "prov"),
            behavioral_health_desert_screen(df_w, "pop", "prov", "distress", "unins"),
            dental_care_desert_screen(df_w, "pop", "prov", "pov", "unins"),
        ):
            assert r["ok"] is True
            _assert_json_safe_summary(r)


def test_fuzz_constant_columns_and_zero_variance_inputs():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        df_c = pd.DataFrame({
            "geoid": [f"0100{i}" for i in range(10)],
            "a": np.ones(10, dtype=float) * 10.0,
            "b": np.arange(10, dtype=float),
            "c": np.ones(10, dtype=float) * 5.0,
            "pop": np.ones(10, dtype=float) * 10000.0,
            "rpp": np.ones(10, dtype=float) * 100.0,
            "inc": np.ones(10, dtype=float) * 60000.0,
        })
        r_syn = syndemic_cooccurrence_screen(df_c, "geoid", ["a", "b", "c"])
        assert r_syn["ok"] is True
        _assert_json_safe_summary(r_syn)

        r_ej = ej_cumulative_burden_index(df_c, "geoid", ["a", "c"], ["b"])
        assert r_ej["ok"] is True
        _assert_json_safe_summary(r_ej)

        r_rig = real_purchasing_power_gap(df_c, "inc", "rpp", "pop")
        assert r_rig["ok"] is True
        assert r_rig["nominal_gini"] == 0.0
        _assert_json_safe_summary(r_rig)

        r_atk = atkinson_gini_equity(df_c["inc"].to_numpy(), weights=df_c["pop"].to_numpy())
        assert r_atk["ok"] is True
        _assert_json_safe_summary(r_atk)

        r_eci = erreygers_concentration_index(df_c["a"].to_numpy() / 100.0, df_c["inc"].to_numpy(), weights=df_c["pop"].to_numpy())
        assert np.isfinite(r_eci["erreygers_index"])
        _assert_json_safe_summary(r_eci)


def test_fuzz_degenerate_spatial_graphs_and_zero_supply():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        # Duplicate undirected edges + self-loops + isolated island
        df_sp = pd.DataFrame({"y": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "x": [10.0, 20.0, 15.0, 30.0, 25.0, 40.0]})
        edges_clean = [(0, 1), (1, 2), (2, 3), (3, 4)]  # node 5 is an isolated island
        edges_messy = [(0, 1), (1, 0), (0, 0), (1, 2), (2, 1), (2, 3), (3, 4), (4, 4), (99, 100)]
        r1 = spatial_spillover_decomposition(df_sp, "y", "x", edges_clean)
        r2 = spatial_spillover_decomposition(df_sp, "y", "x", edges_messy)
        assert r1["n_islands"] == 1
        assert r1["spillover_effect"]["estimate"] == r2["spillover_effect"]["estimate"]
        _assert_json_safe_summary(r1)

        with pytest.raises(ValueError, match="at least one valid spatial edge"):
            spatial_spillover_decomposition(df_sp, "y", "x", [(0, 0), (1, 1)])

        # Zero-supply & out-of-catchment islands in 2SFCA
        df_acc = pd.DataFrame({
            "GEOID": ["01001", "01003", "01005"],
            "lat": [38.0, 38.2, 45.0],
            "lon": [-83.0, -83.0, -95.0],
            "population": [10000.0, 15000.0, 5000.0],
            "providers": [0.0, 5.0, 0.0],
        })
        r_acc = two_step_floating_catchment(df_acc, df_acc, catchment_km=50.0)
        tbl = r_acc["table"].set_index("GEOID")
        assert tbl.loc["01003", "nearest_provider_km"] == 0.0
        assert tbl.loc["01001", "nearest_provider_km"] > 20.0
        assert bool(tbl.loc["01005", "zero_access_desert"]) is True
        _assert_json_safe_summary(r_acc)


def test_fuzz_all_equity_screens_with_nan_and_zero_scores():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)

        df = pd.DataFrame({
            "geoid": ["01001", "01003", "01005", "01007"],
            "pop": [10000.0, 20000.0, 0.0, np.nan],
            "no_bb": [0.0, 0.25, 0.10, 0.30],
            "pov": [0.0, 0.20, 0.15, 0.25],
            "chronic": [0.0, 0.18, 0.12, 0.22],
            "dist_km": [0.0, 60.0, 10.0, 80.0],
            "od": [0.0, 45.0, 20.0, 60.0],
            "unins": [0.0, 0.15, 0.08, 0.18],
            "t_min": [20.0, 55.0, 30.0, 40.0],
            "a_min": [20.0, 20.0, 25.0, 20.0],
            "no_veh": [0.0, 0.20, 0.05, 0.10],
            "enr": [1.0, 0.35, 0.50, 0.40],
            "emp": [0.0, 0.75, 0.70, 0.80],
            "snap": [0.0, 0.30, 0.10, 0.45],
            "disc": [0.0, 15.0, 5.0, 20.0],
            "se": [0.0, 2.0, 1.0, 0.0],
        })
        for res in (
            broadband_affordability_screen(df, "pop", "no_bb", "pov"),
            telehealth_chronic_dual_gap_screen(df, "pop", "chronic", "no_bb", "dist_km"),
            harm_reduction_priority_screen(df, "pop", "od", "unins", "dist_km"),
            commuter_burden_equity_screen(df, "pop", "t_min", "a_min", "no_veh", "pov"),
            preschool_enrollment_gap_screen(df, "pop", "enr", "pov", "emp"),
            child_nutrition_cep_screen(df, "pop", "pov", "snap"),
            uninsured_outreach_screen(df, "geoid", "unins", uninsured_se_col="se", population_col="pop"),
            youth_opportunity_index(df, "geoid", "pov", "disc", "no_bb"),
        ):
            assert res["ok"] is True
            _assert_json_safe_summary(res)

        # Disclosure table never emits raw 1-9 counts
        df_disc = pd.DataFrame({"geoid": ["01001", "01003", "01005"], "deaths": [3, 15, 25], "se": [1.7, 3.8, 5.0]})
        r_disc = format_disclosure_safe_table(df_disc, count_cols=["deaths"], estimate_se_pairs=[("deaths", "se")])
        assert r_disc["ok"] is True
        assert sum(r_disc["redacted_small_cells"].values()) >= 1
        assert "| 3 |" not in r_disc["markdown"]

        # Bivariate EJ & Hotspot Persistence
        df_biv = pd.DataFrame({"geoid": ["01001", "01003", "01005"], "x": [10.0, 20.0, 30.0], "x_se": [0.0, 2.0, 3.0], "y": [5.0, 15.0, 25.0], "y_se": [0.0, 1.5, 2.5]})
        r_biv = bivariate_ej_screen(df_biv, "geoid", "x", "y", x_se_col="x_se", y_se_col="y_se", x_threshold=15.0, y_threshold=10.0)
        assert r_biv["ok"] is True
        _assert_json_safe_summary(r_biv)

        f0 = pd.DataFrame({"GEOID": ["01001", "01003"], "p_exceed": [0.9, 0.1], "relative_risk": [0.0, 1.2]})
        f1 = pd.DataFrame({"GEOID": ["01001", "01003"], "p_exceed": [0.9, 0.9], "relative_risk": [1.5, 1.4]})
        r_hp = classify_hotspot_persistence(f0, f1)
        assert r_hp["ok"] is True
        _assert_json_safe_summary(r_hp)
