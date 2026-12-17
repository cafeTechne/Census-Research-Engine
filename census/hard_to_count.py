# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 295: Small-area Census Hard-to-Count (HTC) & civic-outreach risk screen.

Combines renter share, multi-unit housing share, limited-English-proficiency
(LEP) share, poverty share, and no-broadband share into a 0-100 Hard-to-Count
outreach priority score with 80-replicate SDR SEs and CV reliability gating.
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


def hard_to_count_outreach_screen(
    frame: pd.DataFrame,
    population_col: str,
    renter_col: str,
    multi_unit_col: str,
    lep_col: str,
    poverty_col: str,
    no_broadband_col: str,
    *,
    id_col: str = "geoid",
    weights: Tuple[float, float, float, float, float] = (0.25, 0.15, 0.20, 0.20, 0.20),
    cv_threshold: float = 0.30,
    percent: Optional[bool] = None,
) -> Dict[str, Any]:
    """Rank small areas for Census & civic-outreach resource allocation with SDR SEs."""
    req = [population_col, renter_col, multi_unit_col, lep_col, poverty_col, no_broadband_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[population_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    ws = ws / ws.sum()

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    share_cols = [renter_col, multi_unit_col, lep_col, poverty_col, no_broadband_col]
    raw_arrs = [df[c].to_numpy(dtype=float, copy=True) for c in share_cols]
    if percent is None:
        joint_max = max(
            (float(np.nanmax(a[np.isfinite(a)])) for a in raw_arrs if np.isfinite(a).any()),
            default=0.0,
        )
        is_pct = joint_max > 1.5
    else:
        is_pct = bool(percent)
    arrs = [_norm_share(a, is_percent=is_pct) for a in raw_arrs]
    score = 100.0 * sum(w * a for w, a in zip(ws, arrs))

    rep_map = {c: _rep_cols(df, c) for c in share_cols}
    if all(rep_map.values()):
        r_score = 100.0 * sum(
            w * _norm_share(df[rep_map[c]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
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
    tiers = [
        "hardest_to_count" if v >= 40.0 else ("moderately_htc" if v >= 25.0 else "standard")
        for v in score
    ]

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "htc_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "htc_tier": tiers,
        }
    ).sort_values("htc_score", ascending=False).reset_index(drop=True)

    htc_mask = table["htc_tier"] == "hardest_to_count"
    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "pop_weighted_mean_htc_score": round(float(np.average(score, weights=pop)), 2),
        "n_hardest_to_count": int(htc_mask.sum()),
        "hardest_to_count_population": int(table.loc[htc_mask, "population"].sum()),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory Census Hard-to-Count (HTC) outreach priority screen with CV gating.",
    }
