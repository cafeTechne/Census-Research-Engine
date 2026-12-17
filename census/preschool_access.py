# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 310: Small-area early-childhood preschool (ages 3-4) enrollment gap screen.

Identifies communities with low preschool enrollment (ACS B14003), high child
poverty, and high working-parent household shares for Head Start / universal
Pre-K expansion, estimating unenrolled children and propagating 80-replicate
SDR standard errors with CV reliability gating.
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


def preschool_enrollment_gap_screen(
    frame: pd.DataFrame,
    age3_4_pop_col: str,
    preschool_enrolled_share_col: str,
    child_poverty_col: str,
    working_parent_col: str,
    *,
    id_col: str = "geoid",
    weights: Tuple[float, float, float] = (0.45, 0.35, 0.20),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for Head Start & Pre-K expansion with SDR SEs and CV gating."""
    req = [age3_4_pop_col, preschool_enrolled_share_col, child_poverty_col, working_parent_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[age3_4_pop_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    w_un, w_pov, w_wp = (ws / ws.sum()).tolist()

    kids34 = df[age3_4_pop_col].to_numpy(dtype=float, copy=True)
    enrolled = _norm_share(df[preschool_enrolled_share_col].to_numpy(dtype=float, copy=True))
    unenrolled = 1.0 - enrolled
    cpov = _norm_share(df[child_poverty_col].to_numpy(dtype=float, copy=True))
    wpar = _norm_share(df[working_parent_col].to_numpy(dtype=float, copy=True))

    score = 100.0 * (w_un * unenrolled + w_pov * cpov + w_wp * wpar)
    est_unenrolled = kids34 * unenrolled

    r_enr = _rep_cols(df, preschool_enrolled_share_col)
    r_pov = _rep_cols(df, child_poverty_col)
    r_wp = _rep_cols(df, working_parent_col)
    if r_enr and r_pov and r_wp:
        m_un = 1.0 - _norm_share(df[r_enr].to_numpy(dtype=float, copy=True))
        m_pov = _norm_share(df[r_pov].to_numpy(dtype=float, copy=True))
        m_wp = _norm_share(df[r_wp].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_un * m_un + w_pov * m_pov + w_wp * m_wp)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    head_start_priority = (unenrolled >= 0.55) & (cpov >= 0.20)

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "age3_4_population": kids34.astype(int),
            "preschool_enrolled_pct": np.round(100.0 * enrolled, 2),
            "est_unenrolled_3_4": np.round(est_unenrolled, 1),
            "prek_expansion_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "head_start_priority": head_start_priority.astype(bool),
        }
    ).sort_values("prek_expansion_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "n_head_start_priority": int(head_start_priority.sum()),
        "total_est_unenrolled_3_4": int(round(float(est_unenrolled.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory early-childhood preschool (ages 3-4) enrollment gap screen.",
    }
