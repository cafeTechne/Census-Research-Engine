# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 307: Small-area social-isolation & aging-in-place vulnerability screen.

Combines 65+ living-alone share, senior disability share, pre-1980 older-housing
share, zero-vehicle share, and no-broadband share into a 0-100 aging-in-place
priority index with 80-replicate SDR SEs and CV reliability gating.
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


def aging_in_place_vulnerability_screen(
    frame: pd.DataFrame,
    senior_pop_col: str,
    living_alone_col: str,
    disability_col: str,
    pre1980_housing_col: str,
    no_vehicle_col: str,
    no_broadband_col: str,
    *,
    id_col: str = "geoid",
    weights: Tuple[float, float, float, float, float] = (0.25, 0.25, 0.20, 0.15, 0.15),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for senior aging-in-place & home-modification support."""
    req = [senior_pop_col, living_alone_col, disability_col, pre1980_housing_col, no_vehicle_col, no_broadband_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[senior_pop_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    ws = ws / ws.sum()

    spop = df[senior_pop_col].to_numpy(dtype=float, copy=True)
    share_cols = [living_alone_col, disability_col, pre1980_housing_col, no_vehicle_col, no_broadband_col]
    arrs = [_norm_share(df[c].to_numpy(dtype=float, copy=True)) for c in share_cols]
    score = 100.0 * sum(w * a for w, a in zip(ws, arrs))
    est_alone_seniors = spop * arrs[0]

    rep_map = {c: _rep_cols(df, c) for c in share_cols}
    if all(rep_map.values()):
        r_score = 100.0 * sum(
            w * _norm_share(df[rep_map[c]].to_numpy(dtype=float, copy=True))  # type: ignore[index]
            for w, c in zip(ws, share_cols)
        )
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    high_need = score >= 35.0

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "senior_population": spop.astype(int),
            "est_seniors_living_alone": np.round(est_alone_seniors, 1),
            "aging_in_place_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "high_aging_need": high_need.astype(bool),
        }
    ).sort_values("aging_in_place_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "senior_weighted_mean_score": round(float(np.average(score, weights=spop)), 2),
        "n_high_aging_need": int(high_need.sum()),
        "total_est_seniors_living_alone": int(round(float(est_alone_seniors.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory aging-in-place & senior social-isolation priority screen.",
    }
