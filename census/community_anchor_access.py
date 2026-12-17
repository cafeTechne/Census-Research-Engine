# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 287: Small-area public-library & community-anchor digital-inclusion access screen.

Combines Haversine distance to nearest public library / community anchor with
no-broadband share and poverty share to prioritize digital-inclusion hubs and
mobile/branch outreach, with 80-replicate SDR SEs and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90

_EARTH_RADIUS_KM = 6371.0088


def _haversine_min_km(
    lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    r_lat1 = np.radians(lat1)[:, None]
    r_lon1 = np.radians(lon1)[:, None]
    r_lat2 = np.radians(lat2)[None, :]
    r_lon2 = np.radians(lon2)[None, :]
    dlat = r_lat2 - r_lat1
    dlon = r_lon2 - r_lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(r_lat1) * np.cos(r_lat2) * np.sin(dlon / 2.0) ** 2
    dist = 2.0 * _EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    idx = np.argmin(dist, axis=1)
    return dist[np.arange(len(lat1)), idx], idx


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


def community_anchor_access_screen(
    area_frame: pd.DataFrame,
    anchor_frame: pd.DataFrame,
    *,
    area_id_col: str = "geoid",
    area_lat_col: str = "lat",
    area_lon_col: str = "lon",
    population_col: str = "population",
    no_broadband_col: str = "no_broadband",
    poverty_col: str = "poverty",
    anchor_id_col: str = "anchor_id",
    anchor_lat_col: str = "lat",
    anchor_lon_col: str = "lon",
    desert_distance_km: float = 15.0,
    weights: Tuple[float, float, float] = (0.40, 0.35, 0.25),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Score communities for public-library / digital-inclusion hub investment."""
    if desert_distance_km <= 0 or not np.isfinite(desert_distance_km):
        raise ValueError("desert_distance_km must be finite and positive")

    req_area = [area_lat_col, area_lon_col, population_col, no_broadband_col, poverty_col]
    missing_a = [c for c in req_area if c not in area_frame.columns]
    if missing_a:
        raise ValueError(f"area_frame missing columns: {missing_a}")
    missing_anc = [c for c in (anchor_lat_col, anchor_lon_col) if c not in anchor_frame.columns]
    if missing_anc:
        raise ValueError(f"anchor_frame missing columns: {missing_anc}")

    adf = area_frame.copy()
    for c in req_area:
        adf[c] = pd.to_numeric(adf[c], errors="coerce")
    adf = adf.dropna(subset=req_area)
    adf = adf[adf[population_col] > 0].reset_index(drop=True)
    if len(adf) == 0:
        raise ValueError("no valid areas after filtering missing values")

    fdf = anchor_frame.copy()
    for c in (anchor_lat_col, anchor_lon_col):
        fdf[c] = pd.to_numeric(fdf[c], errors="coerce")
    fdf = fdf.dropna(subset=[anchor_lat_col, anchor_lon_col]).reset_index(drop=True)
    if len(fdf) == 0:
        raise ValueError("no valid community anchors")

    w_bb, w_dist, w_pov = [float(x) for x in weights]
    s = w_bb + w_dist + w_pov
    if s <= 0:
        raise ValueError("weights must sum to a positive value")
    w_bb, w_dist, w_pov = w_bb / s, w_dist / s, w_pov / s

    min_km, near_idx = _haversine_min_km(
        adf[area_lat_col].to_numpy(dtype=float, copy=True),
        adf[area_lon_col].to_numpy(dtype=float, copy=True),
        fdf[anchor_lat_col].to_numpy(dtype=float, copy=True),
        fdf[anchor_lon_col].to_numpy(dtype=float, copy=True),
    )
    pop = adf[population_col].to_numpy(dtype=float, copy=True)
    no_bb = _norm_share(adf[no_broadband_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(adf[poverty_col].to_numpy(dtype=float, copy=True))
    dist_comp = np.clip(min_km / float(desert_distance_km), 0.0, 1.0)

    score = 100.0 * (w_bb * no_bb + w_dist * dist_comp + w_pov * pov)

    rep_bb = _rep_cols(adf, no_broadband_col)
    rep_pov = _rep_cols(adf, poverty_col)
    if rep_bb and rep_pov:
        r_bb = _norm_share(adf[rep_bb].to_numpy(dtype=float, copy=True))
        r_pov = _norm_share(adf[rep_pov].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_bb * r_bb + w_dist * dist_comp[:, None] + w_pov * r_pov)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(adf), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    anchor_desert = min_km > float(desert_distance_km)

    area_ids = (
        adf[area_id_col].astype(str).tolist()
        if area_id_col in adf.columns
        else [str(i) for i in range(len(adf))]
    )
    anchor_ids = (
        fdf[anchor_id_col].astype(str).tolist()
        if anchor_id_col in fdf.columns
        else [f"anchor_{i}" for i in range(len(fdf))]
    )
    table = pd.DataFrame(
        {
            area_id_col: area_ids,
            "population": pop.astype(int),
            "nearest_anchor": [anchor_ids[int(i)] for i in near_idx],
            "nearest_anchor_km": np.round(min_km, 2),
            "anchor_desert": anchor_desert.astype(bool),
            "inclusion_priority_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
        }
    ).sort_values("inclusion_priority_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "n_anchors": int(len(fdf)),
        "se_method": se_method,
        "pop_weighted_mean_distance_km": round(float(np.average(min_km, weights=pop)), 2),
        "n_anchor_desert_areas": int(anchor_desert.sum()),
        "anchor_desert_population": int(round(float(pop[anchor_desert].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory public-library & community-anchor digital-inclusion priority screen.",
    }
