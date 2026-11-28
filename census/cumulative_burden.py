# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 263: CalEnviroScreen-style multiplicative Environmental Justice Cumulative Burden Index.

Combines normalized percentile ranks of environmental/health exposures (``exposure_cols``) with
population socioeconomic/health sensitivity indicators (``sensitivity_cols``) via the canonical
multiplicative product:
    ``Cumulative_Burden = (Exposure_Percentile_Mean * Sensitivity_Percentile_Mean) / 100``
producing a 0-100 score that specifically highlights communities facing BOTH high exposure AND
high population vulnerability.
"""
from __future__ import annotations

from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd


def _percentile_rank_0_100(values: np.ndarray) -> np.ndarray:
    """Mid-rank percentile in [0, 100]."""
    s = pd.Series(values)
    return s.rank(pct=True, method="average").to_numpy(float) * 100.0


def ej_cumulative_burden_index(
    frame: pd.DataFrame,
    geoid_col: str,
    exposure_cols: Sequence[str],
    sensitivity_cols: Sequence[str],
    *,
    top_percentile_cutoff: float = 75.0,
) -> Dict[str, Any]:
    """Compute CalEnviroScreen-style multiplicative Exposure x Population-Sensitivity burden index (0-100)."""
    e_cols = [str(c) for c in exposure_cols]
    s_cols = [str(c) for c in sensitivity_cols]
    if not e_cols or not s_cols:
        raise ValueError("both exposure_cols and sensitivity_cols must be non-empty")

    cols = [geoid_col, *e_cols, *s_cols]
    df = frame[cols].copy()
    for c in e_cols + s_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    valid = df[e_cols + s_cols].notna().all(axis=1).to_numpy(copy=True)
    if valid.sum() < 2:
        raise ValueError("ej_cumulative_burden_index requires at least 2 complete areas")

    sub = df.loc[valid].reset_index(drop=True)
    exp_pcts = np.mean(np.vstack([_percentile_rank_0_100(sub[c].to_numpy(float)) for c in e_cols]), axis=0)
    sens_pcts = np.mean(np.vstack([_percentile_rank_0_100(sub[c].to_numpy(float)) for c in s_cols]), axis=0)

    cum_score = (exp_pcts * sens_pcts) / 100.0
    cum_pct = _percentile_rank_0_100(cum_score)
    designated = cum_pct >= float(top_percentile_cutoff)

    out = pd.DataFrame({
        geoid_col: sub[geoid_col].astype(str).to_numpy(),
        "exposure_percentile": np.round(exp_pcts, 2),
        "sensitivity_percentile": np.round(sens_pcts, 2),
        "cumulative_burden_score": np.round(cum_score, 2),
        "cumulative_burden_percentile": np.round(cum_pct, 2),
        "ej_priority_designated": designated,
    }).sort_values("cumulative_burden_score", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "exposure_cols": e_cols,
        "sensitivity_cols": s_cols,
        "top_percentile_cutoff": float(top_percentile_cutoff),
        "n_designated_ej_priority": int(designated.sum()),
        "top_cumulative_burden": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            "CalEnviroScreen-style multiplicative Exposure x Population-Sensitivity percentile index (0-100); "
            "exploratory EJ screening diagnostic."
        ),
    }
