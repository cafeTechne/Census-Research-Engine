# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 285: Small-area occupational & essential-worker exposure screen.

Combines high-contact/outdoor-labor workforce share, uninsured worker share,
and overcrowded-housing share into an occupational health priority index (0-100)
with 80-replicate ACS SDR standard errors and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90


def _norm_share(arr: np.ndarray, *, is_percent: Optional[bool] = None) -> np.ndarray:
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return arr
    mx = float(np.nanmax(finite))
    if mx > 100.5:
        raise ValueError(f"share column appears to contain raw counts (max={mx:.2f} > 100); pass 0-1 or 0-100 shares")
    use_pct = (mx > 1.5) if is_percent is None else bool(is_percent)
    if use_pct:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def _rep_cols(frame: pd.DataFrame, col: str) -> Optional[List[str]]:
    reps = [f"{col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    return reps if all(r in frame.columns for r in reps) else None


def essential_workforce_exposure_screen(
    frame: pd.DataFrame,
    workforce_pop_col: str,
    high_exposure_share_col: str,
    uninsured_col: str,
    crowding_col: str,
    *,
    id_col: str = "geoid",
    weights: Tuple[float, float, float] = (0.45, 0.30, 0.25),
    cv_threshold: float = 0.30,
    percent: Optional[bool] = None,
) -> Dict[str, Any]:
    """Rank small areas by occupational & household-crowding exposure risk with SDR SEs."""
    req = [workforce_pop_col, high_exposure_share_col, uninsured_col, crowding_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[workforce_pop_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w_exp, w_unins, w_crowd = [float(x) for x in weights]
    s = w_exp + w_unins + w_crowd
    if s <= 0:
        raise ValueError("weights must sum to a positive value")
    w_exp, w_unins, w_crowd = w_exp / s, w_unins / s, w_crowd / s

    wpop = df[workforce_pop_col].to_numpy(dtype=float, copy=True)
    raw_hexp = df[high_exposure_share_col].to_numpy(dtype=float, copy=True)
    raw_unins = df[uninsured_col].to_numpy(dtype=float, copy=True)
    raw_crowd = df[crowding_col].to_numpy(dtype=float, copy=True)
    if percent is None:
        joint_max = max(
            (float(np.nanmax(a[np.isfinite(a)])) for a in (raw_hexp, raw_unins, raw_crowd) if np.isfinite(a).any()),
            default=0.0,
        )
        is_pct = joint_max > 1.5
    else:
        is_pct = bool(percent)
    hexp = _norm_share(raw_hexp, is_percent=is_pct)
    unins = _norm_share(raw_unins, is_percent=is_pct)
    crowd = _norm_share(raw_crowd, is_percent=is_pct)

    score = 100.0 * (w_exp * hexp + w_unins * unins + w_crowd * crowd)
    est_exposed_workers = wpop * hexp

    r_hexp = _rep_cols(df, high_exposure_share_col)
    r_unins = _rep_cols(df, uninsured_col)
    r_crowd = _rep_cols(df, crowding_col)
    if r_hexp and r_unins and r_crowd:
        m_hexp = _norm_share(df[r_hexp].to_numpy(dtype=float, copy=True), is_percent=is_pct)
        m_unins = _norm_share(df[r_unins].to_numpy(dtype=float, copy=True), is_percent=is_pct)
        m_crowd = _norm_share(df[r_crowd].to_numpy(dtype=float, copy=True), is_percent=is_pct)
        r_score = 100.0 * (w_exp * m_hexp + w_unins * m_unins + w_crowd * m_crowd)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    high_risk = score >= 35.0

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "workforce_population": wpop.astype(int),
            "est_high_exposure_workers": np.round(est_exposed_workers, 1),
            "exposure_risk_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "high_risk": high_risk.astype(bool),
        }
    ).sort_values("exposure_risk_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "workforce_weighted_mean_score": round(float(np.average(score, weights=wpop)), 2),
        "n_high_risk_areas": int(table["high_risk"].sum()),
        "total_est_high_exposure_workers": int(round(float(est_exposed_workers.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory occupational & essential-worker exposure screen with CV reliability gating.",
    }
