# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 215 tests: Sant'Anna-Zhao Doubly-Robust Clustered DiD and Unified 80-Replicate PUMS Aggregator."""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

import mcp_server
from census.did import doubly_robust_did
from census.poverty_severity import fgt_poverty_severity
from census.pums_aggregate import aggregate_pums_to_areas, fgt_pums_exact


def test_doubly_robust_did_removes_compositional_confounding_and_clusters_se(tmp_path):
    rng = np.random.default_rng(215)
    n_clusters = 30
    units_per_cl = 20
    n = n_clusters * units_per_cl
    cl = np.repeat([f"ST{i:02d}" for i in range(n_clusters)], units_per_cl)

    # Strong baseline covariate confounding: high-X units are more likely treated AND have steeper secular trend
    x = rng.normal(0.0, 1.0, size=n)
    cl_treat_prob = 1.0 / (1.0 + np.exp(-0.8 * np.repeat(rng.normal(0, 1, n_clusters), units_per_cl)))
    p_treat = 1.0 / (1.0 + np.exp(-(1.2 * x + 0.5 * (cl_treat_prob - 0.5))))
    d = (rng.uniform(size=n) < p_treat).astype(int)

    true_att = 1.5
    cl_shock = np.repeat(rng.normal(0.0, 0.8, size=n_clusters), units_per_cl)
    y_pre = 75.0 - 2.0 * x + rng.normal(0.0, 0.5, size=n)
    # Secular trend depends strongly on X (-2.5 * x) -> unadjusted DiD is severely negatively biased
    y_post = y_pre - 2.5 * x + true_att * d + cl_shock + rng.normal(0.0, 0.5, size=n)

    geoids = [f"{i:05d}" for i in range(n)]
    panel = pd.concat([
        pd.DataFrame({"GEOID": geoids, "Year": 2015, "y": y_pre, "d": d, "x": x, "st": cl}),
        pd.DataFrame({"GEOID": geoids, "Year": 2025, "y": y_post, "d": d, "x": x, "st": cl}),
    ], ignore_index=True)

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        res = doubly_robust_did(panel, "y", "d", 2025, covariates=["x"], cluster_col="st", confidence_level=0.90)

    assert res["ok"] is True
    assert res["n_units"] == n
    assert res["n_clusters"] == n_clusters
    # Unadjusted DiD is heavily biased downward, while DR DiD recovers true_att ~= 1.5
    assert abs(res["unadjusted_did"] - true_att) > 0.5
    assert abs(res["att_dr"] - true_att) < 0.4
    # Cluster SE widens relative to iid SE under intra-cluster shocks
    assert res["se"] > res["se_iid"]
    # Propensity IPW substantially improves covariate balance
    assert abs(res["smd_after"]["x"]) < abs(res["smd_before"]["x"])
    json.dumps(res)

    # Also verify MCP workflow wrapper
    p_csv = tmp_path / "dr_panel.csv"
    panel.to_csv(p_csv, index=False)
    r_mcp = mcp_server.doubly_robust_did_workflow(str(p_csv), "y", "d", 2025, covariates=["x"], cluster_col="st")
    assert r_mcp["ok"] is True
    assert r_mcp["att_dr"] == res["att_dr"]
    json.dumps(r_mcp)


def test_aggregate_pums_to_areas_and_fgt_pums_exact_80_rep_sdr():
    rng = np.random.default_rng(2150)
    n_rows = 600
    areas = rng.choice(["2600101", "2600102", "3900101"], size=n_rows)
    povpip = rng.choice([0, 20, 40, 75, 150, 300], size=n_rows, p=[0.10, 0.08, 0.07, 0.15, 0.30, 0.30])
    w0 = rng.uniform(50.0, 150.0, size=n_rows)
    data = {"puma": areas, "POVPIP": povpip, "PWGTP": w0}
    for r in range(1, 81):
        data[f"PWGTP{r}"] = w0 * rng.uniform(0.85, 1.15, size=n_rows)
    df = pd.DataFrame(data)

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        # 1. wide_screener format
        wide = aggregate_pums_to_areas(
            df,
            "puma",
            specs=[
                {"name": "tot", "kind": "total"},
                {"name": "pov_sh", "kind": "share", "mask": df["POVPIP"] < 100},
                {"name": "mean_povpip", "kind": "mean", "value_col": "POVPIP"},
            ],
            output_format="wide_screener",
        )
        assert len(wide) == 3
        assert "pov_sh_rep80" in wide.columns

        # 2. replicate_dict format -> feeds directly into fgt_poverty_severity
        est, reps = aggregate_pums_to_areas(
            df,
            "puma",
            specs=[
                {"name": "tot", "kind": "total"},
                {"name": "u50", "kind": "total", "mask": df["POVPIP"] < 50},
                {"name": "u99", "kind": "total", "mask": (df["POVPIP"] >= 50) & (df["POVPIP"] < 100)},
            ],
            output_format="replicate_dict",
        )
        r_fgt_br = fgt_poverty_severity(est, "puma", "tot", "u50", "u99", replicates=reps)
        assert r_fgt_br["se_basis"] == "acs_sdr_80_replicates"

        # 3. exact continuous POVPIP FGT -> strictly higher P2 than midpoint bracket due to POVPIP=0 mass
        r_fgt_ex = fgt_pums_exact(df, "puma")
        assert r_fgt_ex["ok"] is True
        assert r_fgt_ex["se_basis"] == "acs_sdr_80_replicates"
        assert abs(r_fgt_ex["mean_p0_headcount"] - r_fgt_br["mean_p0_headcount"]) < 1e-4
        assert r_fgt_ex["mean_p2_severity"] > r_fgt_br["mean_p2_severity"]

        # 4. long format
        lng = aggregate_pums_to_areas(df, "puma", specs=[{"name": "tot", "kind": "total"}], output_format="long")
        assert {"GEOID", "variable", "estimate", "moe", "rep_1", "rep_80"}.issubset(lng.columns)
