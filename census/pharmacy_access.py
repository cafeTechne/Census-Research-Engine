# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 298: Small-area prescription-drug & pharmacy desert screen.

Combines Haversine distance to nearest pharmacy with elderly share, zero-vehicle
share, and poverty share into a 0-100 pharmacy-desert outreach priority index
with 80-replicate SDR standard errors and CV reliability gating.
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


def pharmacy_desert_screen(
    area_frame: pd.DataFrame,
    pharmacy_frame: pd.DataFrame,
    *,
    area_id_col: str = "geoid",
    area_lat_col: str = "lat",
    area_lon_col: str = "lon",
    population_col: str = "population",
    elderly_col: str = "elderly",
    no_vehicle_col: str = "no_vehicle",
    poverty_col: str = "poverty",
    pharmacy_id_col: str = "pharmacy_id",
    pharmacy_lat_col: str = "lat",
    pharmacy_lon_col: str = "lon",
    desert_distance_km: float = 16.0,
    weights: Tuple[float, float, float, float] = (0.35, 0.25, 0.20, 0.20),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Identify pharmacy deserts and prioritize mobile/mail-order pharmacy outreach."""
    if desert_distance_km <= 0 or not np.isfinite(desert_distance_km):
        raise ValueError("desert_distance_km must be finite and positive")

    req_a = [area_lat_col, area_lon_col, population_col, elderly_col, no_vehicle_col, poverty_col]
    missing_a = [c for c in req_a if c not in area_frame.columns]
    if missing_a:
        raise ValueError(f"area_frame missing columns: {missing_a}")
    missing_p = [c for c in (pharmacy_lat_col, pharmacy_lon_col) if c not in pharmacy_frame.columns]
    if missing_p:
        raise ValueError(f"pharmacy_frame missing columns: {missing_p}")

    adf = area_frame.copy()
    for c in req_a:
        adf[c] = pd.to_numeric(adf[c], errors="coerce")
    adf = adf.dropna(subset=req_a)
    adf = adf[adf[population_col] > 0].reset_index(drop=True)
    if len(adf) == 0:
        raise ValueError("no valid areas after filtering missing values")

    pdf = pharmacy_frame.copy()
    for c in (pharmacy_lat_col, pharmacy_lon_col):
        pdf[c] = pd.to_numeric(pdf[c], errors="coerce")
    pdf = pdf.dropna(subset=[pharmacy_lat_col, pharmacy_lon_col]).reset_index(drop=True)
    if len(pdf) == 0:
        raise ValueError("no valid pharmacies")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    w_d, w_e, w_v, w_p = (ws / ws.sum()).tolist()

    min_km, near_idx = _haversine_min_km(
        adf[area_lat_col].to_numpy(dtype=float, copy=True),
        adf[area_lon_col].to_numpy(dtype=float, copy=True),
        pdf[pharmacy_lat_col].to_numpy(dtype=float, copy=True),
        pdf[pharmacy_lon_col].to_numpy(dtype=float, copy=True),
    )
    pop = adf[population_col].to_numpy(dtype=float, copy=True)
    eld = _norm_share(adf[elderly_col].to_numpy(dtype=float, copy=True))
    veh = _norm_share(adf[no_vehicle_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(adf[poverty_col].to_numpy(dtype=float, copy=True))
    dist_comp = np.clip(min_km / float(desert_distance_km), 0.0, 1.0)

    score = 100.0 * (w_d * dist_comp + w_e * eld + w_v * veh + w_p * pov)

    r_e = _rep_cols(adf, elderly_col)
    r_v = _rep_cols(adf, no_vehicle_col)
    r_p = _rep_cols(adf, poverty_col)
    if r_e and r_v and r_p:
        m_e = _norm_share(adf[r_e].to_numpy(dtype=float, copy=True))
        m_v = _norm_share(adf[r_v].to_numpy(dtype=float, copy=True))
        m_p = _norm_share(adf[r_p].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_d * dist_comp[:, None] + w_e * m_e + w_v * m_v + w_p * m_p)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(adf), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    is_desert = min_km > float(desert_distance_km)

    area_ids = adf[area_id_col].astype(str).tolist() if area_id_col in adf.columns else [str(i) for i in range(len(adf))]
    pharm_ids = pdf[pharmacy_id_col].astype(str).tolist() if pharmacy_id_col in pdf.columns else [f"pharm_{i}" for i in range(len(pdf))]

    table = pd.DataFrame(
        {
            area_id_col: area_ids,
            "population": pop.astype(int),
            "nearest_pharmacy": [pharm_ids[int(i)] for i in near_idx],
            "nearest_pharmacy_km": np.round(min_km, 2),
            "pharmacy_desert": is_desert.astype(bool),
            "pharmacy_priority_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
        }
    ).sort_values("pharmacy_priority_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "n_pharmacies": int(len(pdf)),
        "se_method": se_method,
        "pop_weighted_mean_distance_km": round(float(np.average(min_km, weights=pop)), 2),
        "n_pharmacy_desert_areas": int(is_desert.sum()),
        "pharmacy_desert_population": int(round(float(pop[is_desert].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory Haversine pharmacy-desert outreach priority screen.",
    }
