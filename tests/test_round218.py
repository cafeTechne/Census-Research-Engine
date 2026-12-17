# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 218 tests: input guardrails, weighted PUMS quantile/median + Person+Housing loader,
weighted table_one, CHR legacy-CT cleaner, multi-group pums_inequality, and JSON float cleanup."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from census.aging_in_place import aging_in_place_vulnerability_screen
from census.causal import estimate_effect, iv_slope
from census.energy_burden import energy_burden_liheap_screen
from census.epi_measures import area_marginal_measures
from census.epi_reporting import table_one
from census.evidence import combine_estimates, equivalence
from census.positivity import weighted as positivity_weighted
from census.pums_aggregate import aggregate_pums_to_areas, load_pums_person_housing
from census.pums_inequality import pums_inequality
from census.rdd import regression_discontinuity
from census.schema_validator import clean_chr_frame, validate_analysis_frame
from census.stratified import additive_interaction


def test_pums_aggregate_rejects_unknown_spec_keys() -> None:
    df = pd.DataFrame({"geoid": ["01", "01"], "PWGTP": [10.0, 20.0], "x": [1, 0]})
    with pytest.raises(ValueError, match="unknown spec key"):
        aggregate_pums_to_areas(df, "geoid", [{"name": "bad", "kind": "share", "num_col": "x"}], n_reps=0)


def test_pums_aggregate_median_and_quantile_sdr() -> None:
    rng = np.random.default_rng(42)
    n = 120
    areas = np.repeat(["A", "B"], n // 2)
    inc = np.concatenate([rng.lognormal(10.5, 0.4, n // 2), rng.lognormal(11.0, 0.4, n // 2)])
    data = {"geoid": areas, "inc": inc, "PWGTP": rng.uniform(5.0, 25.0, n)}
    for i in range(1, 81):
        data[f"PWGTP{i}"] = data["PWGTP"] * rng.uniform(0.7, 1.3, n)
    df = pd.DataFrame(data)
    est, reps = aggregate_pums_to_areas(
        df,
        "geoid",
        [
            {"name": "med_inc", "kind": "median", "value_col": "inc"},
            {"name": "p75_inc", "kind": "quantile", "value_col": "inc", "q": 0.75},
        ],
        output_format="replicate_dict",
    )
    assert est["med_inc"].iloc[1] > est["med_inc"].iloc[0]
    assert (est["p75_inc"] > est["med_inc"]).all()
    assert reps["med_inc"].shape == (2, 80)
    assert np.all(np.isfinite(reps["med_inc"]))


def test_load_pums_person_housing_schema_normalization(tmp_path: Path) -> None:
    p_zip = tmp_path / "csv_pxx.zip"
    h_zip = tmp_path / "csv_hxx.zip"
    # Legacy 2022 schema: ST + PUMA20 with a -9 sentinel row
    p_df = pd.DataFrame({
        "SERIALNO": ["S1", "S2", "S3"],
        "ST": [26, 26, 26],
        "PUMA20": [100, 200, -9],
        "AGEP": [70, 35, 40],
        "PWGTP": [10, 15, 20],
    })
    h_df = pd.DataFrame({
        "SERIALNO": ["S1", "S2", "S3"],
        "TYPEHUGQ": [1, 2, 1],  # S2 is group quarters -> dropped when occupied_only=True
        "NP": [1, 1, 2],
        "TEN": [3, 3, 1],
        "YRBLT": [1965, 1970, 1995],
        "VEH": [0, 1, 2],
        "HINCP": [25000, 40000, 80000],
    })
    with zipfile.ZipFile(p_zip, "w") as zp:
        zp.writestr("psam_p26.csv", p_df.to_csv(index=False))
    with zipfile.ZipFile(h_zip, "w") as zh:
        zh.writestr("psam_h26.csv", h_df.to_csv(index=False))

    joined = load_pums_person_housing(p_zip, h_zip, occupied_only=True)
    assert len(joined) == 1
    assert joined["geoid"].iloc[0] == "2600100"
    assert int(joined["YRBLT"].iloc[0]) == 1965


def test_input_guardrails_reject_misscaled_or_transposed_inputs() -> None:
    # 1. additive_interaction rejects transposed (4, 81) risks
    with pytest.raises(ValueError, match="shape"):
        additive_interaction(risks=np.full((4, 81), 0.1))

    # 2. area_marginal_measures rejects raw counts > 100
    df_am = pd.DataFrame({"y": [150.0, 220.0, 180.0, 250.0], "x": [10.0, 20.0, 15.0, 25.0], "n": [500.0] * 4})
    with pytest.raises(ValueError, match="proportion"):
        area_marginal_measures(df_am, "y ~ x", trials="n", exposure="x")

    # 3. screener _norm_share rejects raw headcounts > 100.5
    df_sc = pd.DataFrame({
        "geoid": ["01", "02"],
        "spop": [1000.0, 2000.0],
        "alone": [300.0, 600.0],  # raw counts instead of %!
        "disab": [25.0, 30.0],
        "pre80": [50.0, 60.0],
        "noveh": [10.0, 15.0],
        "nobb": [20.0, 25.0],
    })
    with pytest.raises(ValueError, match="raw counts"):
        aging_in_place_vulnerability_screen(df_sc, "spop", "alone", "disab", "pre80", "noveh", "nobb")

    df_eb = pd.DataFrame({
        "geoid": ["01", "02"],
        "hh": [1000.0, 2000.0],
        "cost": [3000.0, 3500.0],
        "inc": [60000.0, 50000.0],
        "pre80": [500.0, 1200.0],  # raw counts!
        "pov": [15.0, 20.0],
    })
    with pytest.raises(ValueError, match="raw counts"):
        energy_burden_liheap_screen(df_eb, "hh", "cost", "inc", "pre80", "pov")


def test_weighted_table_one_and_clean_chr_frame() -> None:
    df = pd.DataFrame({
        "poverty": [5.0, 10.0, 15.0, 20.0, 25.0, 30.0],
        "le": [80.0, 79.0, 76.0, 75.0, 70.0, 69.0],
        "pop": [1_000_000.0, 10_000.0, 500_000.0, 10_000.0, 100_000.0, 10_000.0],
    })
    t_unw = table_one(df, "poverty", ["le"], population="pop", groups=3, weighted_stats=False)
    t_w = table_one(df, "poverty", ["le"], population="pop", groups=3, weighted_stats=True)
    assert float(t_w.loc["le mean", "All"]) > float(t_unw.loc["le mean", "All"]) + 2.0

    chr_mixed = pd.DataFrame({
        "5-digit FIPS Code": [0, 9000, 9001, 9003, 9110, 9120, 26163],
        "County FIPS Code": [0, 0, 1, 3, 110, 120, 163],
        "val": [1, 2, 3, 4, 5, 6, 7],
    })
    cleaned = clean_chr_frame(chr_mixed)
    assert set(cleaned["GEOID"]) == {"09110", "09120", "26163"}
    v = validate_analysis_frame(cleaned, geoid_col="GEOID")
    assert v["ok"] and v["ct_coding"] == "planning_regions"


def test_pums_inequality_multigroup_and_json_clean_core_outputs() -> None:
    rng = np.random.default_rng(7)
    n = 180
    data = {
        "inc": rng.lognormal(10.5, 0.5, n),
        "grp": np.repeat(["A", "B", "C"], n // 3),
        "PWGTP": rng.uniform(5.0, 20.0, n),
    }
    for i in range(1, 81):
        data[f"PWGTP{i}"] = data["PWGTP"] * rng.uniform(0.7, 1.3, n)
    res3 = pums_inequality(pd.DataFrame(data), var="inc", weight="person", by="grp", min_n=10)
    assert set(res3["groups"].keys()) == {"A", "B", "C"}
    assert len(res3["group_summary"]) == 3
    assert "gini_difference" not in res3

    # Strict json.dumps checks on rdd, positivity, causal, evidence
    x = rng.uniform(-5, 5, 400)
    y = 2.0 + 1.5 * (x >= 0) + 0.3 * x + rng.normal(0, 0.5, 400)
    r_rdd = regression_discontinuity(pd.DataFrame({"x": x, "y": y}), "y", "x", 0.0, bandwidth=3.0)
    json.dumps(r_rdd)

    z = rng.normal(0, 1, (150, 2))
    p_t = 1.0 / (1.0 + np.exp(-(0.5 * z[:, 0])))
    t = (rng.uniform(0, 1, 150) < p_t).astype(float)
    y_c = 1.0 + 2.0 * t + z[:, 0] + rng.normal(0, 0.5, 150)
    json.dumps(positivity_weighted(y_c, t, z, weights="overlap"))
    df_c = pd.DataFrame({"y": y_c, "t": t, "z0": z[:, 0], "z1": z[:, 1]})
    json.dumps(estimate_effect(df_c, "y", "t", ["z0", "z1"], method="aipw"))
    json.dumps(iv_slope(df_c, "y", "z0", "t", controls=["z1"]))
    json.dumps(combine_estimates([-0.2, -0.3, -0.25, -0.28, -0.22], [0.04, 0.05, 0.03, 0.04, 0.05]))
    json.dumps(equivalence(-0.24, 0.03, -0.26, 0.03, margin=0.10))
