# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 265: Disclosure-safe & reliability-tagged public-health table formatter.

Enforces CDC WONDER / NCHS small-cell privacy disclosure rules and ACS reliability flagging
before any sub-national table is published:
- Automatically redacts any numeric count strictly in ``[1, suppression_cap]`` (default ``1-9``)
  to ``"Suppressed"`` (plus optional complementary secondary suppression when exactly 1 cell is suppressed),
- Tags estimates whose CV exceeds ``max_cv_pct`` (default 30%) with ``"*"`` and appends a
  clear footnote,
- Emits disclosure-safe ``DataFrame``, Markdown table, and CSV text.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd


def format_disclosure_safe_table(
    frame: pd.DataFrame,
    *,
    count_cols: Sequence[str] = (),
    estimate_se_pairs: Sequence[tuple[str, str]] = (),
    suppression_cap: int = 9,
    max_cv_pct: float = 30.0,
    complementary_suppress: bool = True,
) -> Dict[str, Any]:
    """Produce a disclosure-safe, reliability-tagged table (Markdown + CSV + sanitized DataFrame)."""
    df = frame.copy()
    display = df.copy().astype(object)
    redacted_counts: Dict[str, int] = {}
    complementary_redactions: Dict[str, int] = {}

    for col in count_cols:
        if col not in df.columns:
            continue
        vals = pd.to_numeric(df[col], errors="coerce")
        small_mask = vals.notna() & (vals >= 1) & (vals <= float(suppression_cap))
        n_small = int(small_mask.sum())
        redacted_counts[str(col)] = n_small
        if n_small > 0:
            display.loc[small_mask, col] = "Suppressed"
            # Complementary suppression if exactly 1 cell is suppressed to prevent subtraction disclosure
            if complementary_suppress and n_small == 1:
                candidates = vals.notna() & (~small_mask) & (vals > float(suppression_cap))
                if candidates.any():
                    next_smallest_idx = vals.loc[candidates].idxmin()
                    display.loc[next_smallest_idx, col] = "Suppressed"
                    complementary_redactions[str(col)] = 1

    flagged_estimates: Dict[str, int] = {}
    for est_col, se_col in estimate_se_pairs:
        if est_col not in df.columns or se_col not in df.columns:
            continue
        ev = pd.to_numeric(df[est_col], errors="coerce").to_numpy(float)
        sv = pd.to_numeric(df[se_col], errors="coerce").to_numpy(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = np.where((sv >= 0) & (np.abs(ev) > 1e-12), 100.0 * sv / np.abs(ev), np.inf)
        hi = np.isfinite(ev) & np.isfinite(sv) & (cv > float(max_cv_pct))
        flagged_estimates[str(est_col)] = int(hi.sum())
        for idx in np.flatnonzero(hi):
            display.iloc[idx, display.columns.get_loc(est_col)] = f"{ev[idx]:.3g}*"

    # Render clean GitHub-flavored Markdown table
    headers = [str(c) for c in display.columns]
    md_lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in display.iterrows():
        cells = ["" if pd.isna(v) else str(v) for v in row.tolist()]
        md_lines.append("| " + " | ".join(cells) + " |")
    footnotes = []
    if sum(redacted_counts.values()) > 0:
        footnotes.append(f"Counts 1-{suppression_cap} redacted as 'Suppressed' per small-cell disclosure control.")
    if sum(complementary_redactions.values()) > 0:
        footnotes.append("Complementary secondary suppression applied where a single cell was redacted.")
    if sum(flagged_estimates.values()) > 0:
        footnotes.append(f"* Estimate has CV > {max_cv_pct:g}% (low statistical reliability; interpret with caution).")
    if footnotes:
        md_lines.append("")
        for fn in footnotes:
            md_lines.append(f"*{fn}*")

    return {
        "ok": True,
        "n_rows": int(len(display)),
        "suppression_cap": int(suppression_cap),
        "redacted_small_cells": redacted_counts,
        "complementary_redactions": complementary_redactions,
        "high_cv_flagged": flagged_estimates,
        "footnotes": footnotes,
        "table": display,
        "markdown": "\n".join(md_lines) + "\n",
        "csv": display.to_csv(index=False),
    }
