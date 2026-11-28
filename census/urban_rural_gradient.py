# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 234: Rural-urban gradient & effect-modification diagnostic for county surveillance frames.

Tests whether an exposure-mortality association (e.g., poverty -> mortality rate ratio) differs
systematically between rural/non-metro and urban/metro areas via a Poisson GLM with an
``exposure x rural`` interaction term (HC3 robust SEs), plus stratum-specific rate ratios.
"""
from __future__ import annotations

from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def urban_rural_effect_modification(
    frame: pd.DataFrame,
    deaths_col: str,
    population_col: str,
    exposure_col: str,
    rural_indicator_col: str,
    *,
    confounders: Sequence[str] = (),
    exposure_scale: float = 1.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Fit Poisson GLM with ``exposure x rural`` interaction (HC3 SEs) and report stratum-specific RRs.

    ``rural_indicator_col`` should be binary (0 = urban/metro reference, 1 = rural/non-metro).
    """
    if exposure_scale <= 0 or not np.isfinite(exposure_scale):
        raise ValueError("exposure_scale must be finite and positive")
    confs = [str(c) for c in confounders]
    cols = [deaths_col, population_col, exposure_col, rural_indicator_col, *confs]
    df = frame[cols].apply(pd.to_numeric, errors="coerce").dropna().copy()
    df = df[(df[deaths_col] >= 0) & (df[population_col] > 0)].reset_index(drop=True)
    if len(df) <= len(confs) + 5:
        raise ValueError(f"insufficient complete rows ({len(df)}) for urban-rural interaction")

    r_vals = (df[rural_indicator_col].to_numpy(float) > 0.5).astype(float)
    if r_vals.sum() < 3 or (1.0 - r_vals).sum() < 3:
        raise ValueError("need at least 3 urban and 3 rural areas to test effect modification")

    exp_s = df[exposure_col].to_numpy(float) / float(exposure_scale)
    y = df[deaths_col].to_numpy(float)
    off = np.log(df[population_col].to_numpy(float))
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    X_dict: Dict[str, Any] = {
        "const": np.ones(len(df), dtype=float),
        "exposure": exp_s,
        "rural": r_vals,
        "exposure_x_rural": exp_s * r_vals,
    }
    for c in confs:
        X_dict[c] = df[c].to_numpy(float)
    X = pd.DataFrame(X_dict)

    fit = sm.GLM(y, X, family=sm.families.Poisson(), offset=off).fit(cov_type="HC3")
    cov = fit.cov_params()

    b_u = float(fit.params["exposure"])
    se_u = float(fit.bse["exposure"])

    b_int = float(fit.params["exposure_x_rural"])
    se_int = float(fit.bse["exposure_x_rural"])
    p_int = float(2.0 * stats.norm.sf(abs(b_int / se_int))) if se_int > 0 else float("nan")

    # Rural slope = b_u + b_int; var = Var(b_u) + Var(b_int) + 2 Cov(b_u, b_int)
    b_r = b_u + b_int
    var_r = float(
        cov.loc["exposure", "exposure"]
        + cov.loc["exposure_x_rural", "exposure_x_rural"]
        + 2.0 * cov.loc["exposure", "exposure_x_rural"]
    )
    se_r = float(np.sqrt(max(var_r, 1e-12)))

    def _rr_pack(b: float, se: float) -> Dict[str, float]:
        return {
            "log_rr": round(b, 6),
            "se": round(se, 6),
            "rr": round(float(np.exp(b)), 4),
            "ci_lower": round(float(np.exp(b - zcrit * se)), 4),
            "ci_upper": round(float(np.exp(b + zcrit * se)), 4),
        }

    return {
        "ok": True,
        "n_obs": int(len(df)),
        "n_urban": int((1.0 - r_vals).sum()),
        "n_rural": int(r_vals.sum()),
        "exposure_scale": float(exposure_scale),
        "confidence_level": float(confidence_level),
        "urban_rr": _rr_pack(b_u, se_u),
        "rural_rr": _rr_pack(b_r, se_r),
        "ratio_of_rrs_rural_vs_urban": _rr_pack(b_int, se_int),
        "interaction_p_value": round(p_int, 6) if np.isfinite(p_int) else None,
        "heterogeneity_detected": bool(np.isfinite(p_int) and p_int < (1.0 - float(confidence_level))),
        "validated": False,
        "note": "Exploratory HC3 Poisson effect-modification diagnostic (rural vs. urban slope divergence).",
    }
