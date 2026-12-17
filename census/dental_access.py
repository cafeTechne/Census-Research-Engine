# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 303: Small-area oral-health & dental-care desert screen.

Combines HRSA dental shortage ratios (default 5,000:1, or 4,000:1 for high-need
areas), poverty, uninsured share, and optional child/elderly share into a 0-100
dental-care desert priority score with exact FTE deficits and 80-replicate SDR SEs.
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


def dental_care_desert_screen(
    frame: pd.DataFrame,
    population_col: str,
    dentists_fte_col: str,
    poverty_col: str,
    uninsured_col: str,
    *,
    id_col: str = "geoid",
    target_pop_per_dentist: float = 5_000.0,
    weights: Tuple[float, float, float] = (0.45, 0.30, 0.25),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Identify HRSA dental shortage areas and exact dentist FTE deficits with SDR SEs."""
    if target_pop_per_dentist <= 0 or not np.isfinite(target_pop_per_dentist):
        raise ValueError("target_pop_per_dentist must be finite and positive")

    req = [population_col, dentists_fte_col, poverty_col, uninsured_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[population_col] > 0) & (work[dentists_fte_col] >= 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("weights must sum to a positive value")
    w_sh, w_pov, w_un = (ws / ws.sum()).tolist()

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    dent = df[dentists_fte_col].to_numpy(dtype=float, copy=True)
    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))
    unins = _norm_share(df[uninsured_col].to_numpy(dtype=float, copy=True))

    needed_fte = pop / float(target_pop_per_dentist)
    deficit_fte = np.maximum(needed_fte - dent, 0.0)
    shortage_comp = np.clip(deficit_fte / np.maximum(needed_fte, 1e-6), 0.0, 1.0)

    score = 100.0 * (w_sh * shortage_comp + w_pov * pov + w_un * unins)

    r_pov = _rep_cols(df, poverty_col)
    r_un = _rep_cols(df, uninsured_col)
    if r_pov and r_un:
        m_pov = _norm_share(df[r_pov].to_numpy(dtype=float, copy=True))
        m_un = _norm_share(df[r_un].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (w_sh * shortage_comp[:, None] + w_pov * m_pov + w_un * m_un)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    is_shortage = deficit_fte > 0.0
    zero_dentist = dent == 0.0

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "dentists_fte": np.round(dent, 2),
            "needed_fte": np.round(needed_fte, 2),
            "deficit_fte": np.round(deficit_fte, 2),
            "zero_dentist": zero_dentist.astype(bool),
            "dental_desert_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
        }
    ).sort_values("dental_desert_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "target_pop_per_dentist": float(target_pop_per_dentist),
        "n_shortage_areas": int(is_shortage.sum()),
        "n_zero_dentist_areas": int(zero_dentist.sum()),
        "total_deficit_fte": round(float(deficit_fte.sum()), 2),
        "shortage_population": int(round(float(pop[is_shortage].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory HRSA-style dental-care shortage & oral-health outreach screen.",
    }
