# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 96: spatial disease mapping of counts with BYM2 and exceedance probabilities (backlog N73; Moraga 2023,
chapters 9-10). Laplace approximation (``census/disease_mapping_core.py``); no INLA dependency.

Validation (``docs/audits/disease_mapping_validation.md``; criterion tag ``criterion-r96``), MI counties and Wayne
County tracts, 500 draws per cell: relative-risk intervals covered .840-.896 (B1) and .851-.897 (B2) in 15 of 16
cells but .796/.790 in one (83 counties, median expected count 5, weak and mostly unstructured variation), so the
pre-set rule failed and the intervals are exploratory. Exceedance probabilities were calibrated in every cell (areas
with P(RR > 1.2) >= .8 were truly above 1.2 in 75-96% of cases). BYM2 had lower error than Poisson-gamma EB and raw
SMRs in every cell.
Suppressed counts (WONDER 1-9, given as missing) contribute no likelihood: those areas' relative risks are
predictions from their neighbours and covariates, labelled as such, and nothing is derived from the hidden count.
"""
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from . import disease_mapping_core as dm

AUDIT = "docs/audits/disease_mapping_validation.md"
REPAIRS_AUDIT = "docs/audits/repairs104_validation.md"
MULTICOMP_AUDIT = "docs/audits/multicomponent_bym2_validation.md"
VALIDATED = {"B1": False, "B2": False}   # criterion not met in 1 of 16 cells (see module docstring)
B3_MIN_MEDIAN_E = 30.0                   # Round 104: B3 (PC prior + log-grid Jacobian) validated from median E >= 30
B3_MULTICOMP_MIN_AREAS = 20              # Round 215: 4-cell x 500-draw multi-component validation (n=34, E>=30)
EXCEEDANCE_CALIBRATED = True


def _fit_with_missing(y, E, X, eigen, method: str = "B2", grid: str = "full"):
    """Missing counts: drop their likelihood terms by giving them zero exposure (E = 0 contributes nothing)."""
    obs = np.isfinite(y)
    y2 = np.where(obs, y, 0.0); E2 = np.where(obs, E, 1e-12)
    if method == "B3":
        from . import repairs104_core as r104
        return {"B3": r104.bym2_pc(y2, E2, X=X, eigen=eigen, grid=grid)}
    return dm.bym2(y2, E2, X=X, eigen=eigen, grid=grid)


def disease_map(frame: pd.DataFrame, observed: str, expected: str, edges: Sequence[Tuple[int, int]],
                covariates: Sequence[str] = (), threshold: float = 1.2, method: str = "B2",
                allow_disconnected: bool = False, grid: str = "full") -> Dict[str, Any]:
    """Relative risks (observed / expected, smoothed by BYM2) with 90% intervals and P(RR > threshold) per area.
    ``frame`` rows align with the 0-based ``edges`` (a connected neighbour graph unless ``allow_disconnected=True``,
    Round 200 / N132). ``method="B3"`` (Round 104) adds the Riebler et al. (2016) PC prior and log-grid Jacobian
    (validated when median expected count >= 30, single connected component, and all counts are observed)."""
    if method not in ("B1", "B2", "B3"):
        raise ValueError("method must be 'B1' (empirical Bayes), 'B2' (flat grid) or 'B3' (PC-prior grid)")
    y = pd.to_numeric(frame[observed], errors="coerce").to_numpy(float)
    E = pd.to_numeric(frame[expected], errors="coerce").to_numpy(float)
    if not (np.isfinite(E).all() and (E > 0).all()):
        raise ValueError("expected counts must be positive for every area")
    if np.any(y[np.isfinite(y)] < 0) or not np.allclose(y[np.isfinite(y)], np.round(y[np.isfinite(y)])):
        raise ValueError("observed must be non-negative integer counts (missing = suppressed)")
    X = frame[list(covariates)].apply(pd.to_numeric, errors="coerce").to_numpy(float) if covariates else None
    if X is not None and not np.isfinite(X).all():
        raise ValueError("covariates must be complete")
    comps = dm.graph_components(len(frame), edges)
    n_components = len(comps)
    n_islands = sum(1 for c in comps if len(c) == 1)
    eigen = dm.scaled_icar_eigen(len(frame), edges, allow_disconnected=allow_disconnected)
    fit = _fit_with_missing(y, E, X, eigen, method=method, grid=grid)[method]
    p = dm.exceedance(fit, threshold)
    missing = ~np.isfinite(y)
    geoids = (
        frame["GEOID"].astype(str).to_numpy()
        if "GEOID" in frame.columns
        else (frame["geoid"].astype(str).to_numpy() if "geoid" in frame.columns else frame.index.astype(str).to_numpy())
    )
    out = pd.DataFrame({"GEOID": geoids, "expected": E, "relative_risk": fit["rr"],
                        "ci_lower": fit["lower"], "ci_upper": fit["upper"], "p_exceed": p,
                        "count_used": ~missing})
    med_e = float(np.median(E))
    if method == "B3":
        comp_ok = (n_components == 1) or (len(frame) >= B3_MULTICOMP_MIN_AREAS)
        validated = bool(med_e >= B3_MIN_MEDIAN_E and not missing.any() and grid == "full" and comp_ok)
    else:
        validated = bool(VALIDATED[method])
    notes = ["BYM2 Poisson model (scaled ICAR + unstructured effects), Laplace approximation; relative risks are "
             "shrunk toward the neighbourhood and overall level (Moraga 2023 ch. 10).",
             f"Hyperparameters: sigma {fit['sigma']:.3g}, phi {fit['phi']:.2f} (share of spatially structured variance)."]
    if n_components > 1:
        if validated:
            notes.append(f"Multi-component BYM2 scaling (Freni-Sterrantino et al. 2018) applied across {n_components} "
                         f"connected components ({n_islands} isolated island(s) given unstructured IID prior); validated "
                         f"for B3 with median E >= {B3_MIN_MEDIAN_E:.0f} and n >= {B3_MULTICOMP_MIN_AREAS} ({MULTICOMP_AUDIT}).")
        else:
            notes.append(f"Multi-component BYM2 scaling (Freni-Sterrantino et al. 2018) applied across {n_components} "
                         f"connected components ({n_islands} isolated island(s) given unstructured IID prior); intervals "
                         f"are exploratory (validated for B3 full grid with median E >= {B3_MIN_MEDIAN_E:.0f}, "
                         f"n >= {B3_MULTICOMP_MIN_AREAS}, and no suppressed counts; {MULTICOMP_AUDIT}).")
    if grid != "full":
        notes.append(f"Coarse-to-fine grid approximation ({fit.get('grid_points_evaluated')} of 70 points) used; "
                     "use grid='full' for confirmatory B3 validation.")
    if missing.any():
        notes.append(f"{int(missing.sum())} area(s) with suppressed counts: relative risks predicted from neighbours "
                     "only (not validated; nothing derived from the hidden counts).")
    if not validated:
        if method == "B3":
            notes.append(f"Relative-risk intervals are exploratory: B3 (PC-prior grid) is validated from median "
                         f"expected count >= {B3_MIN_MEDIAN_E:.0f} on a single connected component without suppressed "
                         f"counts (median here {med_e:.1f}, components {n_components}; {REPAIRS_AUDIT}). Exceedance "
                         "probabilities were calibrated in validation.")
        else:
            notes.append(f"Relative-risk intervals are exploratory: they under-covered (.79-.80) with very small expected "
                         f"counts (median 5) across few areas, and covered .84-.90 otherwise ({AUDIT}). Exceedance "
                         "probabilities were calibrated in validation.")
    return dict(method=method, threshold=threshold, table=out, sigma=fit["sigma"], phi=fit["phi"],
                n_components=n_components, n_islands=n_islands, grid=grid,
                grid_points_evaluated=int(fit.get("grid_points_evaluated", 70)),
                validated=validated, notes=notes, audit=REPAIRS_AUDIT if method == "B3" else AUDIT)


def _spatial_bfs_folds(n: int, edges: Sequence[Tuple[int, int]], k_folds: int) -> np.ndarray:
    """Partition nodes into ``k_folds`` spatially contiguous blocks via BFS traversal."""
    adj = [[] for _ in range(n)]
    for a, b in edges:
        if 0 <= a < n and 0 <= b < n and a != b:
            adj[a].append(b)
            adj[b].append(a)
    visited = [False] * n
    order = []
    for start in range(n):
        if visited[start]:
            continue
        queue = [start]
        visited[start] = True
        while queue:
            u = queue.pop(0)
            order.append(u)
            for v in sorted(adj[u]):
                if not visited[v]:
                    visited[v] = True
                    queue.append(v)
    folds = np.zeros(n, dtype=int)
    block = max(1, int(np.ceil(n / float(k_folds))))
    for pos, node in enumerate(order):
        folds[node] = min(pos // block, k_folds - 1)
    return folds


def disease_map_cv(
    frame: pd.DataFrame,
    observed: str,
    expected: str,
    edges: Sequence[Tuple[int, int]],
    *,
    covariates: Sequence[str] = (),
    k_folds: int = 5,
    method: str = "B3",
    allow_disconnected: bool = False,
    grid: str = "full",
) -> Dict[str, Any]:
    """Round 221: Out-of-sample spatial block cross-validation for BYM2 disease mapping.

    Masks each spatially contiguous BFS fold as missing (using BYM2's native missing-count
    prediction mechanism), predicts held-out counts strictly from training neighbors/covariates,
    and reports held-out Poisson log-score, RMSE/MAE vs. null baseline, and 90% predictive coverage.
    """
    from scipy import stats

    y_all = pd.to_numeric(frame[observed], errors="coerce").to_numpy(float)
    E_all = pd.to_numeric(frame[expected], errors="coerce").to_numpy(float)
    n = len(frame)
    k = max(2, min(int(k_folds), n))
    folds = _spatial_bfs_folds(n, edges, k)

    pred_rr = np.full(n, np.nan)
    pred_lo = np.full(n, np.nan)
    pred_hi = np.full(n, np.nan)
    for f_idx in range(k):
        test_mask = folds == f_idx
        if not test_mask.any() or test_mask.all():
            continue
        df_fold = frame.copy()
        df_fold.loc[test_mask, observed] = np.nan
        res_f = disease_map(
            df_fold, observed, expected, edges,
            covariates=covariates, method=method,
            allow_disconnected=allow_disconnected, grid=grid,
        )
        tab = res_f["table"]
        pred_rr[test_mask] = tab["relative_risk"].to_numpy(float)[test_mask]
        pred_lo[test_mask] = tab["ci_lower"].to_numpy(float)[test_mask]
        pred_hi[test_mask] = tab["ci_upper"].to_numpy(float)[test_mask]

    valid = np.isfinite(y_all) & np.isfinite(pred_rr) & (E_all > 0)
    y_v = y_all[valid]
    E_v = E_all[valid]
    mu_hat = E_v * pred_rr[valid]
    mu_null = E_v * (float(np.sum(y_v)) / float(np.sum(E_v)))

    # Held-out Poisson log-score (higher is better)
    log_score_bym2 = float(np.mean(stats.poisson.logpmf(np.round(y_v), np.maximum(mu_hat, 1e-9))))
    log_score_null = float(np.mean(stats.poisson.logpmf(np.round(y_v), np.maximum(mu_null, 1e-9))))
    rmse_bym2 = float(np.sqrt(np.mean((mu_hat - y_v) ** 2)))
    rmse_null = float(np.sqrt(np.mean((mu_null - y_v) ** 2)))
    mae_bym2 = float(np.mean(np.abs(mu_hat - y_v)))

    # 90% Poisson-lognormal predictive coverage using held-out RR 90% CI endpoints
    q_lo = stats.poisson.ppf(0.05, np.maximum(E_v * pred_lo[valid], 1e-9))
    q_hi = stats.poisson.ppf(0.95, np.maximum(E_v * pred_hi[valid], 1e-9))
    cov_90 = float(np.mean((y_v >= q_lo) & (y_v <= q_hi)))

    geoids_cv = (
        frame["GEOID"].astype(str).to_numpy()
        if "GEOID" in frame.columns
        else (frame["geoid"].astype(str).to_numpy() if "geoid" in frame.columns else frame.index.astype(str).to_numpy())
    )
    pred_df = pd.DataFrame({
        "GEOID": geoids_cv,
        "fold": folds,
        "expected": E_all,
        "pred_rr": pred_rr,
        "pred_count": E_all * pred_rr,
        "pred_ci_lower": pred_lo,
        "pred_ci_upper": pred_hi,
    })
    return {
        "ok": True,
        "method": method,
        "k_folds": k,
        "n_evaluated": int(valid.sum()),
        "mean_poisson_log_score": round(log_score_bym2, 4),
        "null_poisson_log_score": round(log_score_null, 4),
        "improves_over_null_log_score": bool(log_score_bym2 > log_score_null),
        "rmse_count": round(rmse_bym2, 4),
        "null_rmse_count": round(rmse_null, 4),
        "mae_count": round(mae_bym2, 4),
        "predictive_coverage_90": round(cov_90, 4),
        "table": pred_df,
        "note": "Out-of-sample spatial block CV (BFS contiguous folds) via BYM2 missing-count prediction.",
    }
