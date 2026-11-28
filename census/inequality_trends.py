# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 254: Multi-period spatial inequality convergence tracker (sigma- & beta-convergence).

Tests whether small-area socioeconomic or mortality disparities narrowed (converged) or widened
(diverged) between two time periods ``t0`` and ``t1``:
- **Sigma-convergence:** Change in cross-area dispersion (SD, IQR, P90-P10 gap) from ``t0`` to ``t1``.
- **Beta-convergence:** Regression of ``(y_t1 - y_t0)`` on ``y_t0`` (HC3 robust SEs); a negative
  slope indicates catch-up/convergence, whereas a positive slope indicates spatial divergence.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def inequality_convergence_test(
    frame: pd.DataFrame,
    geoid_col: str,
    val_t0_col: str,
    val_t1_col: str,
    *,
    population_col: Optional[str] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Evaluate sigma-convergence (dispersion change) and beta-convergence (HC3 OLS/WLS) between two periods."""
    cols = [geoid_col, val_t0_col, val_t1_col]
    if population_col:
        cols.append(population_col)
    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[val_t0_col, val_t1_col]).reset_index(drop=True)
    if population_col:
        df = df[df[population_col] > 0].reset_index(drop=True)
    if len(df) < 5:
        raise ValueError("inequality_convergence_test requires at least 5 complete areas")

    y0 = df[val_t0_col].to_numpy(float)
    y1 = df[val_t1_col].to_numpy(float)
    dy = y1 - y0
    X = sm.add_constant(pd.DataFrame({"y0": y0}))

    if population_col:
        w = df[population_col].to_numpy(float)
        w_norm = w / float(np.mean(w))
        fit = sm.WLS(dy, X, weights=w_norm).fit(cov_type="HC3")
    else:
        fit = sm.OLS(dy, X).fit(cov_type="HC3")

    beta = float(fit.params["y0"])
    se = float(fit.bse["y0"])
    p_val = float(2.0 * stats.norm.sf(abs(beta / se))) if se > 0 else float("nan")
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    sd0, sd1 = float(np.std(y0, ddof=1)), float(np.std(y1, ddof=1))
    iqr0 = float(np.percentile(y0, 75) - np.percentile(y0, 25))
    iqr1 = float(np.percentile(y1, 75) - np.percentile(y1, 25))
    gap0 = float(np.percentile(y0, 90) - np.percentile(y0, 10))
    gap1 = float(np.percentile(y1, 90) - np.percentile(y1, 10))

    sigma_verdict = "sigma_converging" if sd1 < sd0 else ("sigma_diverging" if sd1 > sd0 else "unchanged")
    beta_verdict = (
        "beta_converging"
        if (beta < 0 and np.isfinite(p_val) and p_val < (1.0 - float(confidence_level)))
        else (
            "beta_diverging"
            if (beta > 0 and np.isfinite(p_val) and p_val < (1.0 - float(confidence_level)))
            else "no_statistically_clear_beta_trend"
        )
    )

    return {
        "ok": True,
        "n_areas": int(len(df)),
        "weighted": bool(population_col is not None),
        "sigma_convergence": {
            "sd_t0": round(sd0, 5),
            "sd_t1": round(sd1, 5),
            "sd_change_pct": round(100.0 * (sd1 - sd0) / max(sd0, 1e-12), 2),
            "iqr_t0": round(iqr0, 5),
            "iqr_t1": round(iqr1, 5),
            "p90_p10_t0": round(gap0, 5),
            "p90_p10_t1": round(gap1, 5),
            "verdict": sigma_verdict,
        },
        "beta_convergence": {
            "beta_slope": round(beta, 6),
            "se_hc3": round(se, 6),
            "ci_lower": round(beta - zcrit * se, 6),
            "ci_upper": round(beta + zcrit * se, 6),
            "p_value": round(p_val, 6) if np.isfinite(p_val) else None,
            "verdict": beta_verdict,
        },
        "mean_change": round(float(np.mean(dy)), 5),
        "note": (
            "Sigma-convergence compares cross-area dispersion; beta-convergence tests catch-up vs. divergence "
            "(note Galton's fallacy / regression-to-the-mean when baseline estimates have high survey noise)."
        ),
    }
