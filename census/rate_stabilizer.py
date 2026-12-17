# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 241: Empirical-Bayes conjugate rate stabilizer (Poisson-Gamma & Beta-Binomial) for rare events.

Stabilizes noisy small-area rare-event surveillance rates (e.g., infant mortality, maternal
mortality, rare cancer incidence) by shrinking raw rates toward the empirical prior mean using
method-of-moments Empirical Bayes (Marshall 1991; Clayton & Kaldor 1987), returning exact
conjugate 90% credible intervals and shrinkage weights ``B_i``.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd
from scipy import stats


def stabilize_rare_rates(
    frame: pd.DataFrame,
    geoid_col: str,
    events_col: str,
    denominator_col: str,
    *,
    model: str = "poisson_gamma",
    rate_multiplier: float = 1_000.0,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Empirical-Bayes shrinkage of small-area rare event rates (``poisson_gamma`` or ``beta_binomial``)."""
    if model not in ("poisson_gamma", "beta_binomial"):
        raise ValueError("model must be 'poisson_gamma' or 'beta_binomial'")
    df = frame[[geoid_col, events_col, denominator_col]].copy()
    y = pd.to_numeric(df[events_col], errors="coerce").to_numpy(float)
    n = pd.to_numeric(df[denominator_col], errors="coerce").to_numpy(float)
    valid = np.isfinite(y) & np.isfinite(n) & (y >= 0) & (n > 0)
    if valid.sum() < 3:
        raise ValueError("stabilize_rare_rates requires at least 3 valid areas")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    y, n = y[valid], n[valid]
    if model == "beta_binomial" and np.any(y > n):
        raise ValueError("beta_binomial requires events <= denominator for all areas")

    raw_rate = y / n
    m_bar = float(np.sum(y) / np.sum(n))
    tail = (1.0 - float(confidence_level)) / 2.0

    if model == "poisson_gamma":
        # Marshall (1991) weighted method-of-moments for Gamma(alpha, beta) prior on rate lambda
        s2 = float(np.sum(n * (raw_rate - m_bar) ** 2) / np.sum(n))
        v_hat = max(s2 - m_bar / float(np.mean(n)), 1e-12)
        alpha = max((m_bar ** 2) / v_hat, 1e-3)
        beta = max(m_bar / v_hat, 1e-3)
        post_a = alpha + y
        post_b = beta + n
        eb_rate = post_a / post_b
        shrinkage = beta / post_b  # weight placed on prior mean
        lo = stats.gamma.ppf(tail, a=post_a, scale=1.0 / post_b)
        hi = stats.gamma.ppf(1.0 - tail, a=post_a, scale=1.0 / post_b)
        prior_params = {"alpha": round(alpha, 4), "beta": round(beta, 4)}
    else:
        # Beta-Binomial method-of-moments for Beta(a, b) prior on proportion p
        p_bar = np.clip(m_bar, 1e-6, 1.0 - 1e-6)
        s2 = float(np.sum(n * (raw_rate - p_bar) ** 2) / np.sum(n))
        v_hat = max(s2 - p_bar * (1.0 - p_bar) / float(np.mean(n)), 1e-12)
        m_prior = max(p_bar * (1.0 - p_bar) / v_hat - 1.0, 1.0)
        a0 = max(p_bar * m_prior, 1e-3)
        b0 = max((1.0 - p_bar) * m_prior, 1e-3)
        post_a = a0 + y
        post_b = b0 + (n - y)
        eb_rate = post_a / (post_a + post_b)
        shrinkage = (a0 + b0) / (a0 + b0 + n)
        lo = stats.beta.ppf(tail, post_a, post_b)
        hi = stats.beta.ppf(1.0 - tail, post_a, post_b)
        prior_params = {"a0": round(float(a0), 4), "b0": round(float(b0), 4)}

    out = pd.DataFrame({
        geoid_col: geoids,
        "raw_rate": np.round(raw_rate * rate_multiplier, 4),
        "eb_rate": np.round(eb_rate * rate_multiplier, 4),
        "ci_lower": np.round(lo * rate_multiplier, 4),
        "ci_upper": np.round(hi * rate_multiplier, 4),
        "shrinkage_weight": np.round(shrinkage, 4),
    })
    return {
        "ok": True,
        "model": model,
        "n_areas": int(len(out)),
        "rate_multiplier": float(rate_multiplier),
        "pooled_rate": round(m_bar * rate_multiplier, 4),
        "prior_params": prior_params,
        "mean_shrinkage_weight": round(float(np.mean(shrinkage)), 4),
        "raw_rate_sd": round(float(np.std(raw_rate * rate_multiplier)), 4),
        "eb_rate_sd": round(float(np.std(eb_rate * rate_multiplier)), 4),
        "table": out,
        "note": (
            f"Empirical-Bayes {model} conjugate rate shrinkage (Marshall 1991); small-denominator areas "
            "receive higher shrinkage toward the pooled rate (exploratory surveillance stabilizer)."
        ),
    }
