# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 232: Multi-cause & spatial multiplicity / false-discovery-rate (FDR) controller.

Prevents spurious hotspot or multi-cause-of-death fishing across large numbers of areas or
outcomes. Supports:
- ``bh``: Benjamini–Hochberg (1995) FDR under independence / PRDS,
- ``by``: Benjamini–Yekutieli (2001) FDR under arbitrary spatial or cross-outcome dependence,
- ``holm``: Holm–Bonferroni (1979) step-down family-wise error rate (FWER) control.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd


def adjust_multiplicity(
    p_values: Sequence[float],
    *,
    labels: Optional[Sequence[str]] = None,
    method: str = "by",
    alpha: float = 0.10,
) -> Dict[str, Any]:
    """Adjust a family of p-values for multiple testing (default ``by`` for spatial/multi-cause dependence)."""
    if method not in ("bh", "by", "holm"):
        raise ValueError("method must be 'bh', 'by', or 'holm'")
    if not 0.0 < float(alpha) < 1.0:
        raise ValueError("alpha must lie strictly in (0, 1)")

    p_raw = np.asarray(p_values, dtype=float)
    m_total = len(p_raw)
    if m_total == 0:
        raise ValueError("p_values must be non-empty")
    lab = [str(x) for x in labels] if labels is not None else [f"H{i + 1}" for i in range(m_total)]
    if len(lab) != m_total:
        raise ValueError("labels length must match p_values length")

    valid = np.isfinite(p_raw) & (p_raw >= 0.0) & (p_raw <= 1.0)
    m = int(valid.sum())
    q_vals = np.full(m_total, np.nan, dtype=float)
    reject = np.zeros(m_total, dtype=bool)

    if m > 0:
        idx_v = np.flatnonzero(valid)
        pv = p_raw[idx_v]
        order = np.argsort(pv, kind="mergesort")
        pv_sorted = pv[order]
        ranks = np.arange(1, m + 1, dtype=float)

        if method == "bh":
            adj_sorted = pv_sorted * (m / ranks)
            adj_sorted = np.minimum.accumulate(adj_sorted[::-1])[::-1]
        elif method == "by":
            c_m = float(np.sum(1.0 / ranks))
            adj_sorted = pv_sorted * (m * c_m / ranks)
            adj_sorted = np.minimum.accumulate(adj_sorted[::-1])[::-1]
        else:  # holm
            adj_sorted = pv_sorted * (m - ranks + 1.0)
            adj_sorted = np.maximum.accumulate(adj_sorted)

        adj_sorted = np.clip(adj_sorted, 0.0, 1.0)
        adj_v = np.empty(m, dtype=float)
        adj_v[order] = adj_sorted
        q_vals[idx_v] = adj_v
        reject[idx_v] = adj_v <= float(alpha)

    table = pd.DataFrame({
        "label": lab,
        "p_value": p_raw,
        "q_value": np.round(q_vals, 6),
        "significant": reject,
    })
    return {
        "ok": True,
        "method": method,
        "alpha": float(alpha),
        "n_tests": m_total,
        "n_valid": m,
        "n_raw_significant": int(np.sum(valid & (p_raw <= float(alpha)))),
        "n_adjusted_significant": int(reject.sum()),
        "significant_labels": [lab[i] for i in np.flatnonzero(reject)],
        "table": table,
        "note": (
            "Benjamini-Yekutieli (by) controls FDR under arbitrary spatial/cross-outcome dependence; "
            "Holm controls family-wise error rate (FWER)."
        ),
    }
