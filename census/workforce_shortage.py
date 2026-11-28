# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 273: Small-area HRSA-style health-workforce & primary-care / mental-health shortage screen.

Evaluates county/service-area population-to-provider ratios against standard HRSA HPSA benchmarks
(default ``3,500:1`` for primary care; ``30,000:1`` for mental health; ``5,000:1`` for dental) and
computes the exact FTE provider deficit required to eliminate each area's shortage.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

HRSA_BENCHMARKS = {
    "primary_care": 3500.0,
    "primary_care_high_need": 3000.0,
    "mental_health": 30000.0,
    "mental_health_high_need": 20000.0,
    "dental": 5000.0,
}


def workforce_shortage_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    population_col: str,
    providers_fte_col: str,
    *,
    discipline: str = "primary_care",
    pop_per_provider_threshold: float | None = None,
) -> Dict[str, Any]:
    """Screen small areas for health-workforce shortages and compute exact FTE provider deficits."""
    thr = (
        float(pop_per_provider_threshold)
        if pop_per_provider_threshold is not None
        else HRSA_BENCHMARKS.get(discipline)
    )
    if thr is None or thr <= 0:
        raise ValueError(f"unknown discipline {discipline!r} or invalid threshold {thr!r}")

    df = frame[[geoid_col, population_col, providers_fte_col]].copy()
    pop = pd.to_numeric(df[population_col], errors="coerce").to_numpy(float)
    fte = pd.to_numeric(df[providers_fte_col], errors="coerce").to_numpy(float)
    valid = np.isfinite(pop) & np.isfinite(fte) & (pop > 0) & (fte >= 0)
    if not valid.any():
        raise ValueError("no valid rows with positive population and non-negative provider FTE")

    geoids = df.loc[valid, geoid_col].astype(str).to_numpy()
    pop, fte = pop[valid], fte[valid]

    needed_fte = pop / thr
    fte_deficit = np.maximum(needed_fte - fte, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(fte > 0, pop / fte, np.inf)
    is_shortage = fte_deficit > 1e-9

    out = pd.DataFrame({
        geoid_col: geoids,
        "population": np.round(pop, 0),
        "providers_fte": np.round(fte, 2),
        "pop_per_provider": np.where(np.isfinite(ratio), np.round(ratio, 1), np.inf),
        "target_fte_needed": np.round(needed_fte, 2),
        "fte_deficit": np.round(fte_deficit, 2),
        "hpsa_shortage": is_shortage,
    }).sort_values(["fte_deficit", "population"], ascending=[False, False]).reset_index(drop=True)

    return {
        "ok": True,
        "discipline": discipline,
        "pop_per_provider_threshold": thr,
        "n_areas": int(len(out)),
        "n_shortage_areas": int(is_shortage.sum()),
        "n_zero_provider_areas": int((fte == 0).sum()),
        "total_fte_deficit": round(float(np.sum(fte_deficit)), 2),
        "population_in_shortage_areas": round(float(np.sum(pop[is_shortage])), 0),
        "top_shortage_areas": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            f"HRSA-style {discipline} workforce shortage screen at {thr:,.0f}:1 threshold; "
            "fte_deficit gives the minimum additional FTE providers needed to meet the benchmark."
        ),
    }
