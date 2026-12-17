# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 304: Small-area homeownership & generational-wealth equity gap diagnostic.

Compares small-area homeownership rates against a benchmark (or reference
subgroup rate), evaluates home-value-to-income affordability ratios and
mortgage cost burden, and propagates ACS 80-replicate SDR 90% CIs.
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


def homeownership_equity_gap(
    frame: pd.DataFrame,
    households_col: str,
    owner_rate_col: str,
    median_home_value_col: str,
    median_income_col: str,
    *,
    reference_owner_rate_col: Optional[str] = None,
    benchmark_owner_rate: float = 0.65,
    id_col: str = "geoid",
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Quantify small-area homeownership gaps and value-to-income affordability with SDR SEs."""
    req = [households_col, owner_rate_col, median_home_value_col, median_income_col]
    if reference_owner_rate_col is not None:
        req.append(reference_owner_rate_col)
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = (
        work[req].notna().all(axis=1)
        & (work[households_col] > 0)
        & (work[median_home_value_col] > 0)
        & (work[median_income_col] > 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    hh = df[households_col].to_numpy(dtype=float, copy=True)
    own = _norm_share(df[owner_rate_col].to_numpy(dtype=float, copy=True))
    val = df[median_home_value_col].to_numpy(dtype=float, copy=True)
    inc = df[median_income_col].to_numpy(dtype=float, copy=True)

    if reference_owner_rate_col is not None:
        ref = _norm_share(df[reference_owner_rate_col].to_numpy(dtype=float, copy=True))
    else:
        ref = np.full(len(df), float(benchmark_owner_rate), dtype=float)

    gap_pp = 100.0 * (ref - own)
    val_to_inc = val / inc

    r_own = _rep_cols(df, owner_rate_col)
    r_ref = _rep_cols(df, reference_owner_rate_col) if reference_owner_rate_col is not None else None
    if r_own and (reference_owner_rate_col is None or r_ref):
        m_own = _norm_share(df[r_own].to_numpy(dtype=float, copy=True))
        m_ref = (
            _norm_share(df[r_ref].to_numpy(dtype=float, copy=True))
            if r_ref is not None
            else ref[:, None]
        )
        r_gap = 100.0 * (m_ref - m_own)
        diff = r_gap - gap_pp[:, None]
        gap_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        gap_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((np.abs(gap_pp) > 0) & np.isfinite(gap_se), gap_se / np.where(np.abs(gap_pp) > 0, np.abs(gap_pp), 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    wide_gap = (gap_pp >= 15.0) & (val_to_inc >= 4.0)

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "households": hh.astype(int),
            "owner_rate_pct": np.round(100.0 * own, 2),
            "reference_rate_pct": np.round(100.0 * ref, 2),
            "homeownership_gap_pp": np.round(gap_pp, 2),
            "gap_se_pp": np.round(gap_se, 3),
            "gap_ci_lower_90": np.round(gap_pp - Z90 * gap_se, 2),
            "gap_ci_upper_90": np.round(gap_pp + Z90 * gap_se, 2),
            "value_to_income_ratio": np.round(val_to_inc, 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "high_gap_low_affordability": wide_gap.astype(bool),
        }
    ).sort_values("homeownership_gap_pp", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "hh_weighted_mean_gap_pp": round(float(np.average(gap_pp, weights=hh)), 2),
        "hh_weighted_mean_value_to_income": round(float(np.average(val_to_inc, weights=hh)), 2),
        "n_high_gap_low_affordability": int(wide_gap.sum()),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory homeownership & generational-wealth affordability gap diagnostic.",
    }
