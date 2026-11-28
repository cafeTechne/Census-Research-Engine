# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 216: Spatio-Temporal BYM2 (Knorr-Held Type I) Poisson disease mapping via Laplace approximation.

Extends ``census/disease_mapping_core.py`` to multi-period area panels without any INLA dependency:
    y_{it} ~ Poisson(E_{it} * theta_{it})
    log(theta_{it}) = x_{it}' beta + b_i + gamma_t + delta_{it}

where:
- ``b`` is a scaled spatial BYM2 random effect (supports ``allow_disconnected=True`` for islands/multi-component graphs),
- ``gamma`` is a scaled temporal RW1 random effect on the ordered T-period chain (sum-to-zero),
- ``delta`` is a Knorr-Held (2000) Type I unstructured space-time interaction (iid Normal(0, sigma_st^2)),
- ``x_{it}`` includes an intercept, a centered linear time trend, and optional user covariates.

Status: exploratory until a pre-specified finite-sample simulation validation is completed.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from scipy.linalg import cho_factor, cho_solve

from . import disease_mapping_core as dmc

Z90 = float(stats.norm.ppf(0.95))
BETA_PRIOR_SD = 100.0


def _rw1_scaled_precision(T: int) -> Tuple[np.ndarray, np.ndarray]:
    """Eigendecomposition (V_t, lam_t) of the scaled RW1 covariance on a T-period chain (zero for constant)."""
    if T < 2:
        raise ValueError("spatiotemporal_bym2 requires at least 2 time periods")
    edges = [(t, t + 1) for t in range(T - 1)]
    return dmc.scaled_icar_eigen(T, edges, allow_disconnected=False)


def _fit_st_laplace(
    y: np.ndarray,
    E: np.ndarray,
    X: np.ndarray,
    area_idx: np.ndarray,
    time_idx: np.ndarray,
    V_s: np.ndarray,
    lam_s: np.ndarray,
    V_t: np.ndarray,
    lam_t: np.ndarray,
    sigma_s: float,
    phi_s: float,
    sigma_t: float,
    sigma_st: float,
    z0: Optional[np.ndarray] = None,
    iters: int = 40,
):
    """Newton mode + Laplace log marginal likelihood for Knorr-Held Type I space-time BYM2."""
    N = len(y)
    p = X.shape[1]
    n = len(lam_s)
    T = len(lam_t)
    dim = p + n + T + N

    # Prior precision blocks
    d_s = (sigma_s ** 2) * ((1.0 - phi_s) + phi_s * lam_s)
    Q_s = (V_s / d_s) @ V_s.T
    # Temporal RW1 + tiny ridge on constant mode so precision is SPD (mean absorbed by intercept)
    d_t = (sigma_t ** 2) * np.where(lam_t > 1e-12, lam_t, 1e-6)
    Q_t = (V_t / d_t) @ V_t.T
    prec_st = 1.0 / max(sigma_st ** 2, 1e-8)

    Qz = np.zeros((dim, dim), dtype=float)
    Qz[:p, :p] = np.eye(p) / (BETA_PRIOR_SD ** 2)
    Qz[p : p + n, p : p + n] = Q_s
    Qz[p + n : p + n + T, p + n : p + n + T] = Q_t
    Qz[p + n + T :, p + n + T :].flat[:: N + 1] = prec_st

    # Build sparse-like design matrix A of shape (N, dim): [X, Z_s, Z_t, I_N]
    # Use direct index accumulation for O(N) eta/grad and exact block Hessian
    obs_mask = np.isfinite(y)
    y_eff = np.where(obs_mask, y, 0.0)
    E_eff = np.where(obs_mask, E, 1e-12)

    z = np.zeros(dim, dtype=float) if z0 is None else z0.copy()
    if z0 is None:
        z[0] = np.log(max(float(y_eff.sum()), 0.5) / max(float(E_eff.sum()), 1e-12))

    def _eta(zv: np.ndarray) -> np.ndarray:
        return X @ zv[:p] + zv[p + area_idx] + zv[p + n + time_idx] + zv[p + n + T :]

    def _build_g_H(zv: np.ndarray):
        eta = _eta(zv)
        mu = E_eff * np.exp(np.clip(eta, -20.0, 20.0))
        r = y_eff - mu

        # Gradient A.T @ r - Qz @ z
        g = -(Qz @ zv)
        g[:p] += X.T @ r
        np.add.at(g[p : p + n], area_idx, r)
        np.add.at(g[p + n : p + n + T], time_idx, r)
        g[p + n + T :] += r

        # Exact block Hessian H = A.T @ diag(mu) @ A + Qz
        H = Qz.copy()
        Xw = X * mu[:, None]
        H[:p, :p] += X.T @ Xw
        # (beta, s) and (s, beta)
        for j in range(p):
            np.add.at(H[j, p : p + n], area_idx, Xw[:, j])
            np.add.at(H[j, p + n : p + n + T], time_idx, Xw[:, j])
        H[p : p + n, :p] = H[:p, p : p + n].T
        H[p + n : p + n + T, :p] = H[:p, p + n : p + n + T].T
        # (beta, delta)
        H[:p, p + n + T :] += Xw.T
        H[p + n + T :, :p] += Xw
        # (s, s) diagonal
        s_diag = np.zeros(n, dtype=float)
        np.add.at(s_diag, area_idx, mu)
        H[p : p + n, p : p + n].flat[:: n + 1] += s_diag
        # (t, t) diagonal
        t_diag = np.zeros(T, dtype=float)
        np.add.at(t_diag, time_idx, mu)
        H[p + n : p + n + T, p + n : p + n + T].flat[:: T + 1] += t_diag
        # (s, t) cross block
        st_block = np.zeros((n, T), dtype=float)
        np.add.at(st_block, (area_idx, time_idx), mu)
        H[p : p + n, p + n : p + n + T] += st_block
        H[p + n : p + n + T, p : p + n] += st_block.T
        # (s, delta), (t, delta), (delta, delta)
        obs_idx = np.arange(N)
        H[p + area_idx, p + n + T + obs_idx] += mu
        H[p + n + T + obs_idx, p + area_idx] += mu
        H[p + n + time_idx, p + n + T + obs_idx] += mu
        H[p + n + T + obs_idx, p + n + time_idx] += mu
        H[p + n + T :, p + n + T :].flat[:: N + 1] += mu
        return eta, mu, g, H

    for _ in range(iters):
        eta, mu, g, H = _build_g_H(z)
        cf = cho_factor(H)
        step = cho_solve(cf, g)
        z += step
        if np.max(np.abs(step)) < 1e-7:
            break

    eta, mu, _, H = _build_g_H(z)
    cf = cho_factor(H)
    ldH = 2.0 * float(np.sum(np.log(np.diag(cf[0]))))
    ldQ = (
        -p * 2.0 * np.log(BETA_PRIOR_SD)
        - float(np.sum(np.log(d_s)))
        - float(np.sum(np.log(d_t)))
        + N * np.log(prec_st)
    )
    ll = float(np.sum(y_eff * eta - mu) - 0.5 * (z @ Qz @ z) + 0.5 * ldQ - 0.5 * ldH)
    return ll, z, eta, cf


def _posterior_eta_var(cf, X: np.ndarray, area_idx: np.ndarray, time_idx: np.ndarray, n: int, T: int) -> np.ndarray:
    """Compute diagonal of A H^{-1} A^T where A = [X, Z_s, Z_t, I_N]."""
    N, p = X.shape
    dim = p + n + T + N
    A = np.zeros((N, dim), dtype=float)
    A[:, :p] = X
    obs = np.arange(N)
    A[obs, p + area_idx] = 1.0
    A[obs, p + n + time_idx] = 1.0
    A[obs, p + n + T + obs] = 1.0
    sol = cho_solve(cf, A.T)
    return np.einsum("ij,ji->i", A, sol)


def spatiotemporal_bym2(
    frame: pd.DataFrame,
    geoid_col: str,
    period_col: str,
    observed: str,
    expected: str,
    area_order: Sequence[str],
    edges: Sequence[Tuple[int, int]],
    *,
    covariates: Sequence[str] = (),
    threshold: float = 1.2,
    allow_disconnected: bool = False,
    sigma_s_grid: Sequence[float] = (0.15, 0.35, 0.70),
    phi_s_grid: Sequence[float] = (0.25, 0.65, 0.90),
    sigma_t_grid: Sequence[float] = (0.05, 0.20),
    sigma_st_grid: Sequence[float] = (0.05, 0.20),
    method: str = "grid",
) -> Dict[str, Any]:
    """Fit Knorr-Held Type I Spatio-Temporal BYM2 Poisson model via Laplace approximation.

    ``method="grid"`` (default, Round 223) integrates hyperparameter uncertainty over the
    ``(sigma_s, phi_s, sigma_t, sigma_st)`` grid via law of total variance; ``method="eb"``
    uses the empirical-Bayes MAP hyperparameters.
    ``area_order`` defines the 0-based indexing of ``edges`` (matching GEOID strings in ``geoid_col``).
    """
    if method not in ("grid", "eb"):
        raise ValueError("method must be 'grid' or 'eb'")
    df = frame.copy()
    df[geoid_col] = df[geoid_col].astype(str)
    area_list = [str(a) for a in area_order]
    area_to_idx = {a: i for i, a in enumerate(area_list)}
    periods = sorted(df[period_col].unique().tolist())
    if len(periods) < 2:
        raise ValueError("spatiotemporal_bym2 requires at least 2 distinct periods")
    period_to_idx = {per: t for t, per in enumerate(periods)}

    df = df[df[geoid_col].isin(area_to_idx)].copy().reset_index(drop=True)
    if df.empty:
        raise ValueError("no rows in frame matched area_order")

    y = pd.to_numeric(df[observed], errors="coerce").to_numpy(float)
    E = pd.to_numeric(df[expected], errors="coerce").to_numpy(float)
    if not (np.isfinite(E).all() and (E > 0).all()):
        raise ValueError("expected counts must be finite and positive")
    obs_fin = y[np.isfinite(y)]
    if np.any(obs_fin < 0) or not np.allclose(obs_fin, np.round(obs_fin)):
        raise ValueError("observed must be non-negative integer counts (missing = suppressed)")

    area_idx = df[geoid_col].map(area_to_idx).to_numpy(int)
    time_idx = df[period_col].map(period_to_idx).to_numpy(int)
    t_centered = time_idx.astype(float) - float(np.mean(np.arange(len(periods))))

    x_cols = [np.ones(len(df), dtype=float), t_centered]
    if covariates:
        X_cov = df[list(covariates)].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        if not np.isfinite(X_cov).all():
            raise ValueError("covariates must be complete and finite")
        x_cols.append(X_cov)
    X = np.column_stack(x_cols)

    n = len(area_list)
    T = len(periods)
    comps = dmc.graph_components(n, edges)
    V_s, lam_s = dmc.scaled_icar_eigen(n, edges, allow_disconnected=allow_disconnected)
    V_t, lam_t = _rw1_scaled_precision(T)

    fits: List[Tuple[float, float, float, float, float, np.ndarray, np.ndarray, Any]] = []
    z0 = None
    grid_evals = 0
    for s_s in sigma_s_grid:
        for ph_s in phi_s_grid:
            for s_t in sigma_t_grid:
                for s_st in sigma_st_grid:
                    ll, z, eta, cf = _fit_st_laplace(
                        y, E, X, area_idx, time_idx,
                        V_s, lam_s, V_t, lam_t,
                        float(s_s), float(ph_s), float(s_t), float(s_st),
                        z0=z0,
                    )
                    z0 = z
                    grid_evals += 1
                    fits.append((ll, float(s_s), float(ph_s), float(s_t), float(s_st), z, eta, cf))

    lls = np.array([f[0] for f in fits], dtype=float)
    best_idx = int(np.argmax(lls))
    ll, s_s, ph_s, s_t, s_st, z, eta_map, cf_map = fits[best_idx]

    p = X.shape[1]
    e1 = np.zeros(len(z), dtype=float)
    e1[1] = 1.0

    if method == "grid":
        w = np.exp(lls - lls.max())
        w /= w.sum()
        keep = np.flatnonzero(w > 1e-3)
        if best_idx not in keep:
            keep = np.append(keep, best_idx)
        wk = w[keep] / w[keep].sum()

        M = np.array([fits[i][6] for i in keep], dtype=float)
        V = np.array([np.clip(_posterior_eta_var(fits[i][7], X, area_idx, time_idx, n, T), 1e-12, None) for i in keep], dtype=float)
        eta = wk @ M
        var_eta = np.clip(wk @ (V + M ** 2) - eta ** 2, 1e-12, None)

        slopes_k = np.array([float(fits[i][5][1]) for i in keep], dtype=float)
        slope_vars_k = np.array([max(float(cho_solve(fits[i][7], e1)[1]), 1e-12) for i in keep], dtype=float)
        slope_est = float(wk @ slopes_k)
        slope_var = max(float(wk @ (slope_vars_k + slopes_k ** 2) - slope_est ** 2), 1e-12)
        slope_se = float(np.sqrt(slope_var))
        n_grid_kept = int(len(keep))
    else:
        eta = eta_map
        var_eta = np.clip(_posterior_eta_var(cf_map, X, area_idx, time_idx, n, T), 1e-12, None)
        slope_est = float(z[1])
        slope_se = float(np.sqrt(max(float(cho_solve(cf_map, e1)[1]), 1e-12)))
        n_grid_kept = 1

    sd_eta = np.sqrt(var_eta)
    p_exc = 1.0 - stats.norm.cdf((np.log(threshold) - eta) / sd_eta)

    out_table = pd.DataFrame({
        geoid_col: df[geoid_col].to_numpy(),
        period_col: df[period_col].to_numpy(),
        "expected": E,
        "relative_risk": np.exp(eta),
        "ci_lower": np.exp(eta - Z90 * sd_eta),
        "ci_upper": np.exp(eta + Z90 * sd_eta),
        "p_exceed": p_exc,
        "count_used": np.isfinite(y),
    })

    # Per-area summary: spatial RR + empirical linear trend of log(RR) over periods
    b_hat = z[p : p + n]
    gamma_hat = z[p + n : p + n + T]
    area_rows: List[Dict[str, Any]] = []
    for i, gid in enumerate(area_list):
        sub_mask = area_idx == i
        if sub_mask.sum() >= 2:
            ti = t_centered[sub_mask]
            ei = eta[sub_mask]
            denom = float(np.sum((ti - ti.mean()) ** 2))
            area_slope = float(np.sum((ti - ti.mean()) * (ei - ei.mean())) / denom) if denom > 0 else 0.0
        else:
            area_slope = float("nan")
        area_rows.append({
            geoid_col: gid,
            "spatial_rr": round(float(np.exp(b_hat[i])), 4),
            "trend_slope_log_rr": round(area_slope, 5) if np.isfinite(area_slope) else None,
        })

    period_rows = [
        {
            period_col: periods[t],
            "temporal_rr": round(float(np.exp(gamma_hat[t] + slope_est * (t - np.mean(np.arange(T))))), 4),
        }
        for t in range(T)
    ]

    return {
        "ok": True,
        "method": f"spatiotemporal_bym2_type1_{method}",
        "validated": False,
        "threshold": float(threshold),
        "n_areas": n,
        "n_periods": T,
        "n_obs": int(len(df)),
        "n_components": len(comps),
        "n_islands": sum(1 for c in comps if len(c) == 1),
        "grid_points_evaluated": grid_evals,
        "grid_points_integrated": n_grid_kept,
        "hyperparameters": {
            "sigma_spatial": s_s,
            "phi_spatial": ph_s,
            "sigma_temporal": s_t,
            "sigma_interaction": s_st,
            "loglik": round(float(ll), 4),
        },
        "global_time_trend": {
            "log_rr_per_period": round(slope_est, 5),
            "se": round(slope_se, 5),
            "rr_per_period": round(float(np.exp(slope_est)), 4),
            "ci90_lower": round(float(np.exp(slope_est - Z90 * slope_se)), 4),
            "ci90_upper": round(float(np.exp(slope_est + Z90 * slope_se)), 4),
        },
        "table": out_table,
        "area_summary": pd.DataFrame(area_rows),
        "period_summary": pd.DataFrame(period_rows),
        "notes": [
            "Knorr-Held Type I Spatio-Temporal BYM2 (spatial BYM2 + temporal RW1 + linear trend + iid space-time interaction), Laplace EB approximation.",
            "Status is exploratory (validated=False) until a pre-specified finite-sample spatio-temporal simulation validation is completed.",
        ],
    }
