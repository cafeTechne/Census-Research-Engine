# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 269: Small-area school-age & youth opportunity index (pro-social youth investment).

Combines child poverty, disconnected-youth share (ages 16-19 not in school/not employed),
no-broadband share, and adult educational attainment into a 0-100 Youth Opportunity Deficit
and Youth Opportunity Score with optional ACS 80-replicate SDR SEs and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def youth_opportunity_index(
    frame: pd.DataFrame,
    geoid_col: str,
    child_poverty_pct_col: str,
    disconnected_youth_pct_col: str,
    no_broadband_pct_col: str,
    *,
    less_than_hs_pct_col: Optional[str] = None,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    max_cv_pct: float = 30.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute 0-100 Youth Opportunity Score (higher = greater opportunity) & Deficit Score with SDR SEs."""
    cols = [child_poverty_pct_col, disconnected_youth_pct_col, no_broadband_pct_col]
    if less_than_hs_pct_col:
        cols.append(less_than_hs_pct_col)
    df = frame[[geoid_col, *cols]].copy()
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[cols].notna().all(axis=1).to_numpy(copy=True)
    if not valid.any():
        raise ValueError("no complete rows for youth opportunity index")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    arrs: Dict[str, np.ndarray] = {}
    scales: Dict[str, float] = {}
    for c in cols:
        v = df.loc[valid, c].to_numpy(float)
        sf = 100.0 if float(np.nanmax(v)) <= 1.05 else 1.0
        arrs[c] = np.clip(v * sf, 0.0, 100.0)
        scales[c] = sf

    if less_than_hs_pct_col:
        w = {
            child_poverty_pct_col: 0.35,
            disconnected_youth_pct_col: 0.25,
            no_broadband_pct_col: 0.20,
            less_than_hs_pct_col: 0.20,
        }
    else:
        w = {
            child_poverty_pct_col: 0.40,
            disconnected_youth_pct_col: 0.35,
            no_broadband_pct_col: 0.25,
        }

    deficit = sum(w[c] * arrs[c] for c in cols)
    opportunity = 100.0 - deficit
    out = pd.DataFrame({
        geoid_col: geoids,
        "youth_opportunity_score": np.round(opportunity, 3),
        "youth_deficit_score": np.round(deficit, 3),
        "child_poverty_pct": np.round(arrs[child_poverty_pct_col], 2),
        "disconnected_youth_pct": np.round(arrs[disconnected_youth_pct_col], 2),
        "no_broadband_pct": np.round(arrs[no_broadband_pct_col], 2),
    })

    se_basis = "point_only"
    n_high_cv = 0
    if replicates is not None and all(c in replicates for c in cols):
        rep_d = np.zeros((len(geoids), 80), dtype=float)
        for c in cols:
            r_arr = np.asarray(replicates[c], dtype=float)[valid]
            if r_arr.shape[1] != 80:
                raise ValueError(f"replicates[{c!r}] must have 80 columns for ACS SDR")
            rep_d += w[c] * np.clip(r_arr * scales[c], 0.0, 100.0)
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        se = np.sqrt(0.05 * np.sum((rep_d - deficit[:, None]) ** 2, axis=1))
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where(deficit > 1e-9, 100.0 * se / deficit, np.inf)
        unrel = cv > float(max_cv_pct)
        n_high_cv = int(unrel.sum())
        out["deficit_se"] = np.round(se, 3)
        out["opportunity_ci_lower"] = np.round(np.clip(opportunity - zcrit * se, 0.0, 100.0), 3)
        out["opportunity_ci_upper"] = np.round(np.clip(opportunity + zcrit * se, 0.0, 100.0), 3)
        out["cv_pct"] = np.round(cv, 2)
        out["high_cv_flag"] = unrel
        se_basis = "acs_sdr_80_replicates"

    out = out.sort_values("youth_opportunity_score", ascending=True).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "weights": w,
        "se_basis": se_basis,
        "mean_opportunity_score": round(float(np.mean(opportunity)), 3),
        "n_high_cv_flagged": n_high_cv,
        "lowest_opportunity_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Small-area youth opportunity & investment targeting index (0-100 scale); exploratory diagnostic.",
    }
