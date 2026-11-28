# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 261: Small-area commuting & transit-dependence vulnerability screen (mobility equity).

Combines ACS extreme-commute share (B08303 >= 60 minutes), zero-vehicle household share, and
optional poverty/low-wage worker share into a 0-100 Transit & Mobility Burden Score with optional
ACS 80-replicate SDR SEs and CV reliability gating.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def transit_equity_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    long_commute_pct_col: str,
    no_vehicle_pct_col: str,
    *,
    poverty_pct_col: Optional[str] = None,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    max_cv_pct: float = 30.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute a 0-100 Transit & Commuting Vulnerability Score with optional 80-replicate SDR SEs."""
    cols = [long_commute_pct_col, no_vehicle_pct_col]
    if poverty_pct_col:
        cols.append(poverty_pct_col)
    df = frame[[geoid_col, *cols]].copy()
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[cols].notna().all(axis=1).to_numpy(copy=True)
    if not valid.any():
        raise ValueError("no complete rows for transit equity screen")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    arrs: Dict[str, np.ndarray] = {}
    scales: Dict[str, float] = {}
    for c in cols:
        v = df.loc[valid, c].to_numpy(float)
        sf = 100.0 if float(np.nanmax(v)) <= 1.05 else 1.0
        arrs[c] = np.clip(v * sf, 0.0, 100.0)
        scales[c] = sf

    if poverty_pct_col:
        w = {long_commute_pct_col: 0.35, no_vehicle_pct_col: 0.40, poverty_pct_col: 0.25}
    else:
        w = {long_commute_pct_col: 0.45, no_vehicle_pct_col: 0.55}

    score = sum(w[c] * arrs[c] for c in cols)
    out = pd.DataFrame({
        geoid_col: geoids,
        "transit_burden_score": np.round(score, 3),
        "long_commute_pct": np.round(arrs[long_commute_pct_col], 2),
        "no_vehicle_pct": np.round(arrs[no_vehicle_pct_col], 2),
    })

    se_basis = "point_only"
    n_high_cv = 0
    if replicates is not None and all(c in replicates for c in cols):
        rep_s = np.zeros((len(geoids), 80), dtype=float)
        for c in cols:
            r_arr = np.asarray(replicates[c], dtype=float)[valid]
            if r_arr.shape[1] != 80:
                raise ValueError(f"replicates[{c!r}] must have 80 columns for ACS SDR")
            rep_s += w[c] * np.clip(r_arr * scales[c], 0.0, 100.0)
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        se = np.sqrt(0.05 * np.sum((rep_s - score[:, None]) ** 2, axis=1))
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where(score > 1e-9, 100.0 * se / score, np.inf)
        unrel = cv > float(max_cv_pct)
        n_high_cv = int(unrel.sum())
        out["score_se"] = np.round(se, 3)
        out["ci_lower"] = np.round(np.clip(score - zcrit * se, 0.0, 100.0), 3)
        out["ci_upper"] = np.round(np.clip(score + zcrit * se, 0.0, 100.0), 3)
        out["cv_pct"] = np.round(cv, 2)
        out["high_cv_flag"] = unrel
        se_basis = "acs_sdr_80_replicates"

    out = out.sort_values("transit_burden_score", ascending=False).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "weights": w,
        "se_basis": se_basis,
        "mean_score": round(float(np.mean(score)), 3),
        "n_high_cv_flagged": n_high_cv,
        "top_transit_need_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Small-area commuting & transit-dependence burden composite (0-100 scale); exploratory mobility equity diagnostic.",
    }
