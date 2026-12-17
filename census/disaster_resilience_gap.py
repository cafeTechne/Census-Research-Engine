# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 300: Small-area hazard-exposure & disaster-resilience gap screen.

Pairs physical hazard exposure (e.g., FEMA NRI flood/wildfire expected loss)
with renter, mobile-home, and poverty vulnerability into a FEMA-BRIC-style
resilience-gap priority score (0-100) with 80-replicate SDR SEs & CV gating.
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


def disaster_resilience_gap_screen(
    frame: pd.DataFrame,
    population_col: str,
    hazard_exposure_col: str,
    renter_col: str,
    mobile_home_col: str,
    poverty_col: str,
    *,
    id_col: str = "geoid",
    vuln_weights: Tuple[float, float, float] = (0.35, 0.30, 0.35),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Score communities for FEMA BRIC hazard-mitigation & resilience funding."""
    req = [population_col, hazard_exposure_col, renter_col, mobile_home_col, poverty_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    for c in req:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    valid = work[req].notna().all(axis=1) & (work[population_col] > 0) & (work[hazard_exposure_col] >= 0)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    ws = np.array([float(x) for x in vuln_weights], dtype=float)
    if ws.sum() <= 0:
        raise ValueError("vuln_weights must sum to a positive value")
    w_r, w_m, w_p = (ws / ws.sum()).tolist()

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    haz_pct = pd.Series(df[hazard_exposure_col].to_numpy(dtype=float, copy=True)).rank(pct=True).to_numpy(dtype=float, copy=True)
    rent = _norm_share(df[renter_col].to_numpy(dtype=float, copy=True))
    mob = _norm_share(df[mobile_home_col].to_numpy(dtype=float, copy=True))
    pov = _norm_share(df[poverty_col].to_numpy(dtype=float, copy=True))

    vuln = w_r * rent + w_m * mob + w_p * pov
    score = 100.0 * haz_pct * vuln

    r_r = _rep_cols(df, renter_col)
    r_m = _rep_cols(df, mobile_home_col)
    r_p = _rep_cols(df, poverty_col)
    if r_r and r_m and r_p:
        m_r = _norm_share(df[r_r].to_numpy(dtype=float, copy=True))
        m_m = _norm_share(df[r_m].to_numpy(dtype=float, copy=True))
        m_p = _norm_share(df[r_p].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * haz_pct[:, None] * (w_r * m_r + w_m * m_m + w_p * m_p)
        diff = r_score - score[:, None]
        score_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        score_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    cv = np.where((score > 0) & np.isfinite(score_se), score_se / np.where(score > 0, score, 1.0), np.nan)
    cv_unreliable = np.where(np.isfinite(cv), cv > float(cv_threshold), False)
    bric_priority = (haz_pct >= 0.70) & (vuln >= 0.25)

    ids = df[id_col].astype(str).tolist() if id_col in df.columns else [str(i) for i in range(len(df))]
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "hazard_percentile": np.round(100.0 * haz_pct, 1),
            "social_vuln_component": np.round(100.0 * vuln, 2),
            "resilience_gap_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
            "bric_priority": bric_priority.astype(bool),
        }
    ).sort_values("resilience_gap_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "n_bric_priority": int(bric_priority.sum()),
        "bric_priority_population": int(round(float(pop[bric_priority].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory FEMA-BRIC-style multiplicative hazard x vulnerability resilience-gap screen.",
    }
