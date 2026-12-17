# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 244: Food-access & SNAP participation gap diagnostic (pro-social benefits outreach).

Compares observed ACS SNAP household participation rates (e.g., B22003 / S2201) against
poverty / likely-eligible baselines (e.g., household poverty rate or 130% FPL share) to surface
communities with the largest likely SNAP under-enrollment gaps, propagating sampling SEs into
90% gap CIs and probability-of-under-enrollment scores.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def snap_participation_gap(
    frame: pd.DataFrame,
    geoid_col: str,
    snap_rate_col: str,
    eligible_baseline_col: str,
    *,
    snap_se_col: Optional[str] = None,
    eligible_se_col: Optional[str] = None,
    households_col: Optional[str] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Identify communities where SNAP participation lags behind the eligible/poverty baseline.

    ``gap_pp = eligible_baseline_pct - snap_rate_pct`` (positive = likely under-enrollment).
    """
    cols = [geoid_col, snap_rate_col, eligible_baseline_col]
    for opt in (snap_se_col, eligible_se_col, households_col):
        if opt:
            cols.append(opt)
    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[snap_rate_col, eligible_baseline_col]).reset_index(drop=True)
    if df.empty:
        raise ValueError("no valid rows with finite SNAP rate and eligible baseline")

    s_raw = df[snap_rate_col].to_numpy(float)
    e_raw = df[eligible_baseline_col].to_numpy(float)
    sf_s = 100.0 if float(np.nanmax(s_raw)) <= 1.05 else 1.0
    sf_e = 100.0 if float(np.nanmax(e_raw)) <= 1.05 else 1.0
    snap_pct = np.clip(s_raw * sf_s, 0.0, 100.0)
    elig_pct = np.clip(e_raw * sf_e, 0.0, 100.0)

    gap_pp = elig_pct - snap_pct
    elig_safe = np.where(elig_pct > 1e-6, elig_pct, 1.0)
    uptake_ratio = np.where(elig_pct > 1e-6, snap_pct / elig_safe, np.nan)

    se_s = np.maximum(df[snap_se_col].fillna(0.0).to_numpy(float) * sf_s, 0.0) if snap_se_col else np.zeros(len(df))
    se_e = np.maximum(df[eligible_se_col].fillna(0.0).to_numpy(float) * sf_e, 0.0) if eligible_se_col else np.zeros(len(df))
    gap_se = np.sqrt(se_s ** 2 + se_e ** 2)
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
    gap_se_safe = np.where(gap_se > 0, gap_se, 1.0)
    p_under = np.where(gap_se > 0, 1.0 - stats.norm.cdf((0.0 - gap_pp) / gap_se_safe), (gap_pp > 0).astype(float))

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "eligible_baseline_pct": np.round(elig_pct, 2),
        "snap_rate_pct": np.round(snap_pct, 2),
        "under_enrollment_gap_pp": np.round(gap_pp, 2),
        "gap_se_pp": np.round(gap_se, 3),
        "gap_ci_lower_pp": np.round(gap_pp - zcrit * gap_se, 2),
        "gap_ci_upper_pp": np.round(gap_pp + zcrit * gap_se, 2),
        "p_under_enrolled": np.round(p_under, 4),
        "uptake_ratio": np.round(uptake_ratio, 3),
    })
    if households_col:
        hh = np.maximum(df[households_col].fillna(0.0).to_numpy(float), 0.0)
        out["estimated_unreached_households"] = np.round(np.maximum(gap_pp, 0.0) / 100.0 * hh, 0)

    out = out.sort_values(["p_under_enrolled", "under_enrollment_gap_pp"], ascending=[False, False]).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "mean_gap_pp": round(float(np.mean(gap_pp)), 2),
        "n_likely_under_enrolled_p80": int((out["p_under_enrolled"] >= 0.80).sum()),
        "top_outreach_targets": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            "Descriptive SNAP participation gap vs. poverty/eligible baseline; positive gap_pp flags communities "
            "where outreach/enrollment support may reduce food insecurity (exploratory screening diagnostic)."
        ),
    }
