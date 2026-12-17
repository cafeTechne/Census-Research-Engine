# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 235: Foster-Greer-Thorbecke (FGT) poverty depth (P1) & severity (P2) from ACS C17002 brackets.

Extends headcount poverty (P0) using ACS income-to-poverty ratio brackets:
- ``under_050`` (< 0.50 FPL, midpoint ratio r = 0.25, shortfall g = 0.75)
- ``r050_099`` (0.50 to 0.99 FPL, midpoint ratio r = 0.75, shortfall g = 0.25)
- ``total_pop`` (C17002_001 universe)

Computes:
- Headcount ``P0 = (n_<0.50 + n_0.50_0.99) / N``
- Poverty Gap / Depth ``P1 = (0.75 * n_<0.50 + 0.25 * n_0.50_0.99) / N``
- Poverty Severity ``P2 = (0.75^2 * n_<0.50 + 0.25^2 * n_0.50_0.99) / N``
- Deep-Poverty Share ``deep_share = n_<0.50 / (n_<0.50 + n_0.50_0.99)``
with optional ACS 80-replicate SDR standard errors and 90% CIs.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def fgt_poverty_severity(
    frame: pd.DataFrame,
    geoid_col: str,
    total_col: str,
    under_050_col: str,
    r050_099_col: str,
    *,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute FGT P0 (headcount), P1 (depth), P2 (severity), and deep-poverty share from C17002 brackets."""
    df = frame[[geoid_col, total_col, under_050_col, r050_099_col]].copy()
    tot = pd.to_numeric(df[total_col], errors="coerce").to_numpy(float)
    u50 = pd.to_numeric(df[under_050_col], errors="coerce").to_numpy(float)
    u99 = pd.to_numeric(df[r050_099_col], errors="coerce").to_numpy(float)
    valid = np.isfinite(tot) & np.isfinite(u50) & np.isfinite(u99) & (tot > 0) & (u50 >= 0) & (u99 >= 0)
    if not valid.any():
        raise ValueError("no valid rows with positive universe and non-negative bracket counts")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    tot, u50, u99 = tot[valid], u50[valid], u99[valid]

    def _calc(t: np.ndarray, a: np.ndarray, b: np.ndarray):
        poor = a + b
        p0 = poor / t
        p1 = (0.75 * a + 0.25 * b) / t
        p2 = ((0.75 ** 2) * a + (0.25 ** 2) * b) / t
        deep = np.where(poor > 0, a / np.where(poor > 0, poor, 1.0), 0.0)
        return p0, p1, p2, deep

    p0, p1, p2, deep = _calc(tot, u50, u99)
    out = pd.DataFrame({
        geoid_col: geoids,
        "fgt_p0_headcount": np.round(p0, 5),
        "fgt_p1_depth": np.round(p1, 5),
        "fgt_p2_severity": np.round(p2, 5),
        "deep_poverty_share": np.round(deep, 5),
    })

    se_basis = "point_only"
    if replicates is not None:
        rt = np.asarray(replicates[total_col], dtype=float)[valid]
        ra = np.asarray(replicates[under_050_col], dtype=float)[valid]
        rb = np.asarray(replicates[r050_099_col], dtype=float)[valid]
        if rt.shape[1] != 80 or ra.shape[1] != 80 or rb.shape[1] != 80:
            raise ValueError("replicates arrays must each have 80 columns for ACS SDR")
        rp0, rp1, rp2, _ = _calc(np.maximum(rt, 1e-12), np.maximum(ra, 0.0), np.maximum(rb, 0.0))
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        se_p0 = np.sqrt(0.05 * np.sum((rp0 - p0[:, None]) ** 2, axis=1))
        se_p1 = np.sqrt(0.05 * np.sum((rp1 - p1[:, None]) ** 2, axis=1))
        se_p2 = np.sqrt(0.05 * np.sum((rp2 - p2[:, None]) ** 2, axis=1))
        out["fgt_p1_se"] = np.round(se_p1, 5)
        out["fgt_p1_ci_lower"] = np.round(np.clip(p1 - zcrit * se_p1, 0.0, 1.0), 5)
        out["fgt_p1_ci_upper"] = np.round(np.clip(p1 + zcrit * se_p1, 0.0, 1.0), 5)
        out["fgt_p2_se"] = np.round(se_p2, 5)
        out["fgt_p0_se"] = np.round(se_p0, 5)
        se_basis = "acs_sdr_80_replicates"

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "se_basis": se_basis,
        "mean_p0_headcount": round(float(np.mean(p0)), 5),
        "mean_p1_depth": round(float(np.mean(p1)), 5),
        "mean_p2_severity": round(float(np.mean(p2)), 5),
        "mean_deep_poverty_share": round(float(np.mean(deep)), 5),
        "table": out,
        "note": (
            "Bracket-midpoint FGT indices (Foster, Greer & Thorbecke 1984) from ACS C17002 (<0.50 and 0.50-0.99 FPL); "
            "distinguishes deep poverty from near-threshold poverty."
        ),
    }
