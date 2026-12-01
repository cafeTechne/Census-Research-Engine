# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 228: Small-area bivariate vulnerability & environmental justice (EJ) screen.

Identifies dual-burden communities (e.g., high poverty AND high mortality or environmental
exposure) by propagating sampling uncertainty into the joint exceedance probability
``P(X_i > c_X and Y_i > c_Y)``, accounting for optional within-area error correlation ``rho``
via exact bivariate normal / Monte Carlo integration, and gating against high-CV noise.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from scipy import stats


def bivariate_ej_screen(
    frame: pd.DataFrame,
    geoid_col: str,
    x_col: str,
    y_col: str,
    *,
    x_se_col: Optional[str] = None,
    y_se_col: Optional[str] = None,
    x_threshold: Optional[float] = None,
    y_threshold: Optional[float] = None,
    error_corr: float = 0.0,
    top_k: int = 15,
    max_cv_pct: float = 30.0,
    seed: int = 228,
) -> Dict[str, Any]:
    """Compute joint exceedance probabilities ``P(X_i > c_X and Y_i > c_Y)`` for dual-burden EJ screening.

    When ``error_corr == 0`` (independent sources, e.g. ACS poverty + EPA PM2.5 or CDC WONDER),
    uses the exact product ``P(X_i > c_X) * P(Y_i > c_Y)``; when ``error_corr != 0`` (same-survey
    ACS variables), uses deterministic antithetic bivariate normal draws (``n_mc = 4000``).
    """
    if not -1.0 < float(error_corr) < 1.0:
        raise ValueError("error_corr must lie strictly in (-1, 1)")
    cols = [geoid_col, x_col, y_col]
    if x_se_col:
        cols.append(x_se_col)
    if y_se_col:
        cols.append(y_se_col)
    df = frame[cols].copy()
    df[x_col] = pd.to_numeric(df[x_col], errors="coerce")
    df[y_col] = pd.to_numeric(df[y_col], errors="coerce")
    if x_se_col:
        df[x_se_col] = pd.to_numeric(df[x_se_col], errors="coerce")
    if y_se_col:
        df[y_se_col] = pd.to_numeric(df[y_se_col], errors="coerce")
    df = df.dropna(subset=[x_col, y_col]).reset_index(drop=True)
    if df.empty:
        raise ValueError("no complete rows with finite x and y")

    x = df[x_col].to_numpy(float)
    y = df[y_col].to_numpy(float)
    sx = np.maximum(df[x_se_col].fillna(0.0).to_numpy(float), 0.0) if x_se_col else np.zeros(len(df))
    sy = np.maximum(df[y_se_col].fillna(0.0).to_numpy(float), 0.0) if y_se_col else np.zeros(len(df))

    cx = float(np.nanpercentile(x, 75)) if x_threshold is None else float(x_threshold)
    cy = float(np.nanpercentile(y, 75)) if y_threshold is None else float(y_threshold)

    sx_safe = np.where(sx > 0, sx, 1.0)
    sy_safe = np.where(sy > 0, sy, 1.0)
    px = np.where(sx > 0, 1.0 - stats.norm.cdf((cx - x) / sx_safe), (x > cx).astype(float))
    py = np.where(sy > 0, 1.0 - stats.norm.cdf((cy - y) / sy_safe), (y > cy).astype(float))

    rho = float(error_corr)
    if abs(rho) < 1e-12:
        p_joint = px * py
    else:
        rng = np.random.default_rng(seed)
        z1 = rng.standard_normal(2000)
        z2 = rng.standard_normal(2000)
        z1 = np.concatenate([z1, -z1])
        z2 = np.concatenate([z2, -z2])
        u1 = z1
        u2 = rho * z1 + np.sqrt(1.0 - rho ** 2) * z2
        p_joint = np.empty(len(df), dtype=float)
        for i in range(len(df)):
            xi = x[i] + sx[i] * u1
            yi = y[i] + sy[i] * u2
            p_joint[i] = float(np.mean((xi > cx) & (yi > cy)))

    with np.errstate(divide="ignore", invalid="ignore"):
        cv_x = np.where((sx > 0) & (np.abs(x) > 1e-12), 100.0 * sx / np.abs(x), 0.0)
        cv_y = np.where((sy > 0) & (np.abs(y) > 1e-12), 100.0 * sy / np.abs(y), 0.0)
    max_cv = np.maximum(cv_x, cv_y)
    unreliable = max_cv > float(max_cv_pct)

    out = pd.DataFrame({
        geoid_col: df[geoid_col].astype(str).to_numpy(),
        x_col: x,
        y_col: y,
        "p_x_exceed": np.round(px, 4),
        "p_y_exceed": np.round(py, 4),
        "p_joint_exceed": np.round(p_joint, 4),
        "max_cv_pct": np.round(max_cv, 2),
        "high_cv_flag": unreliable,
    }).sort_values(["p_joint_exceed", x_col, y_col], ascending=[False, False, False]).reset_index(drop=True)
    out["ej_rank"] = np.arange(1, len(out) + 1)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "x_threshold": round(cx, 6),
        "y_threshold": round(cy, 6),
        "error_corr": rho,
        "n_dual_burden_p80": int((out["p_joint_exceed"] >= 0.80).sum()),
        "n_dual_burden_p50": int((out["p_joint_exceed"] >= 0.50).sum()),
        "n_high_cv_flagged": int(unreliable.sum()),
        "top_dual_burden": out.head(max(int(top_k), 1)).to_dict(orient="records"),
        "table": out,
        "note": "Bivariate joint exceedance EJ screen; exploratory targeting diagnostic (verify high-CV areas with small-area smoothing).",
    }
