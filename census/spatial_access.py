# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 245: Two-Step Floating Catchment Area (2SFCA / E2SFCA) healthcare & transit accessibility score.

Computes Luo & Wang (2003) / Luo & Qi (2009) spatial accessibility ratios (providers per 10,000
residents) purely from area centroid coordinates (lon/lat in degrees), demand populations, and
provider supply counts — 100% offline with zero external routing API required.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd


def _haversine_km_matrix(lat_a: np.ndarray, lon_a: np.ndarray, lat_b: np.ndarray, lon_b: np.ndarray) -> np.ndarray:
    """Pairwise great-circle distance matrix in kilometers."""
    r_km = 6371.0088
    la1 = np.radians(lat_a)[:, None]
    lo1 = np.radians(lon_a)[:, None]
    la2 = np.radians(lat_b)[None, :]
    lo2 = np.radians(lon_b)[None, :]
    dlat = la2 - la1
    dlon = lo2 - lo1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(la1) * np.cos(la2) * np.sin(dlon / 2.0) ** 2
    return 2.0 * r_km * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def two_step_floating_catchment(
    demand_frame: pd.DataFrame,
    supply_frame: pd.DataFrame,
    *,
    geoid_col: str = "GEOID",
    lat_col: str = "lat",
    lon_col: str = "lon",
    population_col: str = "population",
    supply_col: str = "providers",
    catchment_km: float = 50.0,
    gaussian_decay: bool = True,
    rate_multiplier: float = 10_000.0,
) -> Dict[str, Any]:
    """Compute 2SFCA (binary) or E2SFCA (Gaussian distance-decay) spatial accessibility scores.

    Step 1: For each supply location j, compute provider-to-population ratio R_j = S_j / sum_k w(d_kj) P_k.
    Step 2: For each demand area i, sum weighted ratios A_i = sum_j w(d_ij) R_j (* rate_multiplier).
    """
    if catchment_km <= 0:
        raise ValueError("catchment_km must be positive")
    dem = demand_frame[[geoid_col, lat_col, lon_col, population_col]].copy()
    sup = supply_frame[[lat_col, lon_col, supply_col]].copy()
    for c in (lat_col, lon_col, population_col):
        dem[c] = pd.to_numeric(dem[c], errors="coerce")
    for c in (lat_col, lon_col, supply_col):
        sup[c] = pd.to_numeric(sup[c], errors="coerce")
    dem = dem.dropna().reset_index(drop=True)
    sup = sup.dropna().reset_index(drop=True)
    dem = dem[dem[population_col] > 0].reset_index(drop=True)
    sup = sup[sup[supply_col] >= 0].reset_index(drop=True)
    if dem.empty or sup.empty:
        raise ValueError("demand_frame and supply_frame must contain valid non-empty rows")

    dist = _haversine_km_matrix(
        dem[lat_col].to_numpy(float), dem[lon_col].to_numpy(float),
        sup[lat_col].to_numpy(float), sup[lon_col].to_numpy(float),
    )
    in_catch = dist <= float(catchment_km)
    if gaussian_decay:
        # Smooth Gaussian decay reaching ~0.01 at catchment boundary (Luo & Qi E2SFCA)
        beta = -(float(catchment_km) ** 2) / np.log(0.01)
        W = np.where(in_catch, np.exp(-(dist ** 2) / beta), 0.0)
    else:
        W = in_catch.astype(float)

    pop = dem[population_col].to_numpy(float)
    supply = sup[supply_col].to_numpy(float)

    # Step 1: supply-to-weighted-demand ratio R_j
    denom_j = W.T @ pop
    R_j = np.where(denom_j > 0, supply / np.where(denom_j > 0, denom_j, 1.0), 0.0)

    # Step 2: demand area accessibility A_i
    A_i = (W @ R_j) * float(rate_multiplier)
    pos_supply = supply > 0
    if np.any(pos_supply):
        nearest_km = np.min(dist[:, pos_supply], axis=1)
    else:
        nearest_km = np.full(len(dem), np.inf, dtype=float)

    out = pd.DataFrame({
        geoid_col: dem[geoid_col].astype(str).to_numpy(),
        "accessibility_score": np.round(A_i, 4),
        "nearest_provider_km": np.round(nearest_km, 2),
        "zero_access_desert": A_i <= 1e-12,
    }).sort_values("accessibility_score", ascending=True).reset_index(drop=True)

    return {
        "ok": True,
        "method": "e2sfca_gaussian" if gaussian_decay else "2sfca_binary",
        "catchment_km": float(catchment_km),
        "rate_multiplier": float(rate_multiplier),
        "n_demand_areas": int(len(out)),
        "n_supply_sites": int(len(sup)),
        "n_zero_access_deserts": int(out["zero_access_desert"].sum()),
        "median_accessibility": round(float(np.median(A_i)), 4),
        "most_underserved": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            f"{'Enhanced Gaussian' if gaussian_decay else 'Binary'} 2SFCA accessibility per {int(rate_multiplier):,} "
            "residents using Haversine great-circle catchment (no external routing API)."
        ),
    }
