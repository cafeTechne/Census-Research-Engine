# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 255: Small-area linguistic isolation & public-health translation priority screen (Title VI / LEP).

Identifies communities with elevated Limited English Proficiency (LEP) household shares (e.g., ACS
C16002) and surfaces the primary language-group need per area, with CV reliability gating and
optional LEP household count estimates for multilingual health/emergency outreach planning.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd


def language_access_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    lep_pct_col: str,
    *,
    lep_se_col: Optional[str] = None,
    households_col: Optional[str] = None,
    language_group_cols: Sequence[str] = (),
    threshold_pct: float = 5.0,
    max_cv_pct: float = 30.0,
) -> Dict[str, Any]:
    """Screen small areas for Limited English Proficiency (LEP) translation/outreach priority."""
    cols = [geoid_col, lep_pct_col]
    for opt in (lep_se_col, households_col):
        if opt:
            cols.append(opt)
    lang_cols = [str(c) for c in language_group_cols]
    cols.extend(lang_cols)

    df = frame[cols].copy()
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=[lep_pct_col]).reset_index(drop=True)
    if df.empty:
        raise ValueError("no valid rows with finite LEP percentage")

    raw = df[lep_pct_col].to_numpy(float)
    sf = 100.0 if float(np.nanmax(raw)) <= 1.05 else 1.0
    lep_pct = np.clip(raw * sf, 0.0, 100.0)

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        "lep_pct": np.round(lep_pct, 2),
        "exceeds_safe_harbor": lep_pct >= float(threshold_pct),
    })

    if households_col:
        hh = np.maximum(df[households_col].fillna(0.0).to_numpy(float), 0.0)
        out["estimated_lep_households"] = np.round(lep_pct / 100.0 * hh, 0)

    if lang_cols:
        mat = df[lang_cols].fillna(0.0).to_numpy(float)
        top_idx = np.argmax(mat, axis=1)
        out["primary_language_group"] = [lang_cols[i] if mat[r, i] > 0 else "none" for r, i in enumerate(top_idx)]

    n_high_cv = 0
    if lep_se_col:
        se = np.maximum(df[lep_se_col].fillna(0.0).to_numpy(float) * sf, 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where(lep_pct > 1e-9, 100.0 * se / lep_pct, np.inf)
        unrel = cv > float(max_cv_pct)
        n_high_cv = int(unrel.sum())
        out["lep_cv_pct"] = np.round(cv, 2)
        out["high_cv_flag"] = unrel

    out = out.sort_values("lep_pct", ascending=False).reset_index(drop=True)
    return {
        "ok": True,
        "n_areas": int(len(out)),
        "threshold_pct": float(threshold_pct),
        "n_exceeding_threshold": int(out["exceeds_safe_harbor"].sum()),
        "n_high_cv_flagged": n_high_cv,
        "top_translation_priority": out.head(10).to_dict(orient="records"),
        "table": out,
        "note": (
            f"Limited English Proficiency (LEP) outreach screen (Title VI {threshold_pct:g}% safe-harbor threshold); "
            "flag high-CV areas before finalizing multilingual resource allocations."
        ),
    }
