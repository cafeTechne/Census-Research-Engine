# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 294: Small-area energy-burden & LIHEAP utility-shutoff risk index.

Computes household energy burden (annual utility cost / median income, flagging
DOE >= 6% high burden and >= 10% severe burden) alongside pre-1980 older-housing
share and poverty share into a 0-100 LIHEAP outreach score with 80-replicate
SDR standard errors and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90


def _norm_share(arr: np.ndarray) -> np.ndarray:
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return arr
    mx = float(np.nanmax(finite))
    if mx > 100.5:
        raise ValueError(f"share column appears to contain raw counts (max={mx:.2f} > 100); pass 0-1 or 0-100 shares")
    if mx > 1.5:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def _rep_cols(frame: pd.DataFrame, col: str) -> Optional[List[str]]:
    reps = [f"{col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    return reps if all(r in frame.columns for r in reps) else None


def energy_burden_liheap_screen(
    frame: pd.DataFrame,
    households_col: str,
    annual_energy_cost_col: str,
    median_income_col: str,
    pre1980_housing_col: str,
    poverty_col: str,
    *,
    id_col: str = "geoid",
    high_burden_pct: float = 6.0,
    severe_burden_pct: float = 10.0,
    weights: Tuple[float, float, float] = (0.45, 0.25, 0.30),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for LIHEAP & weatherization outreach with SDR SEs."""
    req = [households_col, annual_energy_cost_col, median_income_col, pre1980_housing_col, poverty_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[households_col] > 0)
        & (work[annual_energy_cost_col] >= 0)
        & (work[median_income_col] > 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w_eb, w_old, w_pov = [float(x) for x in weights]
    s = w_eb + w_old + w_pov
    if s <= 0:
        raise ValueError("weights must sum to a positive value")
    w_eb, w_old, w_pov = w_eb / s, w_old / s, w_pov / s

    hh = df[households_col].to_numpy(dtype=float, copy=True)
    cost = df[annual_energy_cost_col].to_numpy(dtype=float, copy=True)
    inc = df[median_income_col].to_numpy(dtype=float, copy=True)
    old = _norm_share(df[pre1980_housing_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))

    eb_pct = 100.0 * cost / inc
    eb_comp = np.clip(eb_pct / max(float(severe_burden_pct), 1.0), 0.0, 1.0)
    score = 100.0 * (w_eb * eb_comp + w_old * old + w_pov * pov)

    r_inc = _rep_cols(df, median_income_col)
    r_old = _rep_cols(df, pre1980_housing_col)
    r_pov = _rep_cols(df, poverty_col)
    if r_inc and r_old and r_pov:
        m_inc = np.maximum(df[r_inc].to_numpy(dtype=float, copy=True), 1.0)
        m_eb = np.clip((100.0 * cost[:, None] / m_inc) / max(float(severe_burden_pct), 1.0), 0.0, 1.0)
        m_old = _norm_share(df[r_old].to_numpy(dtype=float, copy=True))
        m_pov = _norm_share(df[r_pov].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_eb * m_eb + w_old * m_old + w_pov * m_pov)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    tiers = [
        "severe_energy_burden" if v >= float(severe_burden_pct)
        else ("high_energy_burden" if v >= float(high_burden_pct) else "moderate_or_low")
        for v in eb_pct
    ]

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "households": hh.astype(int),
            "energy_burden_pct": np.round(eb_pct, 2),
            "liheap_priority_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "burden_tier": tiers,
        }
    ).sort_values("liheap_priority_score", ascending=False).reset_index(drop=True)

    high_mask = table["burden_tier"].isin(["severe_energy_burden", "high_energy_burden"])
    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "hh_weighted_mean_burden_pct": round(float(np.average(eb_pct, weights=hh)), 2),
        "n_high_or_severe_burden": int(high_mask.sum()),
        "households_in_high_or_severe_burden": int(table.loc[high_mask, "households"].sum()),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory household energy-burden & LIHEAP outreach priority screen.",
    }
