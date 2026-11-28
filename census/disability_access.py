# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 249: Small-area disability & caregiver support gap screen (ADA & social-services planning).

Combines ACS disability prevalence (e.g., S1810 ambulatory/cognitive/independent-living shares)
with poverty and mobility/broadband barriers to highlight communities with compounding ADA and
caregiver support needs, with sampling-error CV flagging.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


def disability_support_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    disability_pct_col: str,
    poverty_pct_col: str,
    *,
    no_vehicle_pct_col: Optional[str] = None,
    no_broadband_pct_col: Optional[str] = None,
    disability_se_col: Optional[str] = None,
    max_cv_pct: float = 30.0,
) -> Dict[str, Any]:
    """Screen small areas for compounding disability prevalence and socioeconomic/mobility barriers."""
    cols = [geoid_col, disability_pct_col, poverty_pct_col]
    for opt in (no_vehicle_pct_col, no_broadband_pct_col, disability_se_col):
        if opt:
            cols.append(opt)
    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[disability_pct_col, poverty_pct_col]).reset_index(drop=True)
    if df.empty:
        raise ValueError("no valid rows with finite disability and poverty rates")

    def _pct(s: pd.Series) -> tuple[np.ndarray, float]:
        v = s.fillna(0.0).to_numpy(float)
        sf = 100.0 if float(np.nanmax(v)) <= 1.05 else 1.0
        return np.clip(v * sf, 0.0, 100.0), sf

    dis_pct, sf_d = _pct(df[disability_pct_col])
    pov_pct, _ = _pct(df[poverty_pct_col])
    veh_pct = _pct(df[no_vehicle_pct_col])[0] if no_vehicle_pct_col else np.zeros(len(df))
    bb_pct = _pct(df[no_broadband_pct_col])[0] if no_broadband_pct_col else np.zeros(len(df))

    if no_vehicle_pct_col and no_broadband_pct_col:
        score = 0.45 * dis_pct + 0.25 * pov_pct + 0.15 * veh_pct + 0.15 * bb_pct
    elif no_vehicle_pct_col:
        score = 0.50 * dis_pct + 0.30 * pov_pct + 0.20 * veh_pct
    elif no_broadband_pct_col:
        score = 0.50 * dis_pct + 0.30 * pov_pct + 0.20 * bb_pct
    else:
        score = 0.60 * dis_pct + 0.40 * pov_pct

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "disability_support_index": np.round(score, 3),
        "disability_pct": np.round(dis_pct, 2),
        "poverty_pct": np.round(pov_pct, 2),
    })
    n_high_cv = 0
    if disability_se_col:
        se = np.maximum(df[disability_se_col].fillna(0.0).to_numpy(float) * sf_d, 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where(dis_pct > 1e-9, 100.0 * se / dis_pct, np.inf)
        unrel = cv > float(max_cv_pct)
        n_high_cv = int(unrel.sum())
        out["disability_cv_pct"] = np.round(cv, 2)
        out["high_cv_flag"] = unrel

    out = out.sort_values("disability_support_index", ascending=False).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "mean_support_index": round(float(np.mean(score)), 3),
        "n_high_cv_flagged": n_high_cv,
        "top_support_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Small-area disability & caregiver support gap index (0-100 scale) for ADA and social-services planning.",
    }
