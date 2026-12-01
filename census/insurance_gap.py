# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 258: Small-area health-insurance coverage & uninsured outreach gap screen (ACS B27001/S2701).

Identifies communities with elevated uninsured rates and large uninsured populations, propagating
ACS 80-replicate SDR standard errors or direct SEs into exceedance probabilities P(uninsured > benchmark)
and CV reliability tiers for Medicaid/ACA navigator outreach planning.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def uninsured_outreach_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    uninsured_pct_col: str,
    *,
    uninsured_se_col: Optional[str] = None,
    population_col: Optional[str] = None,
    replicates: Optional[np.ndarray] = None,
    benchmark_pct: float = 10.0,
    max_cv_pct: float = 30.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Rank small areas by probability of exceeding the uninsured benchmark & estimated uninsured count."""
    cols = [geoid_col, uninsured_pct_col]
    for opt in (uninsured_se_col, population_col):
        if opt:
            cols.append(opt)
    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[uninsured_pct_col].notna().to_numpy(copy=True)
    if not valid.any():
        raise ValueError("no valid rows with finite uninsured rate")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    raw = df.loc[valid, uninsured_pct_col].to_numpy(float)
    sf = 100.0 if float(np.nanmax(raw)) <= 1.05 else 1.0
    unins = np.clip(raw * sf, 0.0, 100.0)

    se_basis = "point_only"
    if replicates is not None:
        r_arr = np.clip(np.asarray(replicates, dtype=float)[valid] * sf, 0.0, 100.0)
        if r_arr.shape[1] != 80:
            raise ValueError("replicates must have 80 columns for ACS SDR")
        se = np.sqrt(0.05 * np.sum((r_arr - unins[:, None]) ** 2, axis=1))
        se_basis = "acs_sdr_80_replicates"
    elif uninsured_se_col:
        se = np.maximum(df.loc[valid, uninsured_se_col].fillna(0.0).to_numpy(float) * sf, 0.0)
        se_basis = "supplied_se"
    else:
        se = np.zeros(len(unins), dtype=float)

    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
    se_safe = np.where(se > 0, se, 1.0)
    p_above = np.where(se > 0, 1.0 - stats.norm.cdf((float(benchmark_pct) - unins) / se_safe), (unins > benchmark_pct).astype(float))
    with np.errstate(divide="ignore", invalid="ignore"):
        cv = np.where((se > 0) & (unins > 1e-9), 100.0 * se / unins, 0.0)
    high_cv = cv > float(max_cv_pct)

    out = pd.DataFrame({
        geoid_col: geoids,
        "uninsured_pct": np.round(unins, 2),
        "uninsured_se_pct": np.round(se, 3),
        "ci_lower_pct": np.round(np.clip(unins - zcrit * se, 0.0, 100.0), 2),
        "ci_upper_pct": np.round(np.clip(unins + zcrit * se, 0.0, 100.0), 2),
        "p_above_benchmark": np.round(p_above, 4),
        "cv_pct": np.round(cv, 2),
        "high_cv_flag": high_cv,
    })
    if population_col:
        pop = np.maximum(df.loc[valid, population_col].fillna(0.0).to_numpy(float), 0.0)
        out["estimated_uninsured_residents"] = np.round(unins / 100.0 * pop, 0)

    out = out.sort_values(["p_above_benchmark", "uninsured_pct"], ascending=[False, False]).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "benchmark_pct": float(benchmark_pct),
        "se_basis": se_basis,
        "n_above_benchmark_p80": int((out["p_above_benchmark"] >= 0.80).sum()),
        "n_high_cv_flagged": int(high_cv.sum()),
        "top_outreach_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": f"Uncertainty-aware uninsured outreach screen vs. {benchmark_pct:g}% benchmark.",
    }
