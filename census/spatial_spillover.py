# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 239: Spatial spillover & neighbor-exposure decomposition (SLX model, HC3 SEs).

Decomposes an area-level association into:
- **Direct (own-area) effect** ``beta_direct`` of ``X_i``,
- **Indirect (neighbor spillover) effect** ``beta_spillover`` of the row-standardized neighbor
  average ``(W X)_i``, and
- **Total contextual effect** ``beta_total = beta_direct + beta_spillover`` with exact delta-method
  HC3 standard error, handling isolated islands cleanly (zero neighbor lag).
"""
from __future__ import annotations

from typing import Any, Dict, Sequence, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def _row_standardized_lag(values: np.ndarray, edges: Sequence[Tuple[int, int]]) -> Tuple[np.ndarray, np.ndarray]:
    """Compute row-standardized neighbor mean (WX)_i and boolean mask of areas with >= 1 neighbor."""
    n = len(values)
    adj: list[set[int]] = [set() for _ in range(n)]
    for a, b in edges:
        if 0 <= a < n and 0 <= b < n and a != b:
            adj[a].add(b)
            adj[b].add(a)
    lag = np.zeros(n, dtype=float)
    has_nbr = np.zeros(n, dtype=bool)
    for i in range(n):
        if adj[i]:
            lag[i] = float(np.mean(values[sorted(adj[i])]))
            has_nbr[i] = True
        else:
            lag[i] = float(np.mean(values))  # isolated island centered at global mean
    return lag, has_nbr


def spatial_spillover_decomposition(
    frame: pd.DataFrame,
    outcome_col: str,
    exposure_col: str,
    edges: Sequence[Tuple[int, int]],
    *,
    covariates: Sequence[str] = (),
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Fit SLX (Spatial Lag of X) regression decomposing own-area direct vs. neighbor spillover effects."""
    n = len(frame)
    covs = [str(c) for c in covariates]
    y = pd.to_numeric(frame[outcome_col], errors="coerce").to_numpy(float)
    x = pd.to_numeric(frame[exposure_col], errors="coerce").to_numpy(float)
    if not (np.isfinite(y).all() and np.isfinite(x).all()):
        raise ValueError("outcome and exposure must be complete and finite (aligned with 0-based edges)")

    wx, has_nbr = _row_standardized_lag(x, edges)
    if not has_nbr.any():
        raise ValueError("spatial_spillover_decomposition requires at least one valid spatial edge")
    X_dict: Dict[str, Any] = {
        "const": np.ones(n, dtype=float),
        "direct_x": x,
        "spillover_wx": wx,
    }
    for c in covs:
        cv = pd.to_numeric(frame[c], errors="coerce").to_numpy(float)
        if not np.isfinite(cv).all():
            raise ValueError(f"covariate {c!r} must be complete and finite")
        X_dict[c] = cv
    X = pd.DataFrame(X_dict)

    fit = sm.OLS(y, X).fit(cov_type="HC3")
    cov = fit.cov_params()
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    b_d = float(fit.params["direct_x"])
    se_d = float(fit.bse["direct_x"])
    b_s = float(fit.params["spillover_wx"])
    se_s = float(fit.bse["spillover_wx"])
    p_s = float(2.0 * stats.norm.sf(abs(b_s / se_s))) if se_s > 0 else float("nan")

    b_tot = b_d + b_s
    var_tot = float(
        cov.loc["direct_x", "direct_x"]
        + cov.loc["spillover_wx", "spillover_wx"]
        + 2.0 * cov.loc["direct_x", "spillover_wx"]
    )
    se_tot = float(np.sqrt(max(var_tot, 1e-12)))

    def _pack(b: float, se: float) -> Dict[str, float]:
        return {
            "estimate": round(b, 6),
            "se_hc3": round(se, 6),
            "ci_lower": round(b - zcrit * se, 6),
            "ci_upper": round(b + zcrit * se, 6),
        }

    return {
        "ok": True,
        "n_areas": n,
        "n_islands": int((~has_nbr).sum()),
        "r2": round(float(fit.rsquared), 4),
        "confidence_level": float(confidence_level),
        "direct_effect": _pack(b_d, se_d),
        "spillover_effect": _pack(b_s, se_s),
        "total_effect": _pack(b_tot, se_tot),
        "spillover_p_value": round(p_s, 6) if np.isfinite(p_s) else None,
        "spillover_significant": bool(np.isfinite(p_s) and p_s < (1.0 - float(confidence_level))),
        "validated": False,
        "note": "Exploratory SLX (Spatial Lag of X) direct vs. neighbor-spillover decomposition (HC3 SEs).",
    }
