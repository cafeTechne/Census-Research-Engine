# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 284: Small-area emergency-preparedness & evacuation vulnerability screen.

Combines zero-vehicle households, mobile-home/vulnerable-structure share,
elderly living-alone share, disability share, and optional limited-English-
proficiency (LEP) share into a 0-100 disaster-evacuation priority index with
80-replicate ACS SDR standard errors and CV reliability gating.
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


def evacuation_vulnerability_screen(
    frame: pd.DataFrame,
    population_col: str,
    no_vehicle_col: str,
    mobile_home_col: str,
    elderly_alone_col: str,
    disability_col: str,
    *,
    lep_col: Optional[str] = None,
    id_col: str = "geoid",
    weights: Tuple[float, float, float, float, float] = (0.30, 0.20, 0.20, 0.20, 0.10),
    cv_threshold: float = 0.30,
    percent: Optional[bool] = None,
) -> Dict[str, Any]:
    """Rank small areas for disaster-evacuation assistance with SDR SEs and CV gating."""
    req = [population_col, no_vehicle_col, mobile_home_col, elderly_alone_col, disability_col]
    if lep_col is not None:
        req.append(lep_col)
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

    w_veh, w_mob, w_eld, w_dis, w_lep = [float(x) for x in weights]
    if lep_col is None:
        s = w_veh + w_mob + w_eld + w_dis
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_veh, w_mob, w_eld, w_dis, w_lep = w_veh / s, w_mob / s, w_eld / s, w_dis / s, 0.0
    else:
        s = w_veh + w_mob + w_eld + w_dis + w_lep
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_veh, w_mob, w_eld, w_dis, w_lep = (
            w_veh / s,
            w_mob / s,
            w_eld / s,
            w_dis / s,
            w_lep / s,
        )

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    share_cols = [no_vehicle_col, mobile_home_col, elderly_alone_col, disability_col]
    if lep_col is not None:
        share_cols.append(lep_col)
    raw_map = {c: df[c].to_numpy(dtype=float, copy=True) for c in share_cols}
    if percent is None:
        joint_max = max(
            (float(np.nanmax(a[np.isfinite(a)])) for a in raw_map.values() if np.isfinite(a).any()),
            default=0.0,
        )
        is_pct = joint_max > 1.5
    else:
        is_pct = bool(percent)
    veh = _norm_share(raw_map[no_vehicle_col], is_percent=is_pct)
    mob = _norm_share(raw_map[mobile_home_col], is_percent=is_pct)
    eld = _norm_share(raw_map[elderly_alone_col], is_percent=is_pct)
    dis = _norm_share(raw_map[disability_col], is_percent=is_pct)
    lep = (
        _norm_share(raw_map[lep_col], is_percent=is_pct)
        if lep_col is not None
        else np.zeros(len(df), dtype=float)
    )

    score = 100.0 * (w_veh * veh + w_mob * mob + w_eld * eld + w_dis * dis + w_lep * lep)

    rep_map = {c: _rep_cols(df, c) for c in share_cols}
    if all(rep_map.values()):
        r_veh = _norm_share(df[rep_map[no_vehicle_col]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
        r_mob = _norm_share(df[rep_map[mobile_home_col]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
        r_eld = _norm_share(df[rep_map[elderly_alone_col]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
        r_dis = _norm_share(df[rep_map[disability_col]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
        r_lep = (
            _norm_share(df[rep_map[lep_col]].to_numpy(dtype=float, copy=True), is_percent=is_pct)  # type: ignore[index]
            if lep_col is not None
            else np.zeros_like(r_veh)
        )
        r_score = 100.0 * (w_veh * r_veh + w_mob * r_mob + w_eld * r_eld + w_dis * r_dis + w_lep * r_lep)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)

    tiers = [
        "critical_evac_priority" if v >= 30.0 else ("elevated_evac_priority" if v >= 18.0 else "standard")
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
            "evacuation_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "evacuation_tier": tiers,
        }
    ).sort_values("evacuation_score", ascending=False).reset_index(drop=True)

    crit_mask = table["evacuation_tier"] == "critical_evac_priority"
    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "pop_weighted_mean_score": round(float(np.average(score, weights=pop)), 2),
        "n_critical_evac_priority": int(crit_mask.sum()),
        "critical_evac_population": int(table.loc[crit_mask, "population"].sum()),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory disaster-evacuation vulnerability screen with CV reliability gating.",
    }
