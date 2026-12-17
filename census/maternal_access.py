# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 278: Small-area maternal & prenatal care desert priority screen.

Combines women-of-reproductive-age (WRA) population, poverty share, uninsured
share, zero-vehicle share, and optional distance to nearest birthing/OB-GYN
facility into a 0-100 maternal-care priority score with ACS 80-replicate SDR
standard errors and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from census.variance import REPLICATE_COUNT, Z90


def _replicate_cols(frame: pd.DataFrame, col: str) -> Optional[List[str]]:
    reps = [f"{col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    return reps if all(r in frame.columns for r in reps) else None


def _sdr_se(est: np.ndarray, rep_matrix: np.ndarray) -> np.ndarray:
    diff = rep_matrix - est[:, None]
    var = (4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1)
    return np.sqrt(np.maximum(var, 0.0))


def _norm_share(arr: np.ndarray) -> np.ndarray:
    """Normalize percentage (0..100) or proportion (0..1) into [0, 1]."""
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return arr
    if float(np.nanmax(finite)) > 1.5:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def maternal_care_desert_screen(
    frame: pd.DataFrame,
    wra_pop_col: str,
    poverty_col: str,
    uninsured_col: str,
    no_vehicle_col: str,
    *,
    distance_km_col: Optional[str] = None,
    id_col: str = "geoid",
    desert_distance_km: float = 40.0,
    low_access_distance_km: float = 20.0,
    weights: Tuple[float, float, float, float] = (0.30, 0.30, 0.20, 0.20),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas by maternal/prenatal care access barriers with SDR SEs and CV gating.

    ``weights`` corresponds to ``(poverty, uninsured, no_vehicle, distance_component)``.
    If ``distance_km_col`` is omitted, the first three weights are renormalized to sum to 1.
    """
    req = [wra_pop_col, poverty_col, uninsured_col, no_vehicle_col]
    if distance_km_col is not None:
        req.append(distance_km_col)
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[wra_pop_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values and non-positive WRA population")

    w_pov, w_unins, w_noveh, w_dist = [float(x) for x in weights]
    if distance_km_col is None:
        w_sum = w_pov + w_unins + w_noveh
        if w_sum <= 0:
            raise ValueError("weights must sum to a positive value")
        w_pov, w_unins, w_noveh, w_dist = w_pov / w_sum, w_unins / w_sum, w_noveh / w_sum, 0.0
    else:
        w_sum = w_pov + w_unins + w_noveh + w_dist
        if w_sum <= 0:
            raise ValueError("weights must sum to a positive value")
        w_pov, w_unins, w_noveh, w_dist = (
            w_pov / w_sum,
            w_unins / w_sum,
            w_noveh / w_sum,
            w_dist / w_sum,
        )

    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))
    unins = _norm_share(df[uninsured_col].to_numpy(dtype=float, copy=True))
    noveh = _norm_share(df[no_vehicle_col].to_numpy(dtype=float, copy=True))
    wra = df[wra_pop_col].to_numpy(dtype=float, copy=True)

    if distance_km_col is not None:
        dist_km = np.maximum(df[distance_km_col].to_numpy(dtype=float, copy=True), 0.0)
        dist_comp = np.clip(dist_km / max(float(desert_distance_km), 1.0), 0.0, 1.0)
    else:
        dist_km = np.full(len(df), np.nan, dtype=float)
        dist_comp = np.zeros(len(df), dtype=float)

    score = 100.0 * (w_pov * pov + w_unins * unins + w_noveh * noveh + w_dist * dist_comp)

    # Propagate SDR replicate SEs if all 3 ACS share columns have 80 replicates
    rep_pov = _replicate_cols(df, poverty_col)
    rep_unins = _replicate_cols(df, uninsured_col)
    rep_noveh = _replicate_cols(df, no_vehicle_col)
    se_method = "none"
    if rep_pov and rep_unins and rep_noveh:
        r_pov = _norm_share(df[rep_pov].to_numpy(dtype=float, copy=True))
        r_unins = _norm_share(df[rep_unins].to_numpy(dtype=float, copy=True))
        r_noveh = _norm_share(df[rep_noveh].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (
            w_pov * r_pov + w_unins * r_unins + w_noveh * r_noveh + w_dist * dist_comp[:, None]
        )
        score_se = _sdr_se(score, r_score)
        se_method = "acs_80_replicate_sdr"
    else:
        # Optional direct *_se columns
        se_var = np.zeros(len(df), dtype=float)
        has_any_se = False
        for col, w in ((poverty_col, w_pov), (uninsured_col, w_unins), (no_vehicle_col, w_noveh)):
            se_col = f"{col}_se"
            if se_col in df.columns:
                has_any_se = True
                raw_se = pd.to_numeric(df[se_col], errors="coerce").fillna(0.0).to_numpy(dtype=float, copy=True)
                scale = 0.01 if float(np.nanmax(df[col].to_numpy(dtype=float, copy=True))) > 1.5 else 1.0
                se_var = se_var + ((100.0 * w * raw_se * scale) ** 2)
        if has_any_se:
            score_se = np.sqrt(se_var)
            se_method = "independent_se_columns"
        else:
            score_se = np.full(len(df), np.nan, dtype=float)

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)

    # Access tier classification
    tiers: List[str] = []
    for i in range(len(df)):
        if distance_km_col is not None:
            if dist_km[i] >= float(desert_distance_km):
                tiers.append("maternal_desert")
            elif dist_km[i] >= float(low_access_distance_km) or score[i] >= 40.0:
                tiers.append("low_access")
            else:
                tiers.append("adequate_access")
        else:
            if score[i] >= 50.0:
                tiers.append("high_barrier")
            elif score[i] >= 30.0:
                tiers.append("moderate_barrier")
            else:
                tiers.append("lower_barrier")

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    out = pd.DataFrame(
        {
            id_col: ids,
            "wra_population": wra.astype(int),
            "maternal_barrier_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "access_tier": tiers,
        }
    )
    if distance_km_col is not None:
        out["distance_km"] = np.round(dist_km, 2)

    out = out.sort_values("maternal_barrier_score", ascending=False).reset_index(drop=True)
    desert_mask = out["access_tier"].isin(["maternal_desert", "high_barrier"])
    w_mean = float(np.average(score, weights=wra))
    p_gt_median = float(
        np.mean(
            stats.norm.sf((float(np.median(score)) - score) / np.where(score_se > 0, score_se, np.nan))
        )
    ) if np.any(np.isfinite(score_se) & (score_se > 0)) else float("nan")

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "se_method": se_method,
        "wra_weighted_mean_score": round(w_mean, 2),
        "n_desert_or_high_barrier": int(desert_mask.sum()),
        "wra_in_desert_or_high_barrier": int(out.loc[desert_mask, "wra_population"].sum()),
        "n_cv_unreliable": int(out["cv_unreliable"].sum()),
        "mean_exceedance_prob_vs_median": round(p_gt_median, 4) if np.isfinite(p_gt_median) else None,
        "table": out,
        "validated": False,
        "note": "Exploratory maternal & prenatal care desert priority screen with CV reliability gating.",
    }
