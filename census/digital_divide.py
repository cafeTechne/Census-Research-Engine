# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 243: Digital-divide & telehealth readiness small-area gap analyzer.

Combines ACS broadband/internet subscription gaps (e.g., B28002 no-internet & no-broadband shares)
with elderly (65+) and poverty vulnerability to identify telehealth-underserved communities,
propagating ACS 80-replicate SDR standard errors and CV reliability flags.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def telehealth_readiness_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    no_broadband_col: str,
    no_computer_col: str,
    pct_65_plus_col: str,
    *,
    poverty_col: Optional[str] = None,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    max_cv_pct: float = 30.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute a 0-100 Telehealth Access Barrier Score (higher = greater barrier) with optional SDR SEs."""
    cols = [no_broadband_col, no_computer_col, pct_65_plus_col]
    if poverty_col:
        cols.append(poverty_col)
    unique_cols = list(dict.fromkeys(cols))
    select_cols = list(dict.fromkeys([geoid_col, *unique_cols]))
    df = frame[select_cols].copy()
    for c in unique_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[unique_cols].notna().all(axis=1).to_numpy()
    if not valid.any():
        raise ValueError("no complete rows for telehealth readiness screen")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    arrs: Dict[str, np.ndarray] = {}
    scales: Dict[str, float] = {}
    for c in unique_cols:
        v = df.loc[valid, c].to_numpy(float)
        sf = 100.0 if float(np.nanmax(v)) <= 1.05 else 1.0
        arrs[c] = np.clip(v * sf, 0.0, 100.0)
        scales[c] = sf

    if poverty_col:
        weight_pairs = [(no_broadband_col, 0.40), (no_computer_col, 0.25), (pct_65_plus_col, 0.20), (poverty_col, 0.15)]
    else:
        weight_pairs = [(no_broadband_col, 0.45), (no_computer_col, 0.30), (pct_65_plus_col, 0.25)]
    w: Dict[str, float] = {}
    for col, wt in weight_pairs:
        w[col] = round(w.get(col, 0.0) + wt, 10)

    barrier = sum(w[c] * arrs[c] for c in unique_cols)
    readiness = 100.0 - barrier

    out = pd.DataFrame({
        geoid_col: geoids,
        "telehealth_barrier_score": np.round(barrier, 3),
        "telehealth_readiness_score": np.round(readiness, 3),
        "no_broadband_pct": np.round(arrs[no_broadband_col], 2),
        "no_computer_pct": np.round(arrs[no_computer_col], 2),
        "pct_65_plus": np.round(arrs[pct_65_plus_col], 2),
    })

    se_basis = "point_only"
    n_high_cv = 0
    if replicates is not None and all(c in replicates for c in unique_cols):
        rep_b = np.zeros((len(geoids), 80), dtype=float)
        for c in unique_cols:
            r_arr = np.asarray(replicates[c], dtype=float)[valid]
            if r_arr.shape[1] != 80:
                raise ValueError(f"replicates[{c!r}] must have 80 columns for ACS SDR")
            rep_b += w[c] * np.clip(r_arr * scales[c], 0.0, 100.0)
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        se = np.sqrt(0.05 * np.sum((rep_b - barrier[:, None]) ** 2, axis=1))
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where(barrier > 1e-9, 100.0 * se / barrier, np.inf)
        unrel = cv > float(max_cv_pct)
        n_high_cv = int(unrel.sum())
        out["barrier_se"] = np.round(se, 3)
        out["barrier_ci_lower"] = np.round(np.clip(barrier - zcrit * se, 0.0, 100.0), 3)
        out["barrier_ci_upper"] = np.round(np.clip(barrier + zcrit * se, 0.0, 100.0), 3)
        out["cv_pct"] = np.round(cv, 2)
        out["high_cv_flag"] = unrel
        se_basis = "acs_sdr_80_replicates"

    out = out.sort_values("telehealth_barrier_score", ascending=False).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "weights": w,
        "se_basis": se_basis,
        "mean_barrier_score": round(float(np.mean(barrier)), 3),
        "n_high_cv_flagged": n_high_cv,
        "highest_barrier_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Small-area digital-divide & telehealth barrier composite (0-100 scale); exploratory targeting diagnostic.",
    }
