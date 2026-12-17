# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regression tests for Layer A bugs caught during nationwide CHR 2025 stress-testing."""
import warnings

import numpy as np
import pandas as pd

from census.ej_screen import bivariate_ej_screen
from census.equity_diagnostics import equity_priority_screen
from census.excess_mortality import excess_mortality_counterfactual
from census.food_access_gap import snap_participation_gap
from census.insurance_gap import uninsured_outreach_screen
from census.public_health_audit import run_public_health_audit


def _sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "GEOID": [f"26{i:03d}" for i in range(1, 31)],
            "deaths": [20 + (i % 7) * 5 for i in range(30)],
            "pop": [10000 + i * 500 for i in range(30)],
            "pm25": [7.0 + (i % 6) * 0.8 for i in range(30)],
            "pov": [0.10 + (i % 5) * 0.04 for i in range(30)],
            "pov_se": [0.0] + [0.015] * 29,
            "unins": [8.0 + (i % 6) * 2.5 for i in range(30)],
            "unins_se": [0.0] + [1.2] * 29,
            "snap": [0.07 + (i % 5) * 0.02 for i in range(30)],
            "snap_se": [0.0] * 30,
            "smok": [0.14 + (i % 4) * 0.02 for i in range(30)],
        }
    )


def test_zero_se_screens_emit_no_runtime_warnings():
    df = _sample_frame()
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        r_ej = bivariate_ej_screen(df, "GEOID", "pm25", "pov", y_se_col="pov_se")
        r_eq = equity_priority_screen(df, "GEOID", "pov", "pov_se")
        r_un = uninsured_outreach_screen(df, "GEOID", "unins", uninsured_se_col="unins_se", population_col="pop")
        r_sn = snap_participation_gap(df, "GEOID", "snap", "pov", snap_se_col="snap_se", eligible_se_col="pov_se")

    assert r_ej["ok"] is True
    assert r_eq["ok"] is True
    assert r_un["ok"] is True
    assert r_sn["ok"] is True


def test_excess_mortality_no_negative_zero_and_audit_exposure_label():
    df = _sample_frame()
    res_ex = excess_mortality_counterfactual(df, "deaths", "pop", exposure_col="pov", n_quantiles=4)
    ref_row = [r for r in res_ex["by_stratum"] if r["stratum"] == res_ex["reference_stratum"]][0]
    assert ref_row["excess_deaths"] == 0.0
    assert str(ref_row["excess_deaths"]) != "-0.0"

    res_pha = run_public_health_audit(
        df,
        geoid_col="GEOID",
        deaths_col="deaths",
        population_col="pop",
        exposure_col="pm25",
        confounders=["smok"],
        exposure_scale=1.0,
    )
    assert "a 1-unit increase in pm25" in res_pha["plain_language"]["markdown"]
    assert "10-percentage-point" not in res_pha["plain_language"]["markdown"]


def test_disease_map_accepts_lowercase_geoid_column():
    from census.disease_mapping import disease_map

    df = pd.DataFrame(
        {
            "geoid": [f"26{i:03d}" for i in range(1, 13)],
            "obs": [30 + (i % 4) * 5 for i in range(12)],
            "exp": [32.0] * 12,
        }
    )
    edges = [(i, i + 1) for i in range(11)]
    res = disease_map(df, "obs", "exp", edges, method="B3", grid="coarse_to_fine")
    assert len(res["table"]) == 12
    assert list(res["table"]["GEOID"])[0] == "26001"


def test_msm_accepts_zero_as_never_treated():
    from census.msm import marginal_structural_model

    rng = np.random.default_rng(7)
    rows = []
    for u in range(35):
        ft = 0 if u < 15 else (2014 if u < 25 else 2016)
        for yr in range(2010, 2019):
            l_val = float(rng.normal(0.0, 1.0))
            treated_now = 1.0 if (ft > 0 and yr >= ft) else 0.0
            y_val = 10.0 + 0.5 * l_val + 1.5 * treated_now + float(rng.normal(0.0, 0.5))
            rows.append({"GEOID": f"{u:02d}", "Year": yr, "y": y_val, "l1": l_val, "ft": ft})
    panel = pd.DataFrame(rows)
    res = marginal_structural_model(
        panel,
        outcome="y",
        first_treated="ft",
        time_varying_confounders=["l1"],
        period="Year",
        unit="GEOID",
        product="annual",
        method="gformula",
        seed=42,
    )
    assert res["units"] == 35
    assert res["treated_units"] == 20
    assert len(res["effects"]) >= 1


def test_telehealth_readiness_handles_shared_proxy_column():
    from census.digital_divide import telehealth_readiness_screen

    df = pd.DataFrame(
        {
            "geoid": ["26001", "26003", "26005"],
            "no_bb": [20.0, 30.0, 10.0],
            "pct_65": [18.0, 22.0, 14.0],
            "pov": [15.0, 25.0, 10.0],
        }
    )
    res = telehealth_readiness_screen(
        df,
        geoid_col="geoid",
        no_broadband_col="no_bb",
        no_computer_col="no_bb",
        pct_65_plus_col="pct_65",
        poverty_col="pov",
    )
    assert res["n_areas"] == 3
    assert abs(sum(res["weights"].values()) - 1.0) < 1e-9
    assert abs(res["weights"]["no_bb"] - 0.65) < 1e-9


def test_age_quality_pums_adult_subgroup_no_warning():
    import warnings
    from census.demography import age_quality_pums

    ages = np.repeat(np.arange(25, 75), 2)
    sex = np.tile([1, 2], 50)
    data = {"AGEP": ages, "SEX": sex, "PWGTP": np.full(len(ages), 10.0)}
    for i in range(1, 81):
        data[f"PWGTP{i}"] = np.full(len(ages), 10.0 + (i % 3))
    df = pd.DataFrame(data)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        res = age_quality_pums(df)
    assert np.isfinite(res["whipple"])
    assert np.isfinite(res["myers"])
    assert np.isnan(res["un_age_sex_accuracy"])
    assert any("UN age-sex accuracy index omitted" in n for n in res["notes"])


def test_snap_participation_gap_handles_zero_se_and_zero_baseline():
    import warnings
    from census.food_access_gap import snap_participation_gap

    df = pd.DataFrame(
        {
            "geoid": ["01001", "01003", "01005"],
            "snap": [0.0, 10.0, 15.0],
            "snap_se": [0.0, 0.0, 1.0],
            "elig": [0.0, 20.0, 30.0],
            "elig_se": [0.0, 0.0, 2.0],
            "hh": [1000.0, 2000.0, 3000.0],
        }
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        res = snap_participation_gap(
            df, "geoid", "snap", "elig", snap_se_col="snap_se", eligible_se_col="elig_se", households_col="hh"
        )
    assert res["ok"] is True
    assert res["n_areas"] == 3
    tbl = res["table"].set_index("geoid")
    assert np.isnan(tbl.loc["01001", "uptake_ratio"])
    assert abs(tbl.loc["01003", "uptake_ratio"] - 0.5) < 1e-6


def test_zero_denominator_eager_np_where_guards():
    import warnings
    from census.poverty_severity import fgt_poverty_severity
    from census.spatial_access import two_step_floating_catchment

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        # fgt_poverty_severity with a 0-poverty area (poor == 0)
        pov_df = pd.DataFrame(
            {
                "geoid": ["01001", "01003"],
                "total": [1000.0, 1000.0],
                "u50": [0.0, 50.0],
                "r50_99": [0.0, 100.0],
            }
        )
        res_p = fgt_poverty_severity(pov_df, "geoid", "total", "u50", "r50_99")
        assert res_p["ok"] is True

        # two_step_floating_catchment with an isolated provider having 0 catchment demand (denom_j == 0)
        demand = pd.DataFrame({"GEOID": ["01001"], "lat": [42.0], "lon": [-83.0], "population": [1000.0]})
        supply = pd.DataFrame({"lat": [42.0, 30.0], "lon": [-83.0, -95.0], "providers": [10.0, 10.0]})
        res_s = two_step_floating_catchment(demand, supply, catchment_km=30.0)
        assert res_s["ok"] is True


def test_spatial_spillover_deduplicates_edges_and_rejects_empty_graph():
    import pytest
    from census.spatial_spillover import spatial_spillover_decomposition

    df = pd.DataFrame(
        {
            "y": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "x": [10.0, 20.0, 15.0, 30.0, 25.0, 40.0],
        }
    )
    clean_edges = [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (4, 5)]
    dup_edges = [(0, 1), (1, 0), (0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (4, 5)]
    r_clean = spatial_spillover_decomposition(df, "y", "x", clean_edges)
    r_dup = spatial_spillover_decomposition(df, "y", "x", dup_edges)
    assert r_clean["spillover_effect"]["estimate"] == r_dup["spillover_effect"]["estimate"]
    assert r_clean["direct_effect"]["estimate"] == r_dup["direct_effect"]["estimate"]

    with pytest.raises(ValueError, match="at least one valid spatial edge"):
        spatial_spillover_decomposition(df, "y", "x", [])


def test_syndemic_screen_handles_constant_outcome_without_warning():
    import warnings
    from census.syndemic_screen import syndemic_cooccurrence_screen

    df = pd.DataFrame(
        {
            "geoid": [f"0100{i}" for i in range(10)],
            "a": np.arange(10, dtype=float),
            "b": np.ones(10, dtype=float),
            "c": np.arange(10, dtype=float) ** 2,
        }
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        res = syndemic_cooccurrence_screen(df, "geoid", ["a", "b", "c"])
    assert res["ok"] is True
    assert res["n_areas"] == 10
    by_pair = {(p["outcome_a"], p["outcome_b"]): p for p in res["pairwise_cooccurrence"]}
    assert by_pair[("a", "b")]["spearman_rho"] == 0.0
    assert by_pair[("a", "b")]["p_value"] == 1.0
    assert by_pair[("a", "c")]["spearman_rho"] == 1.0
    assert by_pair[("a", "c")]["significant_by"] is True


def test_two_step_floating_catchment_nearest_provider_ignores_zero_supply():
    from census.spatial_access import two_step_floating_catchment

    df = pd.DataFrame(
        {
            "GEOID": ["01001", "01003"],
            "lat": [38.0, 38.2],
            "lon": [-83.0, -83.0],
            "population": [10000.0, 10000.0],
            "providers": [0.0, 5.0],
        }
    )
    res = two_step_floating_catchment(df, df, catchment_km=50.0)
    tbl = res["table"].set_index("GEOID")
    assert tbl.loc["01003", "nearest_provider_km"] == 0.0
    assert tbl.loc["01001", "nearest_provider_km"] > 20.0  # ~22.24 km to 01003, NOT 0.0

    # All-zero supply returns inf cleanly
    df_zero = df.assign(providers=0.0)
    res0 = two_step_floating_catchment(df_zero, df_zero, catchment_km=50.0)
    assert np.isinf(res0["table"]["nearest_provider_km"]).all()


def test_pums_median_fit_handles_negative_replicate_weights_and_dual_lp():
    """Bug #16 regression: negative ACS PUMS replicate weights must be clamped and dual LP must match exact L1."""
    from census.pums_models_core import _median_lp, median_fit

    rng = np.random.default_rng(312)
    n = 300
    X = np.column_stack([np.ones(n), rng.integers(0, 2, n).astype(float), rng.normal(size=n)])
    y = 50.0 + 30.0 * X[:, 1] + 5.0 * X[:, 2] + rng.standard_t(3, n) * 4.0
    w = rng.uniform(1.0, 20.0, n)
    w_neg = w.copy()
    w_neg[:3] = [-18.0, -5.0, 0.0]  # real ACS PUMS raking replicate artifacts

    b_lp = _median_lp(y, X, w_neg)
    b_irls, _ = median_fit(y, X, w_neg, max_it=1)  # force dual LP fallback
    b_full, _ = median_fit(y, X, w_neg)

    assert np.all(np.isfinite(b_lp))
    assert np.allclose(b_lp, b_irls, atol=1e-8)
    w_pos = np.maximum(w_neg, 0.0)
    obj_lp = float(w_pos @ np.abs(y - X @ b_lp))
    obj_full = float(w_pos @ np.abs(y - X @ b_full))
    assert obj_full <= obj_lp * (1.0 + 1e-6)
    assert abs(b_lp[1] - 30.0) < 3.0


def test_utility_infrastructure_screen_consistent_percent_scaling_for_rare_events():
    """Bug #17 regression: rare-event 0-100 percentages (<1.5%) must not be misread as 0-1 proportions."""
    from census.utility_vulnerability import utility_infrastructure_screen

    df = pd.DataFrame(
        {
            "geoid": ["NM", "AZ", "MI"],
            "households": [825000.0, 2800000.0, 4040000.0],
            "no_plumb": [1.05, 0.66, 0.25],     # 0-100 percentages (<1.5%!)
            "no_kitch": [1.20, 0.90, 0.70],     # 0-100 percentages (<1.5%!)
            "poverty": [25.0, 18.0, 15.0],      # 0-100 percentages (>1.5%)
        }
    )
    res = utility_infrastructure_screen(df, "households", "no_plumb", "no_kitch", "poverty")
    tbl = res["table"].set_index("geoid")
    # 1.05% of 825,000 = 8,662.5 (NOT 825,000!)
    assert abs(tbl.loc["NM", "est_no_plumbing_households"] - 8662.5) < 1.0
    assert abs(tbl.loc["MI", "est_no_plumbing_households"] - 10100.0) < 1.0
    assert tbl.loc["NM", "utility_vulnerability_score"] < 15.0


def test_rare_event_percent_scaling_invariance_across_screeners():
    """Bug #18 regression: 0-100 percent inputs with rare-event (<1.5%) columns must match 0-1 proportions."""
    from census.evacuation_screen import evacuation_vulnerability_screen
    from census.hard_to_count import hard_to_count_outreach_screen
    from census.workforce_exposure import essential_workforce_exposure_screen

    df_pct = pd.DataFrame(
        {
            "geoid": ["50001", "50002", "50003", "50004"],
            "pop": [100000.0, 120000.0, 90000.0, 110000.0],
            "renter": [28.0, 32.0, 22.0, 25.0],
            "multi_unit": [18.0, 22.0, 14.0, 16.0],
            "lep": [0.4, 0.8, 1.1, 1.4],        # < 1.5% in 0-100 percent units
            "poverty": [11.0, 14.0, 9.5, 16.0],
            "no_bb": [15.0, 18.0, 12.0, 20.0],
            "no_veh": [0.6, 0.9, 1.2, 1.4],     # < 1.5% in 0-100 percent units
            "mobile_home": [8.0, 11.0, 6.0, 9.0],
            "senior": [21.0, 24.0, 19.0, 22.0],
            "disability": [14.0, 16.0, 13.0, 15.0],
            "essential": [25.0, 30.0, 22.0, 28.0],
            "uninsured": [5.0, 6.5, 4.2, 7.0],
            "crowding": [0.5, 0.9, 1.1, 1.3],   # < 1.5% in 0-100 percent units
        }
    )
    df_prop = df_pct.copy()
    for col in df_pct.columns:
        if col not in ("geoid", "pop"):
            df_prop[col] = df_pct[col] / 100.0

    htc_pct = hard_to_count_outreach_screen(df_pct, "pop", "renter", "multi_unit", "lep", "poverty", "no_bb")
    htc_prop = hard_to_count_outreach_screen(df_prop, "pop", "renter", "multi_unit", "lep", "poverty", "no_bb")
    assert np.allclose(htc_pct["table"]["htc_score"], htc_prop["table"]["htc_score"], atol=1e-6)

    ev_pct = evacuation_vulnerability_screen(df_pct, "pop", "no_veh", "mobile_home", "senior", "disability", lep_col="lep")
    ev_prop = evacuation_vulnerability_screen(df_prop, "pop", "no_veh", "mobile_home", "senior", "disability", lep_col="lep")
    assert np.allclose(ev_pct["table"]["evacuation_score"], ev_prop["table"]["evacuation_score"], atol=1e-6)

    wf_pct = essential_workforce_exposure_screen(df_pct, "pop", "essential", "uninsured", "crowding")
    wf_prop = essential_workforce_exposure_screen(df_prop, "pop", "essential", "uninsured", "crowding")
    assert np.allclose(wf_pct["table"]["exposure_risk_score"], wf_prop["table"]["exposure_risk_score"], atol=1e-6)

