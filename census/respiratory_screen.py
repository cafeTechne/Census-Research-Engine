# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 276: Small-area air-quality & respiratory burden sensitivity screen.

Pairs ambient particulate/environmental exposure (e.g., PM2.5) with respiratory
or CLRD mortality counts and sensitive-population shares (elderly/children),
fitting unadjusted and confounder-adjusted HC3 Poisson GLMs, computing
VanderWeele & Ding E-values for unmeasured confounding sensitivity, and
flagging dual-burden communities without emitting small cell counts 1-9.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def _e_value(rr: float) -> float:
    """VanderWeele & Ding (2017) E-value for a rate ratio."""
    if not np.isfinite(rr) or rr <= 0:
        return float("nan")
    eff = rr if rr >= 1.0 else (1.0 / rr)
    return float(eff + np.sqrt(eff * max(eff - 1.0, 0.0)))


def respiratory_burden_screen(
    frame: pd.DataFrame,
    deaths_col: str,
    population_col: str,
    exposure_col: str,
    *,
    id_col: str = "geoid",
    confounders: Sequence[str] = (),
    sensitive_cols: Sequence[str] = (),
    exposure_scale: float = 1.0,
    confidence_level: float = 0.90,
    high_quantile: float = 0.75,
) -> Dict[str, Any]:
    """Screen small-area air-quality exposure vs. respiratory mortality with HC3 Poisson RRs and E-values."""
    if exposure_scale <= 0 or not np.isfinite(exposure_scale):
        raise ValueError("exposure_scale must be finite and positive")
    if not (0.5 < confidence_level < 1.0):
        raise ValueError("confidence_level must be in (0.5, 1.0)")

    confs = [str(c) for c in confounders]
    sens = [str(c) for c in sensitive_cols]
    num_cols = list(dict.fromkeys([deaths_col, population_col, exposure_col, *confs, *sens]))
    work = frame.copy()
    for c in num_cols:
        work[c] = pd.to_numeric(work[c], errors="coerce")

    valid_mask = (
        work[[deaths_col, population_col, exposure_col, *confs]].notna().all(axis=1)
        & (work[deaths_col] >= 0)
        & (work[population_col] > 0)
    )
    df = work.loc[valid_mask].reset_index(drop=True)
    if len(df) <= len(confs) + 5:
        raise ValueError(f"insufficient complete rows ({len(df)}) for respiratory burden screen")

    y = df[deaths_col].to_numpy(dtype=float, copy=True)
    pop = df[population_col].to_numpy(dtype=float, copy=True)
    off = np.log(pop)
    exp_s = df[exposure_col].to_numpy(dtype=float, copy=True) / float(exposure_scale)
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))

    def _fit_poisson(extra_cols: Sequence[str]) -> Dict[str, Any]:
        x_dict: Dict[str, Any] = {
            "const": np.ones(len(df), dtype=float),
            "exposure": exp_s,
        }
        for c in extra_cols:
            x_dict[c] = df[c].to_numpy(dtype=float, copy=True)
        X = pd.DataFrame(x_dict)
        fit = sm.GLM(y, X, family=sm.families.Poisson(), offset=off).fit(cov_type="HC3")
        b = float(fit.params["exposure"])
        se = float(fit.bse["exposure"])
        rr = float(np.exp(b))
        ci_lo = float(np.exp(b - zcrit * se))
        ci_hi = float(np.exp(b + zcrit * se))
        p_val = float(2.0 * stats.norm.sf(abs(b / se))) if se > 0 else float("nan")
        # E-value for CI bound closest to 1.0
        if ci_lo <= 1.0 <= ci_hi:
            e_ci = 1.0
        else:
            bound = ci_lo if rr >= 1.0 else ci_hi
            e_ci = _e_value(bound)
        return {
            "log_rr": round(b, 6),
            "se": round(se, 6),
            "rr": round(rr, 4),
            "ci_lower": round(ci_lo, 4),
            "ci_upper": round(ci_hi, 4),
            "p_value": round(p_val, 6) if np.isfinite(p_val) else None,
            "e_value_point": round(_e_value(rr), 3),
            "e_value_ci_bound": round(e_ci, 3),
        }

    unadj = _fit_poisson(())
    adj = _fit_poisson(confs) if confs else unadj

    attenuation_pct: Optional[float] = None
    if confs and abs(unadj["log_rr"]) > 1e-9:
        attenuation_pct = round(100.0 * (1.0 - adj["log_rr"] / unadj["log_rr"]), 2)

    sign_reversal = bool(confs and (unadj["log_rr"] * adj["log_rr"] < 0.0))
    calibration_warnings: List[str] = []
    if not confs:
        calibration_warnings.append(
            "No confounders supplied: unadjusted county mortality models can suffer severe age/smoking/rurality Simpson's Paradox."
        )
    if sign_reversal:
        calibration_warnings.append(
            f"Sign reversal (Simpson's Paradox) detected: unadjusted RR={unadj['rr']} vs adjusted RR={adj['rr']}."
        )

    # Dual-burden community screening (without exposing raw counts 1-9)
    exp_raw = df[exposure_col].to_numpy(dtype=float, copy=True)
    exp_cut = float(np.nanquantile(exp_raw, high_quantile))
    rate_100k = 100_000.0 * y / pop
    if sens:
        sens_matrix = np.column_stack([
            pd.Series(df[c].to_numpy(dtype=float, copy=True)).rank(pct=True).to_numpy(dtype=float)
            for c in sens
        ])
        sens_score = np.nanmean(sens_matrix, axis=1)
        sens_cut = float(np.nanquantile(sens_score, high_quantile))
        dual_mask = (exp_raw >= exp_cut) & (sens_score >= sens_cut)
    else:
        rate_cut = float(np.nanquantile(rate_100k, high_quantile))
        sens_score = pd.Series(rate_100k).rank(pct=True).to_numpy(dtype=float)
        dual_mask = (exp_raw >= exp_cut) & (rate_100k >= rate_cut)

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    dual_areas: List[Dict[str, Any]] = []
    for idx in np.where(dual_mask)[0]:
        dual_areas.append(
            {
                id_col: ids[int(idx)],
                "exposure": round(float(exp_raw[int(idx)]), 3),
                "sensitivity_rank_pct": round(float(sens_score[int(idx)] * 100.0), 1),
                "population": int(round(float(pop[int(idx)]))),
            }
        )
    dual_areas.sort(key=lambda r: (r["exposure"], r["sensitivity_rank_pct"]), reverse=True)

    return {
        "ok": True,
        "n_obs": int(len(df)),
        "exposure_col": exposure_col,
        "exposure_scale": float(exposure_scale),
        "confounders": confs,
        "confidence_level": float(confidence_level),
        "unadjusted": unadj,
        "adjusted": adj,
        "confounding_attenuation_pct": attenuation_pct,
        "sign_reversal_detected": sign_reversal,
        "calibration_warnings": calibration_warnings,
        "n_dual_burden_areas": int(len(dual_areas)),
        "dual_burden_population": int(sum(r["population"] for r in dual_areas)),
        "top_dual_burden_areas": dual_areas[:15],
        "validated": False,
        "note": (
            "Exploratory HC3 Poisson air-quality & respiratory burden sensitivity screen with "
            "VanderWeele-Ding E-values. Raw small cell counts 1-9 are never emitted."
        ),
    }
