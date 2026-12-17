# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 309: Small-area broadband-to-telehealth & chronic-disease dual-gap screen.

Pairs chronic-disease burden (e.g., diabetes/cardiovascular prevalence or
mortality rate) with no-broadband share and primary-care facility distance (km)
to prioritize mobile clinics and satellite telehealth hubs with 80-replicate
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
    if float(np.nanmax(finite)) > 1.5:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def _rep_cols(frame: pd.DataFrame, col: str) -> Optional[List[str]]:
    reps = [f"{col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    return reps if all(r in frame.columns for r in reps) else None


def telehealth_chronic_dual_gap_screen(
    frame: pd.DataFrame,
    population_col: str,
    chronic_burden_col: str,
    no_broadband_col: str,
    care_distance_km_col: str,
    *,
    id_col: str = "geoid",
    remote_distance_km: float = 35.0,
    weights: Tuple[float, float, float] = (0.40, 0.35, 0.25),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Identify dual-gap communities with high chronic burden and telehealth/distance barriers."""
    if remote_distance_km <= 0 or not np.isfinite(remote_distance_km):
        raise ValueError("remote_distance_km must be finite and positive")

    req = [population_col, chronic_burden_col, no_broadband_col, care_distance_km_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[population_col] > 0)
        & (work[chronic_burden_col] >= 0)
        & (work[care_distance_km_col] >= 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    w_ch, w_bb, w_dist = (ws / ws.sum()).tolist()

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    chron_pct = pd.Series(df[chronic_burden_col].to_numpy(dtype=float, copy=True)).rank(pct=True).to_numpy(dtype=float, copy=True)
    no_bb = _norm_share(df[no_broadband_col].to_numpy(dtype=float, copy=True))
    dist_km = df[care_distance_km_col].to_numpy(dtype=float, copy=True)
    dist_comp = np.clip(dist_km / float(remote_distance_km), 0.0, 1.0)

    score = 100.0 * (w_ch * chron_pct + w_bb * no_bb + w_dist * dist_comp)

    r_bb = _rep_cols(df, no_broadband_col)
    if r_bb:
        m_bb = _norm_share(df[r_bb].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_ch * chron_pct[:, None] + w_bb * m_bb + w_dist * dist_comp[:, None])
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    dual_gap = (chron_pct >= 0.70) & ((no_bb >= 0.20) | (dist_km >= float(remote_distance_km)))

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "chronic_burden_pct": np.round(100.0 * chron_pct, 1),
            "care_distance_km": np.round(dist_km, 2),
            "dual_gap_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "dual_gap_priority": dual_gap.astype(bool),
        }
    ).sort_values("dual_gap_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "n_dual_gap_priority": int(dual_gap.sum()),
        "dual_gap_population": int(round(float(pop[dual_gap].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory chronic-disease & telehealth/distance dual-gap priority screen.",
    }
