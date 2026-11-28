# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 297: Spatial Theil-T between-group vs. within-group inequality decomposition.

Decomposes population-weighted Theil T inequality across small areas grouped by
state or region into exact additive Between-Group (T_B) and Within-Group (T_W)
components (T = T_B + T_W), with ACS 80-replicate SDR 90% confidence intervals.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90


def _theil_decompose_arrays(
    values: np.ndarray, weights: np.ndarray, groups: np.ndarray
) -> Tuple[float, float, float, Dict[str, Dict[str, float]]]:
    total_w = float(np.sum(weights))
    total_y = float(np.sum(weights * values))
    mu = total_y / total_w
    ratio = values / mu
    t_total = float(np.sum((weights / total_w) * ratio * np.log(ratio)))

    t_between = 0.0
    t_within = 0.0
    by_group: Dict[str, Dict[str, float]] = {}
    for g in sorted(set(groups.tolist())):
        mask = groups == g
        wg = weights[mask]
        vg = values[mask]
        w_sum = float(np.sum(wg))
        y_sum = float(np.sum(wg * vg))
        if w_sum <= 0 or y_sum <= 0:
            continue
        mu_g = y_sum / w_sum
        pop_share = w_sum / total_w
        inc_share = y_sum / total_y
        t_b_g = inc_share * float(np.log(mu_g / mu))
        rg = vg / mu_g
        t_w_g = float(np.sum((wg / w_sum) * rg * np.log(rg)))
        t_between += t_b_g
        t_within += inc_share * t_w_g
        by_group[str(g)] = {
            "n_areas": int(mask.sum()),
            "population_share": round(pop_share, 4),
            "group_mean": round(mu_g, 2),
            "within_theil": round(t_w_g, 6),
            "within_contribution": round(inc_share * t_w_g, 6),
            "between_contribution": round(t_b_g, 6),
        }
    return t_total, t_between, t_within, by_group


def spatial_theil_decomposition(
    frame: pd.DataFrame,
    value_col: str,
    weight_col: str,
    group_col: str,
) -> Dict[str, Any]:
    """Decompose population-weighted Theil T inequality into Between + Within group components."""
    req = [value_col, weight_col, group_col]
    missing = [c for c in req if c not in frame.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")

    work = frame.copy()
    work[value_col] = pd.to_numeric(work[value_col], errors="coerce")
    work[weight_col] = pd.to_numeric(work[weight_col], errors="coerce")
    valid = (
        work[value_col].notna()
        & work[weight_col].notna()
        & work[group_col].notna()
        & (work[value_col] > 0)
        & (work[weight_col] > 0)
    )
    df = work.loc[valid].reset_index(drop=True)
    if len(df) < 3:
        raise ValueError(f"need at least 3 valid areas, got {len(df)}")

    vals = df[value_col].to_numpy(dtype=float, copy=True)
    wts = df[weight_col].to_numpy(dtype=float, copy=True)
    grps = df[group_col].astype(str).to_numpy(copy=True)
    if len(set(grps.tolist())) < 2:
        raise ValueError("need at least 2 distinct groups in group_col for between/within decomposition")

    t_tot, t_bet, t_wit, by_group = _theil_decompose_arrays(vals, wts, grps)
    bet_share = (100.0 * t_bet / t_tot) if t_tot > 1e-12 else 0.0

    reps = [f"{value_col}_rep{i}" for i in range(1, REPLICATE_COUNT + 1)]
    if all(r in df.columns for r in reps):
        rt_list, rb_list, rw_list = [], [], []
        for r in reps:
            rv = np.maximum(pd.to_numeric(df[r], errors="coerce").to_numpy(dtype=float, copy=True), 1e-6)
            rt, rb, rw, _ = _theil_decompose_arrays(rv, wts, grps)
            rt_list.append(rt)
            rb_list.append(rb)
            rw_list.append(rw)
        scale = 4.0 / float(REPLICATE_COUNT)
        se_tot = float(np.sqrt(scale * np.sum((np.array(rt_list) - t_tot) ** 2)))
        se_bet = float(np.sqrt(scale * np.sum((np.array(rb_list) - t_bet) ** 2)))
        se_wit = float(np.sqrt(scale * np.sum((np.array(rw_list) - t_wit) ** 2)))
        se_method = "acs_80_replicate_sdr"
    else:
        se_tot = se_bet = se_wit = float("nan")
        se_method = "none"

    def _pack(est: float, se: float) -> Dict[str, Any]:
        return {
            "estimate": round(est, 6),
            "se": round(se, 6) if np.isfinite(se) else None,
            "ci_lower_90": round(max(est - Z90 * se, 0.0), 6) if np.isfinite(se) else None,
            "ci_upper_90": round(est + Z90 * se, 6) if np.isfinite(se) else None,
        }

    return {
        "ok": True,
        "n_areas": int(len(df)),
        "n_groups": int(len(by_group)),
        "se_method": se_method,
        "theil_total": _pack(t_tot, se_tot),
        "theil_between": _pack(t_bet, se_bet),
        "theil_within": _pack(t_wit, se_wit),
        "between_share_pct": round(bet_share, 2),
        "within_share_pct": round(100.0 - bet_share, 2),
        "identity_error": round(abs(t_tot - (t_bet + t_wit)), 10),
        "by_group": by_group,
        "validated": False,
        "note": "Exact additive Theil-T between-group vs. within-group spatial disparity decomposition.",
    }
