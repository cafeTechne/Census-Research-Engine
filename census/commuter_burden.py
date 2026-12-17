# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 305: Small-area public-transit job-access & commuter-burden equity screen.

Evaluates transit-vs-auto commute-time penalties, zero-vehicle worker share,
and low-wage/poverty share into a 0-100 commuter-burden equity score with
80-replicate SDR SEs and CV reliability gating.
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
    if float(np.nanmax(finite)) > 1.5:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def _rep_cols(frame: pd.DataFrame, col: str) -> Optional[List[str]]:
    reps = [f"{col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    return reps if all(r in frame.columns for r in reps) else None


def commuter_burden_equity_screen(
    frame: pd.DataFrame,
    workers_col: str,
    transit_commute_min_col: str,
    auto_commute_min_col: str,
    no_vehicle_col: str,
    low_wage_col: str,
    *,
    id_col: str = "geoid",
    severe_penalty_min: float = 30.0,
    weights: Tuple[float, float, float] = (0.40, 0.30, 0.30),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas by transit-vs-auto commute penalty and commuter equity burden."""
    req = [workers_col, transit_commute_min_col, auto_commute_min_col, no_vehicle_col, low_wage_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[workers_col] > 0)
        & (work[transit_commute_min_col] >= 0)
        & (work[auto_commute_min_col] > 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    w_pen, w_veh, w_lw = (ws / ws.sum()).tolist()

    wpop = df[workers_col].to_numpy(dtype=float, copy=True)
    t_min = df[transit_commute_min_col].to_numpy(dtype=float, copy=True)
    a_min = df[auto_commute_min_col].to_numpy(dtype=float, copy=True)
    veh = _norm_share(df[no_vehicle_col].to_numpy(dtype=float, copy=True))
    lw = _norm_share(df[low_wage_col].to_numpy(dtype=float, copy=True))

    penalty_min = np.maximum(t_min - a_min, 0.0)
    pen_comp = np.clip(penalty_min / max(float(severe_penalty_min), 1.0), 0.0, 1.0)
    score = 100.0 * (w_pen * pen_comp + w_veh * veh + w_lw * lw)

    r_veh = _rep_cols(df, no_vehicle_col)
    r_lw = _rep_cols(df, low_wage_col)
    if r_veh and r_lw:
        m_veh = _norm_share(df[r_veh].to_numpy(dtype=float, copy=True))
        m_lw = _norm_share(df[r_lw].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_pen * pen_comp[:, None] + w_veh * m_veh + w_lw * m_lw)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    high_burden = (penalty_min >= 20.0) & (score >= 40.0)

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "workers": wpop.astype(int),
            "transit_penalty_min": np.round(penalty_min, 2),
            "transit_to_auto_ratio": np.round(t_min / a_min, 2),
            "commuter_burden_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "high_commuter_burden": high_burden.astype(bool),
        }
    ).sort_values("commuter_burden_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "worker_weighted_mean_penalty_min": round(float(np.average(penalty_min, weights=wpop)), 2),
        "n_high_commuter_burden": int(high_burden.sum()),
        "high_burden_workers": int(round(float(wpop[high_burden].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory public-transit vs. auto commute-time penalty & equity screen.",
    }
