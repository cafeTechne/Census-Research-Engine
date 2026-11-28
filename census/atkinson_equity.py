# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 267: Small-area Atkinson inequality index (A_epsilon) & population-weighted Gini.

Measures spatial inequality in positive welfare/health outcomes (e.g., median household income,
life expectancy, health-access scores) across counties or tracts using:
- **Atkinson index** ``A_eps`` for inequality-aversion parameter ``epsilon`` (default ``0.5, 1.0, 2.0``;
  higher ``epsilon`` places greater normative weight on the lowest-performing communities), and
- **Population-weighted Gini coefficient**,
with optional ACS 80-replicate SDR standard errors and 90% CIs.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats


def _weighted_gini(x: np.ndarray, w: np.ndarray) -> float:
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    ws = w[order] / float(np.sum(w))
    mu = float(np.sum(ws * xs))
    if mu <= 1e-12:
        return 0.0
    cum_w = np.cumsum(ws)
    cum_wx = np.cumsum(ws * xs)
    # Exact discrete weighted Lorenz area
    lorenz_y = cum_wx / mu
    lorenz_x = cum_w
    area = float(np.sum(ws * (np.concatenate([[0.0], lorenz_y[:-1]]) + lorenz_y) * 0.5))
    return float(np.clip(1.0 - 2.0 * area, 0.0, 1.0))


def _weighted_atkinson(x: np.ndarray, w: np.ndarray, epsilon: float) -> float:
    ws = w / float(np.sum(w))
    mu = float(np.sum(ws * x))
    if mu <= 1e-12:
        return 0.0
    if abs(epsilon - 1.0) < 1e-9:
        geom = float(np.exp(np.sum(ws * np.log(x))))
        return float(np.clip(1.0 - geom / mu, 0.0, 1.0))
    p = 1.0 - float(epsilon)
    ede = float((np.sum(ws * (x ** p))) ** (1.0 / p))
    return float(np.clip(1.0 - ede / mu, 0.0, 1.0))


def atkinson_gini_equity(
    values: Any,
    *,
    weights: Optional[Any] = None,
    epsilons: Sequence[float] = (0.5, 1.0, 2.0),
    replicates: Optional[Any] = None,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Compute population-weighted Gini and Atkinson A_epsilon indices with optional 80-replicate SDR CIs."""
    x = np.asarray(values, dtype=float)
    w = np.ones_like(x) if weights is None else np.asarray(weights, dtype=float)
    mask = np.isfinite(x) & np.isfinite(w) & (x > 0) & (w > 0)
    x, w = x[mask], w[mask]
    if len(x) < 3:
        raise ValueError("atkinson_gini_equity requires at least 3 positive finite observations")
    eps_list = [float(e) for e in epsilons]
    if any(e <= 0 for e in eps_list):
        raise ValueError("all Atkinson epsilon values must be strictly positive")

    gini = _weighted_gini(x, w)
    atk = {f"eps_{e:g}": round(_weighted_atkinson(x, w, e), 5) for e in eps_list}

    se_basis = "point_only"
    gini_ci = None
    atk_ci: Dict[str, list[float]] = {}
    if replicates is not None:
        rep = np.asarray(replicates, dtype=float)[mask]
        if rep.ndim != 2 or rep.shape[1] != 80:
            raise ValueError("replicates must have shape (n, 80) for ACS SDR")
        rep_pos = np.maximum(rep, 1e-9)
        zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
        g_reps = np.array([_weighted_gini(rep_pos[:, r], w) for r in range(80)], dtype=float)
        se_g = float(np.sqrt(0.05 * np.sum((g_reps - gini) ** 2)))
        gini_ci = [round(max(0.0, gini - zcrit * se_g), 5), round(min(1.0, gini + zcrit * se_g), 5)]
        for e in eps_list:
            key = f"eps_{e:g}"
            a0 = atk[key]
            a_reps = np.array([_weighted_atkinson(rep_pos[:, r], w, e) for r in range(80)], dtype=float)
            se_a = float(np.sqrt(0.05 * np.sum((a_reps - a0) ** 2)))
            atk_ci[key] = [round(max(0.0, a0 - zcrit * se_a), 5), round(min(1.0, a0 + zcrit * se_a), 5)]
        se_basis = "acs_sdr_80_replicates"

    return {
        "ok": True,
        "n_areas": int(len(x)),
        "weighted_mean": round(float(np.sum(w * x) / np.sum(w)), 4),
        "weighted_gini": round(gini, 5),
        "weighted_gini_ci": gini_ci,
        "atkinson": atk,
        "atkinson_ci": atk_ci if atk_ci else None,
        "se_basis": se_basis,
        "confidence_level": float(confidence_level),
        "note": (
            "Population-weighted Gini & Atkinson A_epsilon (Atkinson 1970); higher epsilon places greater "
            "equity weight on the lowest-performing communities."
        ),
    }
