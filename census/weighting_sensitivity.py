# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 230: Population-weighted vs. unweighted vs. inverse-variance-weighted ecologic sensitivity comparator.

Addresses a classic small-area / county-level research pitfall (Solon, Haider & Wooldridge 2015):
unweighted county regressions treat a 1,000-person county identically to a 5,000,000-person metro,
whereas population-weighted regressions reflect person-level average associations. Comparing all
three side-by-side flags leverage distortions and urban-rural heterogeneity immediately.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def weighting_sensitivity(
    frame: pd.DataFrame,
    outcome_col: str,
    exposure_col: str,
    population_col: str,
    *,
    covariates: Sequence[str] = (),
    outcome_se_col: Optional[str] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compare unweighted OLS, population-weighted WLS, and optional inverse-variance WLS slopes (HC3 SEs)."""
    covs = [str(c) for c in covariates]
    cols = [outcome_col, exposure_col, population_col, *covs]
    if outcome_se_col:
        cols.append(outcome_se_col)
    df = frame[cols].apply(pd.to_numeric, errors="coerce").dropna().copy()
    df = df[df[population_col] > 0].reset_index(drop=True)
    if outcome_se_col:
        df = df[df[outcome_se_col] > 0].reset_index(drop=True)
    if len(df) <= len(covs) + 3:
        raise ValueError(f"insufficient complete rows ({len(df)}) for weighting sensitivity")

    y = df[outcome_col].to_numpy(float)
    X = sm.add_constant(df[[exposure_col, *covs]].astype(float))
    pop = df[population_col].to_numpy(float)
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    def _fit_spec(weights: Optional[np.ndarray]) -> Dict[str, Any]:
        if weights is None:
            fit = sm.OLS(y, X).fit(cov_type="HC3")
        else:
            w_norm = weights / float(np.mean(weights))
            fit = sm.WLS(y, X, weights=w_norm).fit(cov_type="HC3")
        b = float(fit.params[exposure_col])
        se = float(fit.bse[exposure_col])
        return {
            "slope": round(b, 6),
            "se_hc3": round(se, 6),
            "ci_lower": round(b - zcrit * se, 6),
            "ci_upper": round(b + zcrit * se, 6),
            "r2": round(float(fit.rsquared), 4),
        }

    unweighted = _fit_spec(None)
    pop_weighted = _fit_spec(pop)
    ivw = _fit_spec(1.0 / (df[outcome_se_col].to_numpy(float) ** 2)) if outcome_se_col else None

    b_u, b_p = unweighted["slope"], pop_weighted["slope"]
    sign_diverges = bool(b_u * b_p < 0)
    rel_diff_pct = round(100.0 * abs(b_p - b_u) / max(abs(b_u), 1e-12), 2)
    # Effective sample size under population weighting: (sum w)^2 / sum(w^2)
    n_eff_pop = float((np.sum(pop) ** 2) / np.sum(pop ** 2))
    concentration_ratio = round(n_eff_pop / float(len(df)), 4)

    flag = (
        "sign_reversal_under_weighting"
        if sign_diverges
        else ("large_weighting_divergence" if rel_diff_pct >= 25.0 else "weighting_consistent")
    )
    return {
        "ok": True,
        "n_areas": int(len(df)),
        "effective_n_pop_weighted": round(n_eff_pop, 2),
        "pop_weight_concentration_ratio": concentration_ratio,
        "confidence_level": float(confidence_level),
        "unweighted_ols": unweighted,
        "population_weighted_wls": pop_weighted,
        "inverse_variance_wls": ivw,
        "rel_slope_diff_pct": rel_diff_pct,
        "sign_diverges": sign_diverges,
        "sensitivity_flag": flag,
        "note": (
            "Side-by-side unweighted vs. population-weighted WLS (HC3 SEs; Solon, Haider & Wooldridge 2015). "
            "Large divergence indicates effect heterogeneity across small rural vs. large urban areas."
        ),
    }
