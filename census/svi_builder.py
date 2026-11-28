# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 282: Small-area CDC-SVI-style 4-theme social vulnerability builder.

Computes transparent percentile-ranked vulnerability across configurable themes
(e.g., Socioeconomic, Household Characteristics, Racial/Ethnic Minority &
Language, Housing & Transportation) with optional 80-replicate ACS SDR
uncertainty bands on the overall SVI percentile rank.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from census.variance import REPLICATE_COUNT, Z90


def _pct_rank(arr: np.ndarray, reverse: bool = False) -> np.ndarray:
    """Rank values into [0, 1] percentiles; higher = more vulnerable."""
    s = pd.Series(arr, dtype=float)
    r = s.rank(method="average", pct=True).to_numpy(dtype=float, copy=True)
    if reverse:
        r = 1.0 - r + (1.0 / max(len(arr), 1))
        r = np.clip(r, 0.0, 1.0)
    return r


def _compute_svi_matrix(
    col_arrays: Mapping[str, np.ndarray],
    themes: Mapping[str, Sequence[str]],
    reverse_set: set[str],
) -> tuple[Dict[str, np.ndarray], np.ndarray]:
    theme_pcts: Dict[str, np.ndarray] = {}
    for t_name, cols in themes.items():
        ranks = [_pct_rank(col_arrays[c], reverse=(c in reverse_set)) for c in cols]
        theme_sum = np.sum(np.vstack(ranks), axis=0)
        theme_pcts[t_name] = _pct_rank(theme_sum, reverse=False)
    overall_sum = np.sum(np.vstack(list(theme_pcts.values())), axis=0)
    overall_pct = _pct_rank(overall_sum, reverse=False)
    return theme_pcts, overall_pct


def build_svi_index(
    frame: pd.DataFrame,
    themes: Mapping[str, Sequence[str]],
    *,
    id_col: str = "geoid",
    population_col: Optional[str] = None,
    reverse_cols: Sequence[str] = (),
    high_vulnerability_threshold: float = 0.75,
) -> Dict[str, Any]:
    """Build a transparent CDC-SVI-style multi-theme percentile vulnerability index.

    ``themes`` maps theme names (e.g., ``socioeconomic``, ``household``,
    ``minority_language``, ``housing_transport``) to non-empty sequences of
    numeric indicator column names. Columns in ``reverse_cols`` are inverted so
    lower values indicate higher vulnerability (e.g., median income).
    """
    if not themes:
        raise ValueError("themes mapping must be non-empty")
    clean_themes: Dict[str, List[str]] = {}
    all_cols: List[str] = []
    for t_name, cols in themes.items():
        c_list = [str(c) for c in cols]
        if not c_list:
            raise ValueError(f"theme '{t_name}' has no indicator columns")
        clean_themes[str(t_name)] = c_list
        all_cols.extend(c_list)
    unique_cols = list(dict.fromkeys(all_cols))
    missing = [c for c in unique_cols if c not in frame.columns]
    if missing:
        raise ValueError(f"missing theme indicator columns: {missing}")

    work = frame.copy()
    for c in unique_cols:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    if population_col is not None and population_col in work.columns:
        work[population_col] = pd.to_numeric(work[population_col], errors="coerce")
        valid = work[unique_cols].notna().all(axis=1) & work[population_col].notna() & (work[population_col] > 0)
    else:
        valid = work[unique_cols].notna().all(axis=1)
    df = work.loc[valid].reset_index(drop=True)
    if len(df) < 3:
        raise ValueError(f"need at least 3 complete areas for SVI ranking, got {len(df)}")

    reverse_set = {str(c) for c in reverse_cols}
    base_arrays = {c: df[c].to_numpy(dtype=float, copy=True) for c in unique_cols}
    theme_pcts, overall_pct = _compute_svi_matrix(base_arrays, clean_themes, reverse_set)

    # Check if all indicator columns carry 80 ACS replicates
    all_have_reps = all(
        all(f"{c}_rep{r}" in df.columns for r in range(1, REPLICATE_COUNT + 1))
        for c in unique_cols
    )
    if all_have_reps:
        rep_overall = np.zeros((len(df), REPLICATE_COUNT), dtype=float)
        for r in range(1, REPLICATE_COUNT + 1):
            rep_arrays = {
                c: pd.to_numeric(df[f"{c}_rep{r}"], errors="coerce").to_numpy(dtype=float, copy=True)
                for c in unique_cols
            }
            _, rep_pct = _compute_svi_matrix(rep_arrays, clean_themes, reverse_set)
            rep_overall[:, r - 1] = rep_pct
        diff = rep_overall - overall_pct[:, None]
        svi_se = np.sqrt(np.maximum((4.0 / float(REPLICATE_COUNT)) * np.sum(diff * diff, axis=1), 0.0))
        se_method = "acs_80_replicate_sdr"
    else:
        svi_se = np.full(len(df), np.nan, dtype=float)
        se_method = "none"

    ids = (
        df[id_col].astype(str).tolist()
        if id_col in df.columns
        else [str(i) for i in range(len(df))]
    )
    out_data: Dict[str, Any] = {id_col: ids}
    if population_col is not None and population_col in df.columns:
        out_data["population"] = df[population_col].to_numpy(dtype=float, copy=True).astype(int)
    for t_name, arr in theme_pcts.items():
        out_data[f"theme_{t_name}_pct"] = np.round(arr, 4)
    out_data["svi_overall_pct"] = np.round(overall_pct, 4)
    out_data["svi_se"] = np.round(svi_se, 4)
    out_data["svi_ci_lower_90"] = np.round(np.clip(overall_pct - Z90 * svi_se, 0.0, 1.0), 4)
    out_data["svi_ci_upper_90"] = np.round(np.clip(overall_pct + Z90 * svi_se, 0.0, 1.0), 4)
    out_data["high_vulnerability"] = (overall_pct >= float(high_vulnerability_threshold)).astype(bool)

    table = pd.DataFrame(out_data).sort_values("svi_overall_pct", ascending=False).reset_index(drop=True)
    hv_mask = table["high_vulnerability"]
    hv_pop: Optional[int] = (
        int(table.loc[hv_mask, "population"].sum()) if "population" in table.columns else None
    )

    return {
        "ok": True,
        "n_areas": int(len(table)),
        "n_themes": int(len(clean_themes)),
        "themes": clean_themes,
        "se_method": se_method,
        "high_vulnerability_threshold": float(high_vulnerability_threshold),
        "n_high_vulnerability": int(hv_mask.sum()),
        "high_vulnerability_population": hv_pop,
        "table": table,
        "validated": False,
        "note": "Transparent CDC-SVI-style multi-theme percentile vulnerability index.",
    }
