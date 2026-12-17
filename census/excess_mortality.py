# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 236: Counterfactual excess-mortality & attributable-deaths estimator.

Estimates how many deaths (and what share of total mortality) would be statistically averted
if all communities experienced the mortality rate of a benchmark reference stratum (e.g., the
lowest-poverty quintile or best-performing quartile), with Poisson/delta-method 90% CIs.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def excess_mortality_counterfactual(
    frame: pd.DataFrame,
    deaths_col: str,
    population_col: str,
    *,
    stratum_col: Optional[str] = None,
    reference_stratum: Optional[Any] = None,
    exposure_col: Optional[str] = None,
    age_group_col: Optional[str] = None,
    n_quantiles: int = 5,
    reference_low_exposure: bool = True,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute counterfactual excess deaths & population-attributable fraction (PAF) vs. a benchmark stratum.

    Supply either ``stratum_col`` + ``reference_stratum``, or ``exposure_col`` (binned into
    ``n_quantiles`` strata, using Q1 when ``reference_low_exposure=True`` else top quantile).
    When ``age_group_col`` is provided, performs indirect age-standardization using age-specific
    reference rates ``r_{ref,a} = D_{ref,a} / P_{ref,a}`` with exact Poisson/delta-method CIs.
    """
    df = frame.copy()
    df["_d"] = pd.to_numeric(df[deaths_col], errors="coerce")
    df["_p"] = pd.to_numeric(df[population_col], errors="coerce")
    df = df.dropna(subset=["_d", "_p"]).copy()
    df = df[(df["_d"] >= 0) & (df["_p"] > 0)].reset_index(drop=True)
    if df.empty:
        raise ValueError("no valid rows with non-negative deaths and positive population")

    if stratum_col is not None:
        df["_grp"] = df[stratum_col].astype(str)
        ref_label = str(reference_stratum) if reference_stratum is not None else sorted(df["_grp"].unique())[0]
    elif exposure_col is not None:
        exp = pd.to_numeric(df[exposure_col], errors="coerce")
        df = df.loc[exp.notna()].copy().reset_index(drop=True)
        exp = exp.loc[exp.notna()]
        q = pd.qcut(exp.rank(method="first"), q=int(n_quantiles), labels=[f"Q{i}" for i in range(1, int(n_quantiles) + 1)])
        df["_grp"] = q.astype(str)
        ref_label = "Q1" if reference_low_exposure else f"Q{int(n_quantiles)}"
    else:
        raise ValueError("provide either stratum_col or exposure_col")

    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    if age_group_col is not None:
        if age_group_col not in df.columns:
            raise ValueError(f"age_group_col {age_group_col!r} not found in frame")
        df["_age"] = df[age_group_col].astype(str)
        ref_age = df[df["_grp"] == ref_label].groupby("_age", as_index=False).agg(d_ref=("_d", "sum"), p_ref=("_p", "sum"))
        if ref_age.empty:
            raise ValueError(f"reference_stratum {ref_label!r} not found in data")
        ref_age["r_ref"] = ref_age["d_ref"] / ref_age["p_ref"]
        non_age = df[df["_grp"] != ref_label].groupby("_age", as_index=False).agg(d_non=("_d", "sum"), p_non=("_p", "sum"))
        merged_age = ref_age.merge(non_age, on="_age", how="left").fillna({"d_non": 0.0, "p_non": 0.0})

        # Join age-specific reference rates to every row to sum expected deaths per stratum
        df_m = df.merge(ref_age[["_age", "r_ref"]], on="_age", how="inner")
        df_m["_exp"] = df_m["_p"] * df_m["r_ref"]
        grp_sum = df_m.groupby("_grp", as_index=False).agg(
            deaths=("_d", "sum"), population=("_p", "sum"), expected=("_exp", "sum")
        )
        d_total = float(grp_sum["deaths"].sum())
        expected_at_ref = float(grp_sum["expected"].sum())
        excess_deaths = d_total - expected_at_ref
        d_non = float(merged_age["d_non"].sum())
        # Independent Poisson sums across age strata: Var(Excess) = D_non + sum_a (P_{non,a}/P_{ref,a})^2 * D_{ref,a}
        ratio_sq = (merged_age["p_non"].to_numpy(float) / merged_age["p_ref"].to_numpy(float)) ** 2
        d_ref_arr = merged_age["d_ref"].to_numpy(float)
        var_excess = d_non + float(np.sum(ratio_sq * d_ref_arr))
        se_excess = float(np.sqrt(max(var_excess, 1e-12)))

        paf = excess_deaths / d_total if d_total > 0 else float("nan")
        if d_total > 0:
            # PAF = 1 - E / D_total; delta method wrt independent D_ref_a and D_non
            c_a = 1.0 + merged_age["p_non"].to_numpy(float) / merged_age["p_ref"].to_numpy(float)
            # d(PAF)/d(D_ref_a) = -(c_a * D_total - E) / D_total^2; d(PAF)/d(D_non) = E / D_total^2
            dp_dref_a = -(c_a * d_total - expected_at_ref) / (d_total ** 2)
            dp_dnon = expected_at_ref / (d_total ** 2)
            var_paf = float(np.sum((dp_dref_a ** 2) * d_ref_arr)) + (dp_dnon ** 2) * d_non
            se_paf = float(np.sqrt(max(var_paf, 1e-12)))
        else:
            se_paf = float("nan")

        r_ref_crude = float(ref_age["d_ref"].sum() / ref_age["p_ref"].sum())
        grp_sum["rate_per_100k"] = np.round(100_000.0 * grp_sum["deaths"] / grp_sum["population"], 3)
        grp_sum["smr"] = np.round(np.where(grp_sum["expected"] > 0, grp_sum["deaths"] / np.where(grp_sum["expected"] > 0, grp_sum["expected"], 1.0), np.nan), 4)
        ex_raw = np.round(grp_sum["deaths"] - grp_sum["expected"], 2)
        grp_sum["excess_deaths"] = np.where(np.abs(ex_raw) < 1e-12, 0.0, ex_raw)
        return {
            "ok": True,
            "standardization": "indirect_age_standardized",
            "age_group_col": age_group_col,
            "n_age_groups": int(len(ref_age)),
            "reference_stratum": ref_label,
            "reference_rate_per_100k": round(r_ref_crude * 100_000.0, 3),
            "total_deaths": round(d_total, 2),
            "expected_at_reference": round(expected_at_ref, 2),
            "smr": round(d_total / expected_at_ref, 4) if expected_at_ref > 0 else None,
            "excess_deaths": round(excess_deaths, 2),
            "excess_deaths_se": round(se_excess, 2),
            "excess_deaths_ci": [round(excess_deaths - zcrit * se_excess, 2), round(excess_deaths + zcrit * se_excess, 2)],
            "attributable_fraction_pct": round(100.0 * paf, 2) if np.isfinite(paf) else None,
            "attributable_fraction_ci_pct": (
                [round(100.0 * (paf - zcrit * se_paf), 2), round(100.0 * (paf + zcrit * se_paf), 2)]
                if np.isfinite(se_paf) else None
            ),
            "confidence_level": float(confidence_level),
            "by_stratum": grp_sum.rename(columns={"_grp": "stratum"}).to_dict(orient="records"),
            "validated": False,
            "note": (
                "Indirect age-standardized counterfactual excess-mortality decomposition vs. benchmark stratum "
                "(exact Poisson/delta-method CI); controls for age-structure differences across strata."
            ),
        }

    grp_sum = df.groupby("_grp", as_index=False).agg(deaths=("_d", "sum"), population=("_p", "sum"))
    ref_rows = grp_sum[grp_sum["_grp"] == ref_label]
    if ref_rows.empty:
        raise ValueError(f"reference_stratum {ref_label!r} not found in data")

    d_ref = float(ref_rows["deaths"].iloc[0])
    p_ref = float(ref_rows["population"].iloc[0])
    r_ref = d_ref / p_ref

    non_ref = grp_sum[grp_sum["_grp"] != ref_label]
    d_non = float(non_ref["deaths"].sum())
    p_non = float(non_ref["population"].sum())

    d_total = d_ref + d_non
    p_total = p_ref + p_non
    expected_at_ref = p_total * r_ref
    excess_deaths = d_total - expected_at_ref
    # Excess = D_non - P_non * (D_ref / P_ref); independent Poisson sums -> Var = D_non + (P_non/P_ref)^2 * D_ref
    var_excess = d_non + ((p_non / p_ref) ** 2) * d_ref
    se_excess = float(np.sqrt(max(var_excess, 1e-12)))

    paf = excess_deaths / d_total if d_total > 0 else float("nan")
    # Delta method for PAF = 1 - (P_total / P_ref) * (D_ref / D_total)
    # Using exact gradient wrt independent (D_ref, D_non):
    if d_total > 0:
        dp_dref = -(p_total / p_ref) * (d_non / (d_total ** 2))
        dp_dnon = (p_total / p_ref) * (d_ref / (d_total ** 2))
        se_paf = float(np.sqrt(max((dp_dref ** 2) * d_ref + (dp_dnon ** 2) * d_non, 1e-12)))
    else:
        se_paf = float("nan")

    grp_sum["rate_per_100k"] = np.round(100_000.0 * grp_sum["deaths"] / grp_sum["population"], 3)
    ex_raw = np.round(grp_sum["deaths"] - grp_sum["population"] * r_ref, 2)
    grp_sum["excess_deaths"] = np.where(np.abs(ex_raw) < 1e-12, 0.0, ex_raw)

    return {
        "ok": True,
        "standardization": "crude",
        "reference_stratum": ref_label,
        "reference_rate_per_100k": round(r_ref * 100_000.0, 3),
        "total_deaths": round(d_total, 2),
        "expected_at_reference": round(expected_at_ref, 2),
        "excess_deaths": round(excess_deaths, 2),
        "excess_deaths_se": round(se_excess, 2),
        "excess_deaths_ci": [round(excess_deaths - zcrit * se_excess, 2), round(excess_deaths + zcrit * se_excess, 2)],
        "attributable_fraction_pct": round(100.0 * paf, 2) if np.isfinite(paf) else None,
        "attributable_fraction_ci_pct": (
            [round(100.0 * (paf - zcrit * se_paf), 2), round(100.0 * (paf + zcrit * se_paf), 2)]
            if np.isfinite(se_paf) else None
        ),
        "confidence_level": float(confidence_level),
        "by_stratum": grp_sum.rename(columns={"_grp": "stratum"}).to_dict(orient="records"),
        "validated": False,
        "note": (
            "Descriptive counterfactual excess-mortality decomposition vs. benchmark stratum (Poisson delta-method CI); "
            "represents statistical disparity, not a direct causal intervention effect without confounding adjustment."
        ),
    }
