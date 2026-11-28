# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 280: Regional Price Parity (RPP) & real purchasing-power gap diagnostic.

Adjusts nominal small-area median household income by BEA-style Regional Price
Parities (base 100) to compare nominal vs. real purchasing-power inequality
(weighted Gini, P90/P10 ratio), propagate ACS 80-replicate SDR standard errors,
and flag communities experiencing a hidden cost-of-living squeeze.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90


def _weighted_gini(values: np.ndarray, weights: np.ndarray) -> float:
    order = np.argsort(values)
    v = values[order]
    w = weights[order]
    total_w = float(np.sum(w))
    mean_v = float(np.sum(v * w) / total_w) if total_w > 0 else 0.0
    if mean_v <= 0 or total_w <= 0:
        return float("nan")
    cum_w = np.cumsum(w) / total_w
    cum_vw = np.cumsum(v * w) / (total_w * mean_v)
    cum_w_prev = np.concatenate(([0.0], cum_w[:-1]))
    cum_vw_prev = np.concatenate(([0.0], cum_vw[:-1]))
    area = float(np.sum((cum_w - cum_w_prev) * (cum_vw + cum_vw_prev) / 2.0))
    return float(max(0.0, min(1.0, 1.0 - 2.0 * area)))


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    order = np.argsort(values)
    v = values[order]
    w = weights[order]
    cdf = (np.cumsum(w) - 0.5 * w) / np.sum(w)
    return float(np.interp(q, cdf, v))


def real_purchasing_power_gap(
    frame: pd.DataFrame,
    income_col: str,
    rpp_col: str,
    population_col: str,
    *,
    id_col: str = "geoid",
    low_real_income_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Compare nominal vs. RPP-adjusted real household income across small areas."""
    req = [income_col, rpp_col, population_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[income_col] > 0)
        & (work[rpp_col] > 0)
        & (work[population_col] > 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) < 3:
        raise ValueError(f"need at least 3 valid areas, got {len(df)}")

    nom = df[income_col].to_numpy(dtype=float, copy=True)
    rpp = df[rpp_col].to_numpy(dtype=float, copy=True)
    pop = df[population_col].to_numpy(dtype=float, copy=True)
    real_inc = nom * (100.0 / rpp)

    nom_mean = float(np.average(nom, weights=pop))
    real_mean = float(np.average(real_inc, weights=pop))
    nom_gini = _weighted_gini(nom, pop)
    real_gini = _weighted_gini(real_inc, pop)
    nom_p90_p10 = _weighted_quantile(nom, pop, 0.90) / max(_weighted_quantile(nom, pop, 0.10), 1e-6)
    real_p90_p10 = _weighted_quantile(real_inc, pop, 0.90) / max(_weighted_quantile(real_inc, pop, 0.10), 1e-6)

    nom_med = _weighted_quantile(nom, pop, 0.50)
    real_med = _weighted_quantile(real_inc, pop, 0.50)
    hidden_squeeze = (nom >= nom_med) & (real_inc < real_med)

    reps = [f"{income_col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    has_reps = all(r in df.columns for r in reps)
    if has_reps:
        rep_nom = df[reps].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float, copy=True)
        rep_real = rep_nom * (100.0 / rpp[:, None])
        diff = rep_real - real_inc[:, None]
        real_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        rep_ginis = np.array([_weighted_gini(rep_real[:, j], pop) for j in range(REPLICATE_COUNT)], dtype=float)
        gini_se = float(np.sqrt((4.0 / float(REPLICATE_COUNT)) * np.sum((rep_ginis - real_gini) ** 2)))
        se_method = "acs_80_replicate_sdr"
    else:
        real_se = np.full(len(df), np.nan, dtype=float)
        gini_se = float("nan")
        se_method = "none"

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    out = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "nominal_income": np.round(nom, 2),
            "rpp": np.round(rpp, 2),
            "real_income": np.round(real_inc, 2),
            "real_income_se": np.round(real_se, 2),
            "real_ci_lower_90": np.round(np.maximum(real_inc - Z90 * real_se, 0.0), 2),
            "real_ci_upper_90": np.round(real_inc + Z90 * real_se, 2),
            "purchasing_power_delta": np.round(real_inc - nom, 2),
            "hidden_col_squeeze": hidden_squeeze.astype(bool),
        }
    ).sort_values("real_income", ascending=True).reset_index(drop=True)

    below_thresh_pop: Optional[int] = None
    if low_real_income_threshold is not None:
        below_thresh_pop = int(round(float(pop[real_inc < float(low_real_income_threshold)].sum())))

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "se_method": se_method,
        "nominal_weighted_mean": round(nom_mean, 2),
        "real_weighted_mean": round(real_mean, 2),
        "nominal_gini": round(nom_gini, 4),
        "real_gini": round(real_gini, 4),
        "real_gini_se": round(gini_se, 4) if np.isfinite(gini_se) else None,
        "gini_change_after_rpp": round(real_gini - nom_gini, 4),
        "nominal_p90_p10": round(nom_p90_p10, 3),
        "real_p90_p10": round(real_p90_p10, 3),
        "n_hidden_col_squeeze_areas": int(hidden_squeeze.sum()),
        "hidden_col_squeeze_population": int(round(float(pop[hidden_squeeze].sum()))),
        "population_below_real_threshold": below_thresh_pop,
        "table": out,
        "validated": False,
        "note": "Exploratory BEA-RPP real purchasing-power comparison across small areas.",
    }
