# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 299: Small-area school-meal (USDA CEP) & child food-insecurity screen.

Identifies communities eligible for USDA Community Eligibility Provision (CEP,
default >= 25% child poverty / identified-student proxy per 2023 USDA rule)
universal school meals and quantifies SNAP-to-child-poverty outreach gaps with
80-replicate SDR SEs and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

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


def child_nutrition_cep_screen(
    frame: pd.DataFrame,
    school_age_pop_col: str,
    child_poverty_col: str,
    snap_rate_col: str,
    *,
    id_col: str = "geoid",
    cep_threshold: float = 0.25,
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Identify USDA CEP universal school-meal candidates and child SNAP uptake gaps."""
    req = [school_age_pop_col, child_poverty_col, snap_rate_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[school_age_pop_col] > 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    kids = df[school_age_pop_col].to_numpy(dtype=float, copy=True)
    cpov = _norm_share(df[child_poverty_col].to_numpy(dtype=float, copy=True))
    snap = _norm_share(df[snap_rate_col].to_numpy(dtype=float, copy=True))

    gap_pp = 100.0 * np.maximum(cpov - snap, 0.0)
    est_unreached_children = kids * np.maximum(cpov - snap, 0.0)
    cep_eligible = cpov >= float(cep_threshold)

    r_cpov = _rep_cols(df, child_poverty_col)
    r_snap = _rep_cols(df, snap_rate_col)
    if r_cpov and r_snap:
        m_cpov = _norm_share(df[r_cpov].to_numpy(dtype=float, copy=True))
        m_snap = _norm_share(df[r_snap].to_numpy(dtype=float, copy=True))
        r_gap = 100.0 * np.maximum(m_cpov - m_snap, 0.0)
        diff = r_gap - gap_pp[:, None]
        gap_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        gap_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((gap_pp > 0) & np.isfinite(gap_se), gap_se / np.where(gap_pp > 0, gap_pp, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "school_age_population": kids.astype(int),
            "child_poverty_pct": np.round(100.0 * cpov, 2),
            "snap_pct": np.round(100.0 * snap, 2),
            "cep_eligible_proxy": cep_eligible.astype(bool),
            "uptake_gap_pp": np.round(gap_pp, 2),
            "gap_se_pp": np.round(gap_se, 3),
            "gap_ci_lower_90": np.round(np.maximum(gap_pp - Z90 * gap_se, 0.0), 2),
            "gap_ci_upper_90": np.round(gap_pp + Z90 * gap_se, 2),
            "est_unreached_children": np.round(est_unreached_children, 1),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
        }
    ).sort_values(["cep_eligible_proxy", "uptake_gap_pp"], ascending=[False, False]).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "cep_threshold_pct": round(100.0 * float(cep_threshold), 1),
        "n_cep_eligible_areas": int(cep_eligible.sum()),
        "school_age_pop_in_cep_areas": int(round(float(kids[cep_eligible].sum()))),
        "total_est_unreached_children": int(round(float(est_unreached_children.sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory USDA CEP universal school-meal eligibility & child SNAP gap screen.",
    }
