# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 289: Small-area broadband-subsidy & low-income affordability gap screen.

Identifies communities with high no-broadband and low-income/poverty shares for
lifeline / digital-equity subsidy outreach, estimating unsubscribed households
and propagating ACS 80-replicate SDR standard errors with CV reliability gating.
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


def broadband_affordability_screen(
    frame: pd.DataFrame,
    households_col: str,
    no_broadband_col: str,
    poverty_col: str,
    *,
    smartphone_only_col: Optional[str] = None,
    id_col: str = "geoid",
    weights: Tuple[float, float, float] = (0.45, 0.35, 0.20),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for broadband-affordability subsidy outreach with SDR SEs."""
    req = [households_col, no_broadband_col, poverty_col]
    if smartphone_only_col is not None:
        req.append(smartphone_only_col)
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[households_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w_bb, w_pov, w_cell = [float(x) for x in weights]
    if smartphone_only_col is None:
        s = w_bb + w_pov
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_bb, w_pov, w_cell = w_bb / s, w_pov / s, 0.0
    else:
        s = w_bb + w_pov + w_cell
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_bb, w_pov, w_cell = w_bb / s, w_pov / s, w_cell / s

    hh = df[households_col].to_numpy(dtype=float, copy=True)
    no_bb = _norm_share(df[no_broadband_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))
    cell = (
        _norm_share(df[smartphone_only_col].to_numpy(dtype=float, copy=True))
        if smartphone_only_col is not None
        else np.zeros(len(df), dtype=float)
    )

    score = 100.0 * (w_bb * no_bb + w_pov * pov + w_cell * cell)
    est_unsubscribed_hh = hh * no_bb

    r_bb = _rep_cols(df, no_broadband_col)
    r_pov = _rep_cols(df, poverty_col)
    r_cell = _rep_cols(df, smartphone_only_col) if smartphone_only_col is not None else None
    if r_bb and r_pov and (smartphone_only_col is None or r_cell):
        m_bb = _norm_share(df[r_bb].to_numpy(dtype=float, copy=True))
        m_pov = _norm_share(df[r_pov].to_numpy(dtype=float, copy=True))
        m_cell = (
            _norm_share(df[r_cell].to_numpy(dtype=float, copy=True))
            if r_cell is not None
            else np.zeros_like(m_bb)
        )
        r_score = 100.0 * (w_bb * m_bb + w_pov * m_pov + w_cell * m_cell)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    subsidy_priority = score >= 30.0

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "households": hh.astype(int),
            "est_no_broadband_households": np.round(est_unsubscribed_hh, 1),
            "affordability_gap_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "subsidy_priority": subsidy_priority.astype(bool),
        }
    ).sort_values("affordability_gap_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "hh_weighted_mean_score": round(float(np.average(score, weights=hh)), 2),
        "n_subsidy_priority": int(table["subsidy_priority"].sum()),
        "total_est_no_broadband_households": int(round(float(est_unsubscribed_hh.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory broadband-affordability & lifeline outreach screen with CV gating.",
    }
