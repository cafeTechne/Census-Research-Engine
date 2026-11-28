# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 251: Small-area educational attainment & workforce pipeline disparity diagnostic.

Measures spatial educational inequality across counties/tracts from ACS B15003/S1501 attainment
shares (less-than-high-school share & bachelor's-or-higher share), reporting population-weighted
Theil inequality across areas, attainment-gap extremes, and optional 80-replicate SDR SEs.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def education_equity_diagnostic(
    frame: pd.DataFrame,
    geoid_col: str,
    bachelors_plus_col: str,
    less_than_hs_col: str,
    *,
    adult_pop_col: Optional[str] = None,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute small-area educational attainment disparities, Theil inequality, and priority gaps."""
    cols = [geoid_col, bachelors_plus_col, less_than_hs_col]
    if adult_pop_col:
        cols.append(adult_pop_col)
    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[[bachelors_plus_col, less_than_hs_col]].notna().all(axis=1).to_numpy(copy=True)
    if adult_pop_col:
        valid = valid & (df[adult_pop_col].fillna(0.0).to_numpy(float) > 0)
    if valid.sum() < 2:
        raise ValueError("education_equity_diagnostic requires at least 2 valid areas")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    ba_raw = df.loc[valid, bachelors_plus_col].to_numpy(float)
    nohs_raw = df.loc[valid, less_than_hs_col].to_numpy(float)
    sf_ba = 100.0 if float(np.nanmax(ba_raw)) <= 1.05 else 1.0
    sf_nh = 100.0 if float(np.nanmax(nohs_raw)) <= 1.05 else 1.0
    ba_pct = np.clip(ba_raw * sf_ba, 0.0, 100.0)
    nohs_pct = np.clip(nohs_raw * sf_nh, 0.0, 100.0)

    w = df.loc[valid, adult_pop_col].to_numpy(float) if adult_pop_col else np.ones(len(geoids), dtype=float)
    w_norm = w / float(np.sum(w))

    def _theil(vals: np.ndarray) -> float:
        mu = float(np.sum(w_norm * vals))
        if mu <= 1e-12:
            return 0.0
        ratio = np.maximum(vals / mu, 1e-12)
        return float(np.sum(w_norm * ratio * np.log(ratio)))

    theil_ba = _theil(ba_pct)
    theil_nohs = _theil(nohs_pct)
    mean_ba = float(np.sum(w_norm * ba_pct))
    mean_nohs = float(np.sum(w_norm * nohs_pct))
    # Educational pipeline deficit score: high no-HS + low bachelor's attainment
    deficit = 0.60 * nohs_pct + 0.40 * (100.0 - ba_pct)

    se_basis = "point_only"
    theil_ba_ci = None
    if replicates is not None and bachelors_plus_col in replicates:
        r_ba = np.clip(np.asarray(replicates[bachelors_plus_col], dtype=float)[valid] * sf_ba, 0.0, 100.0)
        if r_ba.shape[1] != 80:
            raise ValueError("replicates must have 80 columns for ACS SDR")
        t_reps = np.array([_theil(r_ba[:, k]) for k in range(80)], dtype=float)
        se_t = float(np.sqrt(0.05 * np.sum((t_reps - theil_ba) ** 2)))
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        theil_ba_ci = [round(max(0.0, theil_ba - zcrit * se_t), 5), round(theil_ba + zcrit * se_t, 5)]
        se_basis = "acs_sdr_80_replicates"

    out = pd.DataFrame({
        geoid_col: geoids,
        "bachelors_plus_pct": np.round(ba_pct, 2),
        "less_than_hs_pct": np.round(nohs_pct, 2),
        "education_deficit_score": np.round(deficit, 2),
    }).sort_values("education_deficit_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "weighted_mean_bachelors_pct": round(mean_ba, 2),
        "weighted_mean_less_than_hs_pct": round(mean_nohs, 2),
        "p90_p10_bachelors_gap_pp": round(float(np.percentile(ba_pct, 90) - np.percentile(ba_pct, 10)), 2),
        "theil_bachelors": round(theil_ba, 5),
        "theil_bachelors_ci": theil_ba_ci,
        "theil_less_than_hs": round(theil_nohs, 5),
        "se_basis": se_basis,
        "highest_deficit_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Population-weighted educational attainment & Theil spatial inequality diagnostic.",
    }
