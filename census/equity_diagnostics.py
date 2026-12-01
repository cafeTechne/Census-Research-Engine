# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 219: Pro-social public-health equity & uncertainty-aware small-area targeting diagnostics.

Provides:
1. ``erreygers_concentration_index``: Erreygers (2009) & Wagstaff (2005) bounded concentration indices
   for socioeconomic health inequality (scale-invariant, mirror-symmetric, bounded in [-1, 1]), with
   optional ACS 80-replicate SDR standard errors and 90% CIs.
2. ``equity_priority_screen``: Uncertainty-aware small-area priority targeting that pairs point
   estimates with sampling-error CVs, exceedance probabilities P(need > threshold), and reliability
   tiers so public-health/funding allocation is not misled by noisy small-area estimates.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats

Z90 = float(stats.norm.ppf(0.95))


def _weighted_fractional_rank(rank_var: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Compute weighted fractional socioeconomic rank R_i in (0, 1) handling ties cleanly."""
    order = np.argsort(rank_var, kind="mergesort")
    w_ord = weights[order]
    r_ord = rank_var[order]
    total_w = float(np.sum(w_ord))
    if total_w <= 0:
        raise ValueError("total weight must be positive")
    cum_w = np.cumsum(w_ord)
    # Midpoint fractional rank per observation, then average across tied rank_var values
    frac_ord = (cum_w - 0.5 * w_ord) / total_w
    # Handle ties by averaging fractional rank over identical rank_var values
    uniq, inv, counts = np.unique(r_ord, return_inverse=True, return_counts=True)
    if len(uniq) < len(r_ord):
        for g in np.flatnonzero(counts > 1):
            mask = inv == g
            w_g = w_ord[mask]
            frac_ord[mask] = float(np.sum(w_g * frac_ord[mask]) / np.sum(w_g))
    out = np.empty_like(frac_ord)
    out[order] = frac_ord
    return out


def erreygers_concentration_index(
    outcome: Any,
    rank_var: Any,
    *,
    weights: Optional[Any] = None,
    outcome_min: float = 0.0,
    outcome_max: float = 1.0,
    outcome_replicates: Optional[Any] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute Erreygers (2009) and Wagstaff (2005) bounded concentration indices.

    Positive values indicate the health outcome is concentrated among higher ``rank_var`` areas/groups;
    negative values indicate concentration among lower ``rank_var`` areas/groups (e.g., higher poverty
    or lower income). Supply ``outcome_replicates`` of shape ``(n, 80)`` for ACS SDR 90% CIs.
    """
    h = np.asarray(outcome, dtype=float)
    x = np.asarray(rank_var, dtype=float)
    w = np.ones_like(h) if weights is None else np.asarray(weights, dtype=float)
    mask = np.isfinite(h) & np.isfinite(x) & np.isfinite(w) & (w > 0)
    h, x, w = h[mask], x[mask], w[mask]
    if len(h) < 3:
        raise ValueError("erreygers_concentration_index requires at least 3 complete observations")
    span = float(outcome_max) - float(outcome_min)
    if span <= 0:
        raise ValueError("outcome_max must be strictly greater than outcome_min")

    w_norm = w / float(np.sum(w))
    R = _weighted_fractional_rank(x, w_norm)

    def _compute(vals: np.ndarray) -> tuple[float, float, float]:
        mu = float(np.sum(w_norm * vals))
        cov_hr = float(np.sum(w_norm * (vals - mu) * (R - 0.5)))
        erreygers = float(np.clip(8.0 * cov_hr / span, -1.0, 1.0))
        denom_w = (mu - outcome_min) * (outcome_max - mu)
        wagstaff = float(np.clip(2.0 * span * cov_hr / denom_w, -1.0, 1.0)) if denom_w > 1e-12 else float("nan")
        return erreygers, wagstaff, mu

    e_idx, w_idx, mu = _compute(h)
    zcrit = float(stats.norm.ppf(0.5 + confidence_level / 2.0))
    se_e: Optional[float] = None
    ci_e: Optional[list[float]] = None
    se_basis = "point_only"

    if outcome_replicates is not None:
        rep = np.asarray(outcome_replicates, dtype=float)[mask]
        if rep.ndim != 2 or rep.shape[1] != 80:
            raise ValueError("outcome_replicates must have shape (n, 80) for ACS SDR")
        e_reps = np.array([_compute(rep[:, r])[0] for r in range(80)], dtype=float)
        se_e = float(np.sqrt(0.05 * np.sum((e_reps - e_idx) ** 2)))
        ci_e = [round(max(-1.0, e_idx - zcrit * se_e), 5), round(min(1.0, e_idx + zcrit * se_e), 5)]
        se_basis = "acs_sdr_80_replicates"

    return {
        "ok": True,
        "n_obs": int(len(h)),
        "weighted_mean": round(mu, 6),
        "erreygers_index": round(e_idx, 5),
        "wagstaff_index": round(w_idx, 5) if np.isfinite(w_idx) else None,
        "se_erreygers": round(se_e, 5) if se_e is not None else None,
        "ci_erreygers": ci_e,
        "confidence_level": float(confidence_level),
        "se_basis": se_basis,
        "outcome_bounds": [float(outcome_min), float(outcome_max)],
        "validated": False,
        "note": "Erreygers (2009) & Wagstaff (2005) bounded concentration indices; exploratory diagnostic.",
    }


def equity_priority_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    need_col: str,
    need_se_col: str,
    *,
    threshold: Optional[float] = None,
    top_k: int = 15,
    max_cv_pct: float = 30.0,
) -> Dict[str, Any]:
    """Screen and rank small areas by public-health/equity need while gating for ACS sampling noise.

    Computes per-area ``cv_pct``, ``p_above_threshold``, and ``reliability_tier``:
    - ``reliable`` (CV <= 12%)
    - ``caution`` (12% < CV <= ``max_cv_pct``)
    - ``unreliable_high_cv`` (CV > ``max_cv_pct`` — flagged so targeting isn't driven by noise)
    """
    df = frame[[geoid_col, need_col, need_se_col]].copy()
    df[need_col] = pd.to_numeric(df[need_col], errors="coerce")
    df[need_se_col] = pd.to_numeric(df[need_se_col], errors="coerce")
    df = df.dropna(subset=[need_col, need_se_col]).copy()
    df = df[df[need_se_col] >= 0].reset_index(drop=True)
    if df.empty:
        raise ValueError("no valid rows with finite need and non-negative SE")

    est = df[need_col].to_numpy(float)
    se = df[need_se_col].to_numpy(float)
    thr = float(np.nanpercentile(est, 75)) if threshold is None else float(threshold)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv_pct = np.where(np.abs(est) > 1e-12, 100.0 * se / np.abs(est), np.inf)
    se_safe = np.where(se > 0, se, 1.0)
    p_above = np.where(se > 0, 1.0 - stats.norm.cdf((thr - est) / se_safe), (est > thr).astype(float))

    tier = np.where(
        cv_pct <= 12.0,
        "reliable",
        np.where(cv_pct <= float(max_cv_pct), "caution", "unreliable_high_cv"),
    )
    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "need_estimate": est,
        "need_se": se,
        "ci90_lower": est - Z90 * se,
        "ci90_upper": est + Z90 * se,
        "cv_pct": np.round(cv_pct, 2),
        "p_above_threshold": np.round(p_above, 4),
        "reliability_tier": tier,
    })
    # Rank by exceedance probability (uncertainty-aware) then point estimate
    out = out.sort_values(["p_above_threshold", "need_estimate"], ascending=[False, False]).reset_index(drop=True)
    out["uncertainty_aware_rank"] = np.arange(1, len(out) + 1)
    top_df = out.head(max(int(top_k), 1))
    n_unrel_top = int((top_df["reliability_tier"] == "unreliable_high_cv").sum())

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "threshold_used": round(thr, 6),
        "max_cv_pct": float(max_cv_pct),
        "n_reliable": int((out["reliability_tier"] == "reliable").sum()),
        "n_caution": int((out["reliability_tier"] == "caution").sum()),
        "n_unreliable_high_cv": int((out["reliability_tier"] == "unreliable_high_cv").sum()),
        "top_k_unreliable_count": n_unrel_top,
        "table": out,
        "top_priority": top_df.to_dict(orient="records"),
        "note": (
            f"Areas ranked by P(need > {thr:.4g}) to avoid noise-driven targeting; "
            f"{n_unrel_top} of top-{len(top_df)} areas have CV > {max_cv_pct:g}% and warrant small-area smoothing (Fay-Herriot / BYM2)."
        ),
    }
