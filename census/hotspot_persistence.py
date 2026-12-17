# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 259: Spatial hotspot persistence & emerging-cluster detector across two surveillance windows.

Compares BYM2 (or small-area) exceedance probabilities ``P(RR > c)`` and smoothed relative risks
across baseline (``t0``) and follow-up (``t1``) periods to classify every community into four
actionable public-health trajectory categories:
- ``persistent_hotspot`` (p_t0 >= cutoff and p_t1 >= cutoff)
- ``emerging_hotspot`` (p_t0 < cutoff and p_t1 >= cutoff)
- ``improving`` (p_t0 >= cutoff and p_t1 < cutoff)
- ``stable_low`` (p_t0 < cutoff and p_t1 < cutoff)
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


def classify_hotspot_persistence(
    frame_t0: pd.DataFrame,
    frame_t1: pd.DataFrame,
    *,
    geoid_col: str = "GEOID",
    p_exceed_col: str = "p_exceed",
    rr_col: Optional[str] = "relative_risk",
    prob_cutoff: float = 0.80,
) -> Dict[str, Any]:
    """Classify areas into persistent_hotspot, emerging_hotspot, improving, or stable_low across two windows."""
    if not 0.0 < float(prob_cutoff) < 1.0:
        raise ValueError("prob_cutoff must lie strictly in (0, 1)")

    cols0 = [geoid_col, p_exceed_col] + ([rr_col] if (rr_col and rr_col in frame_t0.columns) else [])
    cols1 = [geoid_col, p_exceed_col] + ([rr_col] if (rr_col and rr_col in frame_t1.columns) else [])
    a = frame_t0[cols0].copy()
    b = frame_t1[cols1].copy()
    a[geoid_col] = a[geoid_col].astype(str)
    b[geoid_col] = b[geoid_col].astype(str)
    m = a.merge(b, on=geoid_col, suffixes=("_t0", "_t1"), how="inner")
    if m.empty:
        raise ValueError("no overlapping GEOIDs between frame_t0 and frame_t1")

    p0 = pd.to_numeric(m[f"{p_exceed_col}_t0"], errors="coerce").to_numpy(float)
    p1 = pd.to_numeric(m[f"{p_exceed_col}_t1"], errors="coerce").to_numpy(float)
    valid = np.isfinite(p0) & np.isfinite(p1)
    m = m.loc[valid].reset_index(drop=True)
    p0, p1 = p0[valid], p1[valid]

    hi0 = p0 >= float(prob_cutoff)
    hi1 = p1 >= float(prob_cutoff)
    status = np.where(
        hi0 & hi1, "persistent_hotspot",
        np.where((~hi0) & hi1, "emerging_hotspot",
                 np.where(hi0 & (~hi1), "improving", "stable_low")),
    )

    out = pd.DataFrame({
        geoid_col: m[geoid_col].to_numpy(),
        "p_exceed_t0": np.round(p0, 4),
        "p_exceed_t1": np.round(p1, 4),
        "delta_p_exceed": np.round(p1 - p0, 4),
        "trajectory": status,
    })
    if rr_col and f"{rr_col}_t0" in m.columns and f"{rr_col}_t1" in m.columns:
        rr0 = pd.to_numeric(m[f"{rr_col}_t0"], errors="coerce").to_numpy(float)
        rr1 = pd.to_numeric(m[f"{rr_col}_t1"], errors="coerce").to_numpy(float)
        out["rr_t0"] = np.round(rr0, 4)
        out["rr_t1"] = np.round(rr1, 4)
        out["rr_ratio_t1_over_t0"] = np.round(np.where(rr0 > 1e-12, rr1 / np.where(rr0 > 1e-12, rr0, 1.0), np.nan), 4)

    counts = {k: int((status == k).sum()) for k in ("persistent_hotspot", "emerging_hotspot", "improving", "stable_low")}
    emerging = out[out["trajectory"] == "emerging_hotspot"].sort_values("delta_p_exceed", ascending=False)
    persistent = out[out["trajectory"] == "persistent_hotspot"].sort_values("p_exceed_t1", ascending=False)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "prob_cutoff": float(prob_cutoff),
        "trajectory_counts": counts,
        "top_emerging_hotspots": emerging.head(10).to_dict(orient="records"),
        "top_persistent_hotspots": persistent.head(10).to_dict(orient="records"),
        "table": out,
        "note": f"Two-window BYM2 hotspot persistence classification at exceedance cutoff P >= {prob_cutoff:.2f}.",
    }
