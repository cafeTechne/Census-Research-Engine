# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 311: Small-area overdose harm-reduction & naloxone distribution priority screen.

Pairs stabilized overdose mortality rates (per 100k) with rurality, uninsured
share, and hospital distance (km) to prioritize naloxone and harm-reduction
outreach without ever emitting raw small cell counts 1-9.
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


def harm_reduction_priority_screen(
    frame: pd.DataFrame,
    population_col: str,
    overdose_rate_100k_col: str,
    uninsured_col: str,
    hospital_distance_km_col: str,
    *,
    rural_col: Optional[str] = None,
    id_col: str = "geoid",
    remote_distance_km: float = 35.0,
    weights: Tuple[float, float, float, float] = (0.45, 0.20, 0.25, 0.10),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for naloxone & overdose harm-reduction resource allocation."""
    if remote_distance_km <= 0 or not np.isfinite(remote_distance_km):
        raise ValueError("remote_distance_km must be finite and positive")

    req = [population_col, overdose_rate_100k_col, uninsured_col, hospital_distance_km_col]
    if rural_col is not None:
        req.append(rural_col)
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[population_col] > 0)
        & (work[overdose_rate_100k_col] >= 0)
        & (work[hospital_distance_km_col] >= 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w_od, w_un, w_dist, w_ru = [float(x) for x in weights]
    if rural_col is None:
        s = w_od + w_un + w_dist
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_od, w_un, w_dist, w_ru = w_od / s, w_un / s, w_dist / s, 0.0
    else:
        s = w_od + w_un + w_dist + w_ru
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_od, w_un, w_dist, w_ru = w_od / s, w_un / s, w_dist / s, w_ru / s

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    od_rate = df[overdose_rate_100k_col].to_numpy(dtype=float, copy=True)
    od_pct = pd.Series(od_rate).rank(pct=True).to_numpy(dtype=float, copy=True)
    unins = _norm_share(df[uninsured_col].to_numpy(dtype=float, copy=True))
    dist_km = df[hospital_distance_km_col].to_numpy(dtype=float, copy=True)
    dist_comp = np.clip(dist_km / float(remote_distance_km), 0.0, 1.0)
    rural = (
        (df[rural_col].to_numpy(dtype=float, copy=True) > 0.5).astype(float)
        if rural_col is not None
        else np.zeros(len(df), dtype=float)
    )

    score = 100.0 * (w_od * od_pct + w_un * unins + w_dist * dist_comp + w_ru * rural)

    r_un = _rep_cols(df, uninsured_col)
    if r_un:
        m_un = _norm_share(df[r_un].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (
            w_od * od_pct[:, None]
            + w_un * m_un
            + w_dist * dist_comp[:, None]
            + w_ru * rural[:, None]
        )
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    urgent_naloxone = (od_pct >= 0.70) & ((dist_km >= 25.0) | (unins >= 0.15))

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "overdose_rate_100k": np.round(od_rate, 2),
            "hospital_distance_km": np.round(dist_km, 2),
            "harm_reduction_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "urgent_naloxone_priority": urgent_naloxone.astype(bool),
        }
    ).sort_values("harm_reduction_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "n_urgent_naloxone_priority": int(urgent_naloxone.sum()),
        "urgent_priority_population": int(round(float(pop[urgent_naloxone].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory overdose harm-reduction & naloxone distribution priority screen. Raw small counts 1-9 are never emitted.",
    }
