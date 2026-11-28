# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 224: Public-health small-cell suppression audit & Manski aggregate sensitivity bounds.

Quantifies CDC WONDER / ACS small-cell suppression rates overall and by population/group stratum,
and computes Manski worst-case aggregate rate bounds (assuming suppressed cells lie in ``[0, 9]``
for CDC WONDER's 1-9 suppression rule) strictly at the aggregate/stratum level — NEVER inferring
or emitting any individual sub-national suppressed count 1-9.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def suppression_audit(
    frame: pd.DataFrame,
    count_col: str,
    population_col: str,
    *,
    stratum_col: Optional[str] = None,
    suppression_cap: int = 9,
    rate_multiplier: float = 100_000.0,
) -> Dict[str, Any]:
    """Audit small-cell suppression rates and compute Manski aggregate rate bounds (no cell-level imputation).

    Rows where ``count_col`` is missing/NaN or non-numeric (e.g. ``"Suppressed"``) are treated as
    suppressed; aggregate bounds plug ``0`` (lower bound) and ``suppression_cap`` (upper bound,
    default ``9`` for CDC WONDER) across the aggregate sum only.
    """
    if suppression_cap < 1:
        raise ValueError("suppression_cap must be >= 1")
    df = frame.copy()
    pop = pd.to_numeric(df[population_col], errors="coerce")
    cnt = pd.to_numeric(df[count_col], errors="coerce")
    valid_pop = pop.notna() & (pop > 0)
    df = df.loc[valid_pop].copy()
    pop = pop.loc[valid_pop].to_numpy(float)
    cnt = cnt.loc[valid_pop].to_numpy(float)
    if len(df) == 0:
        raise ValueError("no rows with positive finite population")

    suppressed = ~np.isfinite(cnt)

    def _summarize(mask: np.ndarray, label: str) -> Dict[str, Any]:
        n_tot = int(mask.sum())
        n_sup = int((mask & suppressed).sum())
        n_obs = n_tot - n_sup
        pop_tot = float(np.sum(pop[mask]))
        pop_obs = float(np.sum(pop[mask & (~suppressed)]))
        pop_sup = float(np.sum(pop[mask & suppressed]))
        obs_sum = float(np.sum(cnt[mask & (~suppressed)])) if n_obs > 0 else 0.0

        obs_only_rate = (obs_sum / pop_obs * rate_multiplier) if pop_obs > 0 else None
        # Aggregate Manski bounds assuming each suppressed cell's true count is in [0, suppression_cap]
        lo_rate = (obs_sum / pop_tot * rate_multiplier) if pop_tot > 0 else None
        hi_rate = ((obs_sum + n_sup * float(suppression_cap)) / pop_tot * rate_multiplier) if pop_tot > 0 else None
        return {
            "stratum": label,
            "n_areas": n_tot,
            "n_observed": n_obs,
            "n_suppressed": n_sup,
            "suppression_area_pct": round(100.0 * n_sup / max(n_tot, 1), 2),
            "suppression_pop_pct": round(100.0 * pop_sup / max(pop_tot, 1e-12), 2),
            "observed_only_rate": round(obs_only_rate, 3) if obs_only_rate is not None else None,
            "manski_rate_lower": round(lo_rate, 3) if lo_rate is not None else None,
            "manski_rate_upper": round(hi_rate, 3) if hi_rate is not None else None,
            "manski_bound_width": round(hi_rate - lo_rate, 3) if (lo_rate is not None and hi_rate is not None) else None,
        }

    overall = _summarize(np.ones(len(df), dtype=bool), "all")
    by_stratum: List[Dict[str, Any]] = []
    if stratum_col and stratum_col in df.columns:
        strata = df[stratum_col].astype(str).to_numpy()
        for st in sorted(set(strata.tolist())):
            by_stratum.append(_summarize(strata == st, st))

    risk_flag = (
        "high_suppression_bias_risk"
        if overall["suppression_area_pct"] >= 25.0 or overall["suppression_pop_pct"] >= 10.0
        else ("moderate_suppression" if overall["suppression_area_pct"] >= 10.0 else "low_suppression")
    )
    return {
        "ok": True,
        "suppression_cap": int(suppression_cap),
        "rate_multiplier": float(rate_multiplier),
        "risk_flag": risk_flag,
        "overall": overall,
        "by_stratum": by_stratum,
        "note": (
            "Aggregate Manski worst-case bounds assuming suppressed cells lie in [0, suppression_cap]; "
            "no individual suppressed cell counts (1-9) are inferred or emitted."
        ),
    }
