# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 279: Rural hospital closure travel-distance & surge-load impact simulator.

Simulates removing one or more facility nodes from a Haversine catchment network
to quantify newly created healthcare deserts, population-weighted added travel
distance (km), affected residents, and neighbor-facility surge load without any
external routing API.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

_EARTH_RADIUS_KM = 6371.0088


def _haversine_matrix_km(
    lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray
) -> np.ndarray:
    """Vectorized Haversine distance matrix (km) between n1 demand points and n2 facilities."""
    r_lat1 = np.radians(lat1)[:, None]
    r_lon1 = np.radians(lon1)[:, None]
    r_lat2 = np.radians(lat2)[None, :]
    r_lon2 = np.radians(lon2)[None, :]
    dlat = r_lat2 - r_lat1
    dlon = r_lon2 - r_lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(r_lat1) * np.cos(r_lat2) * np.sin(dlon / 2.0) ** 2
    return 2.0 * _EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def simulate_facility_closure(
    demand_frame: pd.DataFrame,
    facility_frame: pd.DataFrame,
    closed_facility_ids: Sequence[str],
    *,
    area_id_col: str = "geoid",
    area_lat_col: str = "lat",
    area_lon_col: str = "lon",
    population_col: str = "population",
    facility_id_col: str = "facility_id",
    facility_lat_col: str = "lat",
    facility_lon_col: str = "lon",
    capacity_col: Optional[str] = None,
    catchment_km: float = 50.0,
    reassignment: str = "nearest",
    circuity_factor: float = 1.0,
    gravity_beta: float = 2.0,
) -> Dict[str, Any]:
    """Simulate closing specified facilities and measure travel burden & neighbor surge load.

    Parameters
    ----------
    reassignment : ``'nearest'`` (default, 100% to closest surviving hub) or ``'gravity'``
        (Huff gravity split ``capacity_j / max(d_ij, 1)^gravity_beta`` across nearby surviving hubs).
    circuity_factor : float, default ``1.0``
        Road-vs-straight-line distance multiplier (e.g., ``1.25`` urban, ``1.35`` mountainous rural).
    """
    if catchment_km <= 0 or not np.isfinite(catchment_km):
        raise ValueError("catchment_km must be finite and positive")
    if circuity_factor <= 0 or not np.isfinite(circuity_factor):
        raise ValueError("circuity_factor must be finite and positive")
    if reassignment not in ("nearest", "gravity"):
        raise ValueError("reassignment must be 'nearest' or 'gravity'")
    if gravity_beta <= 0 or not np.isfinite(gravity_beta):
        raise ValueError("gravity_beta must be finite and positive")
    closed_set = {str(x) for x in closed_facility_ids}
    if not closed_set:
        raise ValueError("closed_facility_ids must be non-empty")

    d_df = demand_frame.copy()
    for c in (area_lat_col, area_lon_col, population_col):
        d_df[c] = pd.to_numeric(d_df[c], errors="coerce")
    d_df = d_df.dropna(subset=[area_lat_col, area_lon_col, population_col])
    d_df = d_df[d_df[population_col] > 0].reset_index(drop=True)
    if len(d_df) == 0:
        raise ValueError("no valid demand areas")

    f_df = facility_frame.copy()
    for c in (facility_lat_col, facility_lon_col):
        f_df[c] = pd.to_numeric(f_df[c], errors="coerce")
    if capacity_col is not None:
        f_df[capacity_col] = pd.to_numeric(f_df[capacity_col], errors="coerce").fillna(1.0)
    f_df = f_df.dropna(subset=[facility_lat_col, facility_lon_col]).reset_index(drop=True)
    f_ids = f_df[facility_id_col].astype(str).tolist()
    open_mask = np.array([fid not in closed_set for fid in f_ids], dtype=bool)
    if not np.any(~open_mask):
        raise ValueError("none of closed_facility_ids were found in facility_frame")
    if not np.any(open_mask):
        raise ValueError("at least one facility must remain open to compute reassignment")

    d_lat = d_df[area_lat_col].to_numpy(dtype=float, copy=True)
    d_lon = d_df[area_lon_col].to_numpy(dtype=float, copy=True)
    pop = d_df[population_col].to_numpy(dtype=float, copy=True)
    f_lat = f_df[facility_lat_col].to_numpy(dtype=float, copy=True)
    f_lon = f_df[facility_lon_col].to_numpy(dtype=float, copy=True)

    dist_all = _haversine_matrix_km(d_lat, d_lon, f_lat, f_lon) * float(circuity_factor)
    base_idx = np.argmin(dist_all, axis=1)
    base_dist = dist_all[np.arange(len(d_df)), base_idx]

    open_indices = np.where(open_mask)[0]
    dist_open = dist_all[:, open_indices]
    post_local_idx = np.argmin(dist_open, axis=1)
    post_idx = open_indices[post_local_idx]
    post_dist = dist_open[np.arange(len(d_df)), post_local_idx]

    added_km = np.maximum(post_dist - base_dist, 0.0)
    affected = base_idx != post_idx
    new_desert = (base_dist <= float(catchment_km)) & (post_dist > float(catchment_km))

    area_ids = (
        d_df[area_id_col].astype(str).tolist()
        if area_id_col in d_df.columns
        else [str(i) for i in range(len(d_df))]
    )
    area_table = pd.DataFrame(
        {
            area_id_col: area_ids,
            "population": pop.astype(int),
            "baseline_facility": [f_ids[int(i)] for i in base_idx],
            "post_closure_facility": [f_ids[int(i)] for i in post_idx],
            "baseline_km": np.round(base_dist, 2),
            "post_closure_km": np.round(post_dist, 2),
            "added_km": np.round(added_km, 2),
            "affected": affected.astype(bool),
            "newly_desert": new_desert.astype(bool),
        }
    ).sort_values(["added_km", "population"], ascending=[False, False]).reset_index(drop=True)

    # Surge load at remaining open facilities
    surge_rows: List[Dict[str, Any]] = []
    caps = (
        f_df[capacity_col].to_numpy(dtype=float, copy=True)
        if capacity_col is not None
        else np.ones(len(f_df), dtype=float)
    )
    if reassignment == "gravity":
        # Huff gravity reassignment for affected areas across nearby open hubs
        open_caps = np.maximum(caps[open_indices], 1e-6)
        base_load = np.array([float(pop[base_idx == fi].sum()) for fi in open_indices], dtype=float)
        added_load = np.zeros(len(open_indices), dtype=float)
        for i in np.flatnonzero(affected):
            d_row = dist_open[i]
            cutoff = max(float(catchment_km), 2.0 * float(post_dist[i]))
            elig = d_row <= cutoff
            if not np.any(elig):
                elig[post_local_idx[i]] = True
            w = np.where(elig, open_caps / (np.maximum(d_row, 1.0) ** float(gravity_beta)), 0.0)
            w_sum = float(np.sum(w))
            if w_sum > 0:
                added_load += pop[i] * (w / w_sum)
            else:
                added_load[post_local_idx[i]] += pop[i]
        for k, fi in enumerate(open_indices):
            delta_pop = float(added_load[k])
            if delta_pop > 1e-6:
                base_pop = float(base_load[k])
                post_pop = base_pop + delta_pop
                pct_increase = (100.0 * delta_pop / base_pop) if base_pop > 0 else None
                surge_rows.append(
                    {
                        facility_id_col: f_ids[int(fi)],
                        "baseline_assigned_pop": int(round(base_pop)),
                        "post_closure_assigned_pop": int(round(post_pop)),
                        "added_pop": int(round(delta_pop)),
                        "surge_pct": round(pct_increase, 2) if pct_increase is not None else None,
                        "post_pop_per_capacity": round(post_pop / max(float(caps[int(fi)]), 1e-6), 2),
                    }
                )
    else:
        for fi in open_indices:
            base_pop = float(pop[base_idx == fi].sum())
            post_pop = float(pop[post_idx == fi].sum())
            delta_pop = post_pop - base_pop
            if delta_pop > 0:
                pct_increase = (100.0 * delta_pop / base_pop) if base_pop > 0 else None
                surge_rows.append(
                    {
                        facility_id_col: f_ids[int(fi)],
                        "baseline_assigned_pop": int(round(base_pop)),
                        "post_closure_assigned_pop": int(round(post_pop)),
                        "added_pop": int(round(delta_pop)),
                        "surge_pct": round(pct_increase, 2) if pct_increase is not None else None,
                        "post_pop_per_capacity": round(post_pop / max(float(caps[int(fi)]), 1e-6), 2),
                    }
                )
    surge_rows.sort(key=lambda r: r["added_pop"], reverse=True)

    aff_pop = float(pop[affected].sum())
    mean_added_aff = float(np.average(added_km[affected], weights=pop[affected])) if aff_pop > 0 else 0.0
    mean_added_all = float(np.average(added_km, weights=pop))

    return {
        "ok": True,
        "reassignment": reassignment,
        "circuity_factor": float(circuity_factor),
        "closed_facilities": sorted(closed_set),
        "n_areas": int(len(d_df)),
        "n_affected_areas": int(affected.sum()),
        "affected_population": int(round(aff_pop)),
        "n_newly_desert_areas": int(new_desert.sum()),
        "newly_desert_population": int(round(float(pop[new_desert].sum()))),
        "pop_weighted_mean_added_km_affected": round(mean_added_aff, 2),
        "pop_weighted_mean_added_km_overall": round(mean_added_all, 2),
        "max_added_km": round(float(np.max(added_km)), 2),
        "neighbor_surge_facilities": surge_rows,
        "area_table": area_table,
        "validated": False,
        "note": (
            f"Exploratory Haversine catchment closure simulator (reassignment={reassignment}, "
            f"circuity_factor={float(circuity_factor):.2f}x)."
        ),
    }
