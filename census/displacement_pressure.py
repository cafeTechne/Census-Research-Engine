# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 302: Multi-year ACS demographic turnover & displacement-pressure screen.

Compares rent growth, college-educated share shift, baseline renter share, and
baseline poverty across two ACS vintages to identify communities experiencing
acute or emerging gentrification-driven displacement pressure.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def _norm_share(arr: np.ndarray) -> np.ndarray:
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return arr
    if float(np.nanmax(finite)) > 1.5:
        return np.clip(arr / 100.0, 0.0, 1.0)
    return np.clip(arr, 0.0, 1.0)


def displacement_pressure_screen(
    frame: pd.DataFrame,
    rent_t0_col: str,
    rent_t1_col: str,
    ba_share_t0_col: str,
    ba_share_t1_col: str,
    renter_share_t0_col: str,
    poverty_t0_col: str,
    *,
    population_col: Optional[str] = None,
    id_col: str = "geoid",
    rent_t0_se_col: Optional[str] = None,
    rent_t1_se_col: Optional[str] = None,
    high_rent_growth_pct: float = 20.0,
    high_ba_shift_pp: float = 5.0,
) -> Dict[str, Any]:
    """Classify small areas by gentrification & residential displacement pressure."""
    req = [rent_t0_col, rent_t1_col, ba_share_t0_col, ba_share_t1_col, renter_share_t0_col, poverty_t0_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    if population_col is not None and population_col in work.columns:
        work[population_col] = pd.to_numeric(work[population_col], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[rent_t0_col] > 0) & (work[rent_t1_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    r0 = df[rent_t0_col].to_numpy(dtype=float, copy=True)
    r1 = df[rent_t1_col].to_numpy(dtype=float, copy=True)
    ba0 = _norm_share(df[ba_share_t0_col].to_numpy(dtype=float, copy=True))
    ba1 = _norm_share(df[ba_share_t1_col].to_numpy(dtype=float, copy=True))
    renter0 = _norm_share(df[renter_share_t0_col].to_numpy(dtype=float, copy=True))
    pov0 = _norm_share(df[poverty_t0_col].to_numpy(dtype=float, copy=True))

    rent_growth_pct = 100.0 * (r1 - r0) / r0
    ba_shift_pp = 100.0 * (ba1 - ba0)
    vuln_base = 0.50 * renter0 + 0.50 * pov0
    pressure_comp = np.clip(rent_growth_pct / max(float(high_rent_growth_pct), 1.0), 0.0, 1.5) / 1.5
    ba_comp = np.clip(ba_shift_pp / max(float(high_ba_shift_pp), 1.0), 0.0, 1.5) / 1.5
    score = 100.0 * (0.45 * pressure_comp + 0.25 * ba_comp + 0.30 * vuln_base)

    # Optional two-period rent-change z-test (assuming independent non-overlapping ACS periods)
    if rent_t0_se_col and rent_t1_se_col and rent_t0_se_col in df.columns and rent_t1_se_col in df.columns:
        se0 = pd.to_numeric(df[rent_t0_se_col], errors="coerce").to_numpy(dtype=float, copy=True)
        se1 = pd.to_numeric(df[rent_t1_se_col], errors="coerce").to_numpy(dtype=float, copy=True)
        diff_se = np.sqrt(np.maximum(se0 ** 2 + se1 ** 2, 1e-12))
        z_rent = (r1 - r0) / diff_se
        p_rent = 2.0 * stats.norm.sf(np.abs(z_rent))
        rent_sig = (p_rent < 0.10) & (r1 > r0)
    else:
        p_rent = np.full(len(df), np.nan, dtype=float)
        rent_sig = np.full(len(df), False, dtype=bool)

    tiers = []
    for i in range(len(df)):
        high_rg = rent_growth_pct[i] >= float(high_rent_growth_pct)
        high_ba = ba_shift_pp[i] >= float(high_ba_shift_pp)
        high_v = vuln_base[i] >= 0.30
        if high_rg and high_v and high_ba:
            tiers.append("acute_displacement_pressure")
        elif high_rg and (high_v or high_ba):
            tiers.append("emerging_gentrification")
        elif high_v:
            tiers.append("vulnerable_low_change")
        else:
            tiers.append("stable")

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    out_dict: Dict[str, Any] = {
        id_col: ids,
        "rent_growth_pct": np.round(rent_growth_pct, 2),
        "ba_shift_pp": np.round(ba_shift_pp, 2),
        "baseline_vulnerability": np.round(100.0 * vuln_base, 2),
        "displacement_pressure_score": np.round(score, 2),
        "rent_change_p_value": np.round(p_rent, 5),
        "rent_increase_significant_90": rent_sig.astype(bool),
        "displacement_tier": tiers,
    }
    if population_col is not None and population_col in df.columns:
        out_dict["population"] = df[population_col].fillna(0).to_numpy(dtype=float, copy=True).astype(int)

    table = pd.DataFrame(out_dict).sort_values("displacement_pressure_score", ascending=False).reset_index(drop=True)
    acute_mask = table["displacement_tier"] == "acute_displacement_pressure"
    acute_pop = int(table.loc[acute_mask, "population"].sum()) if "population" in table.columns else None

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "n_acute_displacement_pressure": int(acute_mask.sum()),
        "acute_displacement_population": acute_pop,
        "tier_counts": {k: int(v) for k, v in table["displacement_tier"].value_counts().items()},
        "table": table,
        "validated": False,
        "note": "Exploratory two-period ACS gentrification & residential displacement-pressure screen (use non-overlapping 5-year ACS vintages).",
    }
