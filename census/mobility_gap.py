# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 274: Cross-tier socioeconomic mobility & opportunity-gap comparison (non-parametric).

Compares any continuous small-area opportunity or health metric across 2+ geographic tiers
(e.g., urban / suburban / rural, or ERS typology codes) using:
- Per-tier median, IQR, and mean,
- Kruskal-Wallis omnibus test for between-tier heterogeneity,
- All pairwise Mann-Whitney U tests with Benjamini-Yekutieli (BY) multiplicity control.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy import stats

from .multiplicity import adjust_multiplicity


def tier_opportunity_comparison(
    frame: pd.DataFrame,
    metric_col: str,
    tier_col: str,
    *,
    alpha: float = 0.10,
) -> Dict[str, Any]:
    """Compare a metric across geographic tiers via Kruskal-Wallis + BY-adjusted pairwise Mann-Whitney."""
    df = frame[[metric_col, tier_col]].copy()
    df[metric_col] = pd.to_numeric(df[metric_col], errors="coerce")
    df = df.dropna(subset=[metric_col, tier_col]).copy()
    df[tier_col] = df[tier_col].astype(str)
    tiers = sorted(df[tier_col].unique().tolist())
    if len(tiers) < 2:
        raise ValueError("tier_opportunity_comparison requires at least 2 distinct tiers")

    groups: Dict[str, np.ndarray] = {}
    tier_stats: List[Dict[str, Any]] = []
    for t in tiers:
        vals = df.loc[df[tier_col] == t, metric_col].to_numpy(float)
        if len(vals) < 2:
            raise ValueError(f"tier {t!r} has fewer than 2 observations")
        groups[t] = vals
        tier_stats.append({
            "tier": t,
            "n": int(len(vals)),
            "median": round(float(np.median(vals)), 4),
            "iqr": round(float(np.percentile(vals, 75) - np.percentile(vals, 25)), 4),
            "mean": round(float(np.mean(vals)), 4),
        })

    kw_stat, kw_p = stats.kruskal(*[groups[t] for t in tiers])

    pairs: List[Dict[str, Any]] = []
    pvals: List[float] = []
    labels: List[str] = []
    for i in range(len(tiers)):
        for j in range(i + 1, len(tiers)):
            t1, t2 = tiers[i], tiers[j]
            u_stat, p = stats.mannwhitneyu(groups[t1], groups[t2], alternative="two-sided")
            diff_med = float(np.median(groups[t1]) - np.median(groups[t2]))
            pairs.append({
                "tier_a": t1,
                "tier_b": t2,
                "median_diff_a_minus_b": round(diff_med, 4),
                "u_statistic": round(float(u_stat), 2),
                "p_value": round(float(p), 6),
            })
            pvals.append(float(p))
            labels.append(f"{t1}__vs__{t2}")

    mult = adjust_multiplicity(pvals, labels=labels, method="by", alpha=alpha)
    q_arr = mult["table"]["q_value"].to_numpy(float)
    sig_arr = mult["table"]["significant"].to_numpy(bool)
    for k, rec in enumerate(pairs):
        rec["q_value_by"] = round(float(q_arr[k]), 6)
        rec["significant_by"] = bool(sig_arr[k])

    return {
        "ok": True,
        "metric": metric_col,
        "tier_col": tier_col,
        "n_obs": int(len(df)),
        "n_tiers": len(tiers),
        "kruskal_wallis_stat": round(float(kw_stat), 4),
        "kruskal_wallis_p_value": round(float(kw_p), 6),
        "omnibus_heterogeneity": bool(kw_p < float(alpha)),
        "tier_summary": tier_stats,
        "pairwise_comparisons": pairs,
        "note": "Non-parametric Kruskal-Wallis omnibus test + Benjamini-Yekutieli adjusted pairwise Mann-Whitney U tests.",
    }
