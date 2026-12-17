# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 293: Small-area mental-health & behavioral-care desert screen.

Combines HRSA-style mental-health provider shortage ratios (default 30,000:1),
behavioral distress / deaths-of-despair rate, uninsured share, and optional
rurality indicator into a 0-100 behavioral-care desert priority score with
exact FTE provider deficits, 80-replicate SDR SEs, and CV reliability gating.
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


def behavioral_health_desert_screen(
    frame: pd.DataFrame,
    population_col: str,
    providers_col: str,
    distress_rate_col: str,
    uninsured_col: str,
    *,
    rural_col: Optional[str] = None,
    id_col: str = "geoid",
    target_pop_per_provider: float = 30_000.0,
    weights: Tuple[float, float, float, float] = (0.35, 0.30, 0.25, 0.10),
    cv_threshold: float = 0.30,
) -> Dict[str, Any]:
    """Rank small areas for mental-health & behavioral-care investment."""
    if target_pop_per_provider <= 0 or not np.isfinite(target_pop_per_provider):
        raise ValueError("target_pop_per_provider must be finite and positive")

    req = [population_col, providers_col, distress_rate_col, uninsured_col]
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
        & (work[providers_col] >= 0)
        & (work[distress_rate_col] >= 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("no valid rows after filtering missing values")

    w_sh, w_di, w_un, w_ru = [float(x) for x in weights]
    if rural_col is None:
        s = w_sh + w_di + w_un
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_sh, w_di, w_un, w_ru = w_sh / s, w_di / s, w_un / s, 0.0
    else:
        s = w_sh + w_di + w_un + w_ru
        if s <= 0:
            raise ValueError("weights must sum to a positive value")
        w_sh, w_di, w_un, w_ru = w_sh / s, w_di / s, w_un / s, w_ru / s

    pop = df[population_col].to_numpy(dtype=float, copy=True)
    prov = df[providers_col].to_numpy(dtype=float, copy=True)
    distress = df[distress_rate_col].to_numpy(dtype=float, copy=True)
    unins = _norm_share(df[uninsured_col].to_numpy(dtype=float, copy=True))
    rural = (
        (df[rural_col].to_numpy(dtype=float, copy=True) > 0.5).astype(float)
        if rural_col is not None
        else np.zeros(len(df), dtype=float)
    )

    needed_fte = pop / float(target_pop_per_provider)
    deficit_fte = np.maximum(needed_fte - prov, 0.0)
    shortage_comp = np.clip(deficit_fte / np.maximum(needed_fte, 1e-6), 0.0, 1.0)
    distress_pct = pd.Series(distress).rank(pct=True).to_numpy(dtype=float, copy=True)

    score = 100.0 * (w_sh * shortage_comp + w_di * distress_pct + w_un * unins + w_ru * rural)

    rep_un = _rep_cols(df, uninsured_col)
    if rep_un:
        m_un = _norm_share(df[rep_un].to_numpy(dtype=float, copy=True))
        r_score = 100.0 * (
            w_sh * shortage_comp[:, None]
            + w_di * distress_pct[:, None]
            + w_un * m_un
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
    is_shortage = deficit_fte > 0.0
    zero_provider = prov == 0.0

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    table = pd.DataFrame(
        {
            id_col: ids,
            "population": pop.astype(int),
            "providers_fte": np.round(prov, 2),
            "needed_fte": np.round(needed_fte, 2),
            "deficit_fte": np.round(deficit_fte, 2),
            "zero_provider": zero_provider.astype(bool),
            "behavioral_desert_score": np.round(score, 2),
            "score_se": np.round(score_se, 3),
            "ci_lower_90": np.round(np.maximum(score - Z90 * score_se, 0.0), 2),
            "ci_upper_90": np.round(np.minimum(score + Z90 * score_se, 100.0), 2),
            "cv": np.round(cv, 4),
            "cv_unreliable": cv_unreliable.astype(bool),
        }
    ).sort_values("behavioral_desert_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "se_method": se_method,
        "target_pop_per_provider": float(target_pop_per_provider),
        "n_shortage_areas": int(is_shortage.sum()),
        "n_zero_provider_areas": int(zero_provider.sum()),
        "total_deficit_fte": round(float(deficit_fte.sum()), 2),
        "shortage_population": int(round(float(pop[is_shortage].sum()))),
        "n_cv_unreliable": int(table["cv_unreliable"].sum()),
        "table": table,
        "validated": False,
        "note": "Exploratory HRSA-style behavioral-health & mental-care desert priority screen.",
    }
