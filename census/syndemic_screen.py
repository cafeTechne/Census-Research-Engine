# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 268: Small-area syndemic co-occurrence screen (e.g., overdose + suicide + alcohol mortality).

Evaluates pairwise Spearman rank co-occurrence across 2+ public-health outcomes with
Benjamini-Yekutieli (BY) multiplicity-adjusted p-values, and counts how many outcomes place each
community in the top quartile (``>= top_percentile``) to flag multi-burden syndemic hotspots.
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence

import numpy as np
import pandas as pd
from scipy import stats

from .multiplicity import adjust_multiplicity


def syndemic_cooccurrence_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    outcome_cols: Sequence[str],
    *,
    top_percentile: float = 75.0,
    alpha: float = 0.10,
) -> Dict[str, Any]:
    """Measure pairwise rank co-occurrence (BY-adjusted) and identify multi-burden syndemic areas."""
    cols = [str(c) for c in outcome_cols]
    if len(cols) < 2:
        raise ValueError("syndemic_cooccurrence_screen requires at least 2 outcome columns")

    df = frame[[geoid_col, *cols]].copy()
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=cols).reset_index(drop=True)
    if len(df) < 5:
        raise ValueError("syndemic_cooccurrence_screen requires at least 5 complete areas")

    # Pairwise Spearman rank correlations with BY FDR adjustment
    pairs: List[Dict[str, Any]] = []
    pvals: List[float] = []
    labels: List[str] = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            c1, c2 = cols[i], cols[j]
            v1 = df[c1].to_numpy(float)
            v2 = df[c2].to_numpy(float)
            if np.all(v1 == v1[0]) or np.all(v2 == v2[0]):
                rho, p = 0.0, 1.0
            else:
                rho, p = stats.spearmanr(v1, v2)
                if not np.isfinite(rho) or not np.isfinite(p):
                    rho, p = 0.0, 1.0
            pairs.append({
                "outcome_a": c1,
                "outcome_b": c2,
                "spearman_rho": round(float(rho), 4),
                "p_value": round(float(p), 6),
            })
            pvals.append(float(p))
            labels.append(f"{c1}__vs__{c2}")

    mult = adjust_multiplicity(pvals, labels=labels, method="by", alpha=alpha)
    q_arr = mult["table"]["q_value"].to_numpy(float)
    sig_arr = mult["table"]["significant"].to_numpy(bool)
    for k, rec in enumerate(pairs):
        rec["q_value_by"] = round(float(q_arr[k]), 6)
        rec["significant_by"] = bool(sig_arr[k])

    # Count how many outcomes exceed the top_percentile threshold per area
    pct_mat = np.column_stack([
        df[c].rank(pct=True, method="average").to_numpy(float) * 100.0 for c in cols
    ])
    exceed_cnt = np.sum(pct_mat >= float(top_percentile), axis=1)
    mean_pct = np.mean(pct_mat, axis=1)

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "outcomes_in_top_tier": exceed_cnt.astype(int),
        "mean_outcome_percentile": np.round(mean_pct, 2),
        "full_syndemic_overlap": exceed_cnt == len(cols),
    }).sort_values(["outcomes_in_top_tier", "mean_outcome_percentile"], ascending=[False, False]).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "n_outcomes": len(cols),
        "top_percentile": float(top_percentile),
        "pairwise_cooccurrence": pairs,
        "n_significant_pairs_by": int(sig_arr.sum()),
        "n_full_syndemic_areas": int(out["full_syndemic_overlap"].sum()),
        "top_syndemic_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            "Syndemic co-occurrence screen across multiple public-health outcomes using Spearman rank "
            "correlation with Benjamini-Yekutieli FDR control."
        ),
    }
