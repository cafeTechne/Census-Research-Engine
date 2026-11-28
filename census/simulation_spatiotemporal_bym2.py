# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 218: Finite-sample simulation calibration for Spatio-Temporal BYM2 (Knorr-Held Type I)."""
from __future__ import annotations

import json
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from .disease_mapping_core import scaled_icar_eigen
from .simulation_multicomponent_bym2 import build_multicomponent_graph
from .spatiotemporal_bym2 import _rw1_scaled_precision, spatiotemporal_bym2


def run_spatiotemporal_bym2_calibration(
    *,
    n_draws: int = 20,
    n_periods: int = 4,
    median_e: float = 50.0,
    sigma_s: float = 0.30,
    phi_s: float = 0.70,
    sigma_t: float = 0.08,
    sigma_st: float = 0.08,
    true_slope: float = 0.08,
    suppress_fraction: float = 0.05,
    seed: int = 218,
) -> Dict[str, Any]:
    """Simulate multi-component space-time Poisson panels and evaluate spatiotemporal_bym2 calibration."""
    rng = np.random.default_rng(seed)
    n, edges = build_multicomponent_graph(grid_side=3, n_islands=1)  # 19 areas, 3 components
    areas = [f"ST{i:02d}" for i in range(n)]
    periods = list(range(2019, 2019 + int(n_periods)))
    t_centered = np.arange(n_periods, dtype=float) - float(np.mean(np.arange(n_periods)))

    V_s, lam_s = scaled_icar_eigen(n, edges, allow_disconnected=True)
    eig_sd_s = sigma_s * np.sqrt(np.maximum((1.0 - phi_s) + phi_s * lam_s, 1e-12))
    V_t, lam_t = _rw1_scaled_precision(n_periods)
    eig_sd_t = sigma_t * np.sqrt(np.maximum(lam_t, 0.0))

    cov_obs: List[float] = []
    cov_supp: List[float] = []
    slope_hits: List[float] = []
    slope_errs: List[float] = []
    rmse_model: List[float] = []
    rmse_raw: List[float] = []

    for _ in range(int(n_draws)):
        b = V_s @ (eig_sd_s * rng.normal(size=n))
        gamma = V_t @ (eig_sd_t * rng.normal(size=n_periods))
        delta = rng.normal(0.0, sigma_st, size=(n, n_periods))

        rows = []
        true_rr_list = []
        for t_idx, yr in enumerate(periods):
            for i, gid in enumerate(areas):
                E = float(rng.uniform(0.6 * median_e, 1.4 * median_e))
                eta = b[i] + gamma[t_idx] + true_slope * t_centered[t_idx] + delta[i, t_idx]
                trr = float(np.exp(eta))
                y = float(rng.poisson(E * trr))
                rows.append({"GEOID": gid, "year": yr, "deaths": y, "expected": E})
                true_rr_list.append(trr)

        df = pd.DataFrame(rows)
        true_rr = np.asarray(true_rr_list, dtype=float)
        raw_smr = df["deaths"].to_numpy(float) / df["expected"].to_numpy(float)

        n_supp = max(1, int(round(len(df) * float(suppress_fraction))))
        supp_idx = rng.choice(len(df), size=n_supp, replace=False)
        supp_mask = np.zeros(len(df), dtype=bool)
        supp_mask[supp_idx] = True
        df_fit = df.copy()
        df_fit.loc[supp_idx, "deaths"] = np.nan

        res = spatiotemporal_bym2(
            df_fit, "GEOID", "year", "deaths", "expected",
            area_order=areas, edges=edges, allow_disconnected=True,
            sigma_s_grid=(0.15, 0.30, 0.55),
            phi_s_grid=(0.30, 0.70),
            sigma_t_grid=(0.05, 0.15),
            sigma_st_grid=(0.05, 0.15),
        )
        tab = res["table"]
        lo = tab["ci_lower"].to_numpy(float)
        hi = tab["ci_upper"].to_numpy(float)
        rr_hat = tab["relative_risk"].to_numpy(float)
        inside = (true_rr >= lo) & (true_rr <= hi)

        cov_obs.append(float(inside[~supp_mask].mean()))
        cov_supp.append(float(inside[supp_mask].mean()))
        rmse_model.append(float(np.sqrt(np.mean((rr_hat[~supp_mask] - true_rr[~supp_mask]) ** 2))))
        rmse_raw.append(float(np.sqrt(np.mean((raw_smr[~supp_mask] - true_rr[~supp_mask]) ** 2))))

        gt = res["global_time_trend"]
        true_rr_per = float(np.exp(true_slope))
        slope_hits.append(1.0 if gt["ci90_lower"] <= true_rr_per <= gt["ci90_upper"] else 0.0)
        slope_errs.append(float(gt["log_rr_per_period"] - true_slope))

    m_rmse = round(float(np.mean(rmse_model)), 4)
    r_rmse = round(float(np.mean(rmse_raw)), 4)
    return {
        "ok": True,
        "n_areas": n,
        "n_periods": int(n_periods),
        "n_draws": int(n_draws),
        "median_e": float(median_e),
        "true_slope_log_rr": float(true_slope),
        "coverage_observed_90": round(float(np.mean(cov_obs)), 4),
        "coverage_suppressed_90": round(float(np.mean(cov_supp)), 4),
        "coverage_global_trend_90": round(float(np.mean(slope_hits)), 4),
        "global_trend_bias": round(float(np.mean(slope_errs)), 5),
        "rmse_st_bym2": m_rmse,
        "rmse_raw_smr": r_rmse,
        "beats_raw_smr": bool(m_rmse < r_rmse),
        "note": "Diagnostic finite-sample calibration of exploratory Knorr-Held Type I spatio-temporal BYM2.",
    }


if __name__ == "__main__":
    print(json.dumps(run_spatiotemporal_bym2_calibration(n_draws=20), indent=2))
