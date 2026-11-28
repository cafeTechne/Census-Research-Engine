# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 257: Small-area composite resilience & social-capital balance sheet (asset-based planning).

Pairs protective community assets (health insurance coverage, broadband adoption, educational
attainment, homeownership/stability) against structural vulnerability to classify communities
into four asset-based planning quadrants:
- ``high_asset_low_vuln`` (resilient)
- ``high_asset_high_vuln`` (buffered_need: strong local assets alongside structural strain)
- ``low_asset_low_vuln`` (watch_list)
- ``low_asset_high_vuln`` (acute_priority: compounding deficits needing multi-sector investment)
"""
from __future__ import annotations

from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd


def community_resilience_balance_sheet(
    frame: pd.DataFrame,
    geoid_col: str,
    asset_cols: Sequence[str],
    vulnerability_cols: Sequence[str],
) -> Dict[str, Any]:
    """Compute protective Asset Score, Vulnerability Score, Net Resilience Balance, and 4 planning quadrants."""
    a_cols = [str(c) for c in asset_cols]
    v_cols = [str(c) for c in vulnerability_cols]
    if not a_cols or not v_cols:
        raise ValueError("both asset_cols and vulnerability_cols must be non-empty")

    cols = [geoid_col, *a_cols, *v_cols]
    df = frame[cols].copy()
    for c in a_cols + v_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[a_cols + v_cols].notna().all(axis=1).to_numpy(copy=True)
    if not valid.any():
        raise ValueError("no complete rows for community resilience balance sheet")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()

    def _norm_pct(col_list: Sequence[str]) -> np.ndarray:
        mats = []
        for c in col_list:
            v = df.loc[valid, c].to_numpy(float)
            sf = 100.0 if float(np.nanmax(v)) <= 1.05 else 1.0
            mats.append(np.clip(v * sf, 0.0, 100.0))
        return np.mean(np.vstack(mats), axis=0)

    asset_score = _norm_pct(a_cols)
    vuln_score = _norm_pct(v_cols)
    net_balance = asset_score - vuln_score

    med_a = float(np.median(asset_score))
    med_v = float(np.median(vuln_score))
    quads = []
    for a_val, v_val in zip(asset_score, vuln_score):
        if a_val >= med_a and v_val < med_v:
            quads.append("high_asset_low_vuln")
        elif a_val >= med_a and v_val >= med_v:
            quads.append("high_asset_high_vuln")
        elif a_val < med_a and v_val < med_v:
            quads.append("low_asset_low_vuln")
        else:
            quads.append("low_asset_high_vuln")

    out = pd.DataFrame({
        geoid_col: geoids,
        "asset_score": np.round(asset_score, 2),
        "vulnerability_score": np.round(vuln_score, 2),
        "net_resilience_balance": np.round(net_balance, 2),
        "planning_quadrant": quads,
    }).sort_values("net_resilience_balance", ascending=True).reset_index(drop=True)

    counts = out["planning_quadrant"].value_counts().to_dict()
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "median_asset_score": round(med_a, 2),
        "median_vulnerability_score": round(med_v, 2),
        "quadrant_counts": {str(k): int(v) for k, v in counts.items()},
        "acute_priority_areas": out[out["planning_quadrant"] == "low_asset_high_vuln"].head(10).to_dict(orient="records"),
        "table": out,
        "note": "Asset-based resilience balance sheet pairing protective community factors with structural vulnerability.",
    }
