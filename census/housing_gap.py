# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 272: Small-area affordable-housing supply deficit estimator (NLIHC Gap-style).

Compares low-income renter households against available affordable rental units to compute:
- ``affordable_units_per_100`` (units available per 100 low-income renter households),
- ``unit_deficit`` (``low_income_renters - affordable_units``, positive = shortage),
with optional ACS 80-replicate SDR standard errors and 90% CIs.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def affordable_housing_deficit(
    frame: pd.DataFrame,
    geoid_col: str,
    low_income_renters_col: str,
    affordable_units_col: str,
    *,
    replicates: Optional[Dict[str, np.ndarray]] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Estimate small-area affordable rental housing deficit and units per 100 low-income renter households."""
    df = frame[[geoid_col, low_income_renters_col, affordable_units_col]].copy()
    renters = pd.to_numeric(df[low_income_renters_col], errors="coerce").to_numpy(float)
    units = pd.to_numeric(df[affordable_units_col], errors="coerce").to_numpy(float)
    valid = np.isfinite(renters) & np.isfinite(units) & (renters > 0) & (units >= 0)
    if not valid.any():
        raise ValueError("no valid rows with positive low-income renters and non-negative units")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    renters, units = renters[valid], units[valid]
    deficit = renters - units
    per_100 = 100.0 * units / renters

    out = pd.DataFrame({
        geoid_col: geoids,
        "low_income_renters": np.round(renters, 0),
        "affordable_units": np.round(units, 0),
        "unit_deficit": np.round(deficit, 0),
        "affordable_units_per_100": np.round(per_100, 1),
    })

    se_basis = "point_only"
    if replicates is not None and low_income_renters_col in replicates and affordable_units_col in replicates:
        r_ren = np.maximum(np.asarray(replicates[low_income_renters_col], dtype=float)[valid], 1e-9)
        r_uni = np.maximum(np.asarray(replicates[affordable_units_col], dtype=float)[valid], 0.0)
        if r_ren.shape[1] != 80 or r_uni.shape[1] != 80:
            raise ValueError("replicates arrays must each have 80 columns for ACS SDR")
        r_def = r_ren - r_uni
        r_p100 = 100.0 * r_uni / r_ren
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        se_def = np.sqrt(0.05 * np.sum((r_def - deficit[:, None]) ** 2, axis=1))
        se_p100 = np.sqrt(0.05 * np.sum((r_p100 - per_100[:, None]) ** 2, axis=1))
        out["deficit_se"] = np.round(se_def, 1)
        out["deficit_ci_lower"] = np.round(deficit - zcrit * se_def, 0)
        out["deficit_ci_upper"] = np.round(deficit + zcrit * se_def, 0)
        out["per_100_se"] = np.round(se_p100, 2)
        se_basis = "acs_sdr_80_replicates"

    out = out.sort_values("affordable_units_per_100", ascending=True).reset_index(drop=True)
    tot_r = float(np.sum(renters))
    tot_u = float(np.sum(units))
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "se_basis": se_basis,
        "total_unit_deficit": round(tot_r - tot_u, 0),
        "aggregate_units_per_100": round(100.0 * tot_u / max(tot_r, 1e-9), 1),
        "n_shortage_areas": int((deficit > 0).sum()),
        "most_severe_shortages": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": "Affordable rental housing supply gap (units per 100 low-income renter households); exploratory housing diagnostic.",
    }
