# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 262: Uncertainty-aware small-area league-table rank intervals (Monte Carlo).

Prevents over-interpreting noisy county or tract rankings (Goldstein & Spiegelhalter 1996):
given point estimates and standard errors (e.g., ACS estimates or BYM2 log-RRs), draws
``n_draws`` parametric realizations and reports each area's point rank, 90% rank interval
``[rank_ci_lower, rank_ci_upper]``, and probability of belonging to the top-``top_k`` highest-need areas.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd


def league_table_rank_intervals(
    frame: pd.DataFrame,
    geoid_col: str,
    estimate_col: str,
    se_col: str,
    *,
    higher_is_worse: bool = True,
    top_k: int = 10,
    n_draws: int = 2000,
    confidence_level: float = 0.90,
    seed: int = 262,
) -> Dict[str, Any]:
    """Compute Monte Carlo rank intervals and P(rank <= top_k) for a small-area league table."""
    df = frame[[geoid_col, estimate_col, se_col]].copy()
    df[estimate_col] = pd.to_numeric(df[estimate_col], errors="coerce")
    df[se_col] = pd.to_numeric(df[se_col], errors="coerce")
    df = df.dropna().copy()
    df = df[df[se_col] >= 0].reset_index(drop=True)
    n = len(df)
    if n < 2:
        raise ValueError("league_table_rank_intervals requires at least 2 valid areas")

    est = df[estimate_col].to_numpy(float)
    se = df[se_col].to_numpy(float)
    sign = -1.0 if higher_is_worse else 1.0  # rank 1 = highest value when higher_is_worse=True

    # Point ranks (1-based)
    pt_order = np.argsort(sign * est, kind="mergesort")
    pt_ranks = np.empty(n, dtype=int)
    pt_ranks[pt_order] = np.arange(1, n + 1)

    rng = np.random.default_rng(seed)
    draws = est[:, None] + se[:, None] * rng.standard_normal((n, int(n_draws)))
    # Vectorized column-wise ranking: argsort twice gives 0-based ranks
    order_mc = np.argsort(sign * draws, axis=0)
    ranks_mc = np.empty_like(order_mc)
    rows_idx = np.arange(n)[:, None]
    cols_idx = np.arange(int(n_draws))[None, :]
    ranks_mc[order_mc, cols_idx] = rows_idx + 1

    alpha = 1.0 - float(confidence_level)
    lo_q = np.quantile(ranks_mc, alpha / 2.0, axis=1)
    hi_q = np.quantile(ranks_mc, 1.0 - alpha / 2.0, axis=1)
    k_eff = min(max(int(top_k), 1), n)
    p_top_k = np.mean(ranks_mc <= k_eff, axis=1)

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "estimate": est,
        "se": se,
        "point_rank": pt_ranks,
        "rank_ci_lower": np.round(lo_q, 1),
        "rank_ci_upper": np.round(hi_q, 1),
        "rank_ci_width": np.round(hi_q - lo_q, 1),
        f"p_in_top_{k_eff}": np.round(p_top_k, 4),
    }).sort_values(["point_rank", geoid_col]).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": n,
        "top_k": k_eff,
        "n_draws": int(n_draws),
        "confidence_level": float(confidence_level),
        "median_rank_ci_width": round(float(np.median(hi_q - lo_q)), 2),
        "n_certain_top_k_p80": int((p_top_k >= 0.80).sum()),
        "top_ranked": out.head(k_eff).to_dict(orient="records"),
        "table": out,
        "note": (
            "Parametric Monte Carlo league-table rank intervals (Goldstein & Spiegelhalter 1996); "
            "wide rank intervals warn against over-interpreting small rank differences."
        ),
    }
