# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 283: Small-area childhood lead-paint & older-housing hazard screen.

Combines pre-1980 (and optional pre-1960) housing stock share (ACS B25034),
under-6 child population, and poverty share into a 0-100 lead-remediation
priority score with 80-replicate SDR standard errors and CV reliability gating.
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


def lead_hazard_priority_screen(
    frame: pd.DataFrame,
    under6_pop_col: str,
    pre1980_housing_col: str,
    poverty_col: str,
    *,
    pre1960_housing_col: Optional[str] = None,
    id_col: str = "geoid",
    weights: Tuple[float, float, float] = (0.45, 0.25, 0.30),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for childhood lead-remediation outreach with SDR SEs and CV gating.

    ``weights`` corresponds to ``(pre1980_housing, pre1960_housing, poverty)``.
    If ``pre1960_housing_col`` is omitted, ``pre1980_housing`` and ``poverty``
    weights are renormalized to sum to 1.
    """
    req = [under6_pop_col, pre1980_housing_col, poverty_col]
    if pre1960_housing_col is not None:
        req.append(pre1960_housing_col)
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[under6_pop_col] >= 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w80, w60, wpov = [float(x) for x in weights]
    if pre1960_housing_col is None:
        s = w80 + wpov
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w80, w60, wpov = w80 / s, 0.0, wpov / s
    else:
        s = w80 + w60 + wpov
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w80, w60, wpov = w80 / s, w60 / s, wpov / s

    u6 = df[under6_pop_col].to_numpy(dtype=float, copy=True)
    p80 = _norm_share(df[pre1980_housing_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))
    p60 = (
        _norm_share(df[pre1960_housing_col].to_numpy(dtype=float, copy=True))
        if pre1960_housing_col is not None
        else np.zeros(len(df), dtype=float)
    )

    score = 100.0 * (w80 * p80 + w60 * p60 + wpov * pov)
    est_children_pre1980 = u6 * p80

    rep_80 = _rep_cols(df, pre1980_housing_col)
    rep_pov = _rep_cols(df, poverty_col)
    rep_60 = _rep_cols(df, pre1960_housing_col) if pre1960_housing_col is not None else None
    has_reps = bool(rep_80 and rep_pov and (pre1960_housing_col is None or rep_60))
    if has_reps and rep_80 and rep_pov:
        r80 = _norm_share(df[rep_80].to_numpy(dtype=float, copy=True))
        rpov = _norm_share(df[rep_pov].to_numpy(dtype=float, copy=True))
        r60 = (
            _norm_share(df[rep_60].to_numpy(dtype=float, copy=True))
            if rep_60 is not None
            else np.zeros_like(r80)
        )
        r_score = 100.0 * (w80 * r80 + w60 * r60 + wpov * rpov)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    high_priority = score >= 50.0

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "under6_population": u6.astype(int),
            "est_under6_in_pre1980_housing": np.round(est_children_pre1980, 1),
            "lead_hazard_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "high_priority": high_priority.astype(bool),
        }
    ).sort_values("lead_hazard_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "n_high_priority": int(table["high_priority"].sum()),
        "total_est_under6_in_pre1980_housing": int(round(float(est_children_pre1980.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory childhood lead-hazard remediation priority screen with CV reliability gating.",
    }
