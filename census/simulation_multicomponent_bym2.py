# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 206: Finite-sample simulation calibration for multi-component & island-aware BYM2 (N132)."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from .disease_mapping import disease_map
from .disease_mapping_core import graph_components, scaled_icar_eigen


def build_multicomponent_graph(grid_side: int = 4, n_islands: int = 2) -> Tuple[int, List[Tuple[int, int]]]:
    """Build two disconnected ``grid_side x grid_side`` rook lattices plus ``n_islands`` isolated nodes."""
    m = grid_side * grid_side
    edges: List[Tuple[int, int]] = []
    for block in (0, m):
        for r in range(grid_side):
            for c in range(grid_side):
                u = block + r * grid_side + c
                if c + 1 < grid_side:
                    edges.append((u, u + 1))
                if r + 1 < grid_side:
                    edges.append((u, u + grid_side))
    n_total = 2 * m + int(n_islands)
    return n_total, edges


def run_multicomponent_bym2_calibration(
    *,
    n_draws: int = 30,
    median_e: float = 40.0,
    sigma: float = 0.35,
    phi: float = 0.70,
    threshold: float = 1.2,
    seed: int = 206,
) -> Dict[str, Any]:
    """Simulate Poisson counts from a 4-component (2 lattices + 2 islands) BYM2 DGP and evaluate B3 coverage."""
    rng = np.random.default_rng(seed)
    n, edges = build_multicomponent_graph(grid_side=4, n_islands=2)
    comps = graph_components(n, edges)
    island_mask = np.zeros(n, dtype=bool)
    for c in comps:
        if len(c) == 1:
            island_mask[c[0]] = True

    V, lam = scaled_icar_eigen(n, edges, allow_disconnected=True)
    # Exact multi-component BYM2 covariance eigenvalues: sigma^2 * ((1 - phi) + phi * lam)
    eig_sd = sigma * np.sqrt(np.maximum((1.0 - phi) + phi * lam, 1e-12))

    cov_conn: List[float] = []
    cov_isl: List[float] = []
    rmse_bym2: List[float] = []
    rmse_smr: List[float] = []
    exc_hits: List[float] = []

    for _ in range(int(n_draws)):
        E = rng.uniform(0.6 * median_e, 1.4 * median_e, size=n)
        b = V @ (eig_sd * rng.normal(size=n))
        true_rr = np.exp(b)
        y = rng.poisson(E * true_rr)
        df = pd.DataFrame({"GEOID": [f"M{i:03d}" for i in range(n)], "y": y, "E": E})
        res = disease_map(df, "y", "E", edges, threshold=threshold, method="B3", allow_disconnected=True)
        tab = res["table"]
        lo = tab["ci_lower"].to_numpy(float)
        hi = tab["ci_upper"].to_numpy(float)
        rr_hat = tab["relative_risk"].to_numpy(float)
        p_exc = tab["p_exceed"].to_numpy(float)
        inside = (true_rr >= lo) & (true_rr <= hi)

        cov_conn.append(float(inside[~island_mask].mean()))
        cov_isl.append(float(inside[island_mask].mean()))
        rmse_bym2.append(float(np.sqrt(np.mean((rr_hat - true_rr) ** 2))))
        rmse_smr.append(float(np.sqrt(np.mean((y / E - true_rr) ** 2))))
        hi_flag = p_exc >= 0.8
        if hi_flag.any():
            exc_hits.append(float((true_rr[hi_flag] > threshold).mean()))

    mean_cov_conn = round(float(np.mean(cov_conn)), 4)
    mean_cov_isl = round(float(np.mean(cov_isl)), 4)
    mean_rmse_bym2 = round(float(np.mean(rmse_bym2)), 4)
    mean_rmse_smr = round(float(np.mean(rmse_smr)), 4)
    return {
        "ok": True,
        "n_areas": n,
        "n_components": len(comps),
        "n_islands": int(island_mask.sum()),
        "n_draws": int(n_draws),
        "median_e": float(median_e),
        "sigma": float(sigma),
        "phi": float(phi),
        "coverage_connected_90": mean_cov_conn,
        "coverage_islands_90": mean_cov_isl,
        "rmse_bym2": mean_rmse_bym2,
        "rmse_raw_smr": mean_rmse_smr,
        "bym2_beats_raw_smr": bool(mean_rmse_bym2 < mean_rmse_smr),
        "exceedance_precision_p80": round(float(np.mean(exc_hits)), 4) if exc_hits else None,
        "note": "Diagnostic calibration of multi-component BYM2 (B3); multi-component fits stay exploratory until full pre-registered 500-draw grid validation.",
    }


def _eval_validation_cell(spec: Tuple[float, float, float, int, int]) -> Dict[str, Any]:
    median_e, sigma, phi, n_draws, seed = spec
    return run_multicomponent_bym2_calibration(
        n_draws=n_draws,
        median_e=median_e,
        sigma=sigma,
        phi=phi,
        seed=seed,
    )


def run_multicomponent_bym2_validation_grid(
    *,
    n_draws: int = 500,
    out_md_path: str | None = "docs/audits/multicomponent_bym2_validation.md",
    max_workers: int = 4,
) -> Dict[str, Any]:
    """Pre-specified 4-cell x 500-draw finite-sample validation of multi-component & island-aware BYM2 (B3).

    Pre-specified criterion (matching Round 96/104):
    - Connected 90% CI coverage in [0.86, 0.94] in every cell
    - Island 90% CI coverage in [0.86, 0.94] in every cell
    - BYM2 RMSE < raw SMR RMSE in every cell
    - Exceedance precision at P(RR > 1.2) >= 0.80 at least 0.75 in every cell
    """
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path

    specs = [
        (30.0, 0.35, 0.50, int(n_draws), 21501),
        (30.0, 0.35, 0.80, int(n_draws), 21502),
        (60.0, 0.35, 0.50, int(n_draws), 21503),
        (60.0, 0.35, 0.80, int(n_draws), 21504),
    ]
    if max_workers > 1:
        with ProcessPoolExecutor(max_workers=min(int(max_workers), len(specs))) as ex:
            cells = list(ex.map(_eval_validation_cell, specs))
    else:
        cells = [_eval_validation_cell(s) for s in specs]

    for c in cells:
        c["passed"] = bool(
            0.86 <= c["coverage_connected_90"] <= 0.94
            and 0.86 <= c["coverage_islands_90"] <= 0.94
            and c["bym2_beats_raw_smr"]
            and (c["exceedance_precision_p80"] is None or c["exceedance_precision_p80"] >= 0.75)
        )
    all_passed = all(c["passed"] for c in cells)
    summary = {
        "ok": True,
        "n_draws_per_cell": int(n_draws),
        "n_cells": len(cells),
        "all_cells_passed": all_passed,
        "criterion": "connected_90 in [0.86,0.94] AND islands_90 in [0.86,0.94] AND rmse_bym2 < rmse_raw_smr AND exc_prec >= 0.75",
        "cells": cells,
    }
    if out_md_path is not None:
        lines = [
            "# Multi-Component & Island-Aware BYM2 (`B3`) Finite-Sample Validation",
            "",
            f"- **Design:** 4-component graph (two 4×4 disconnected rook lattices + 2 isolated islands; `n = 34` areas), **`{n_draws}` Monte Carlo draws per cell** (`{len(cells) * int(n_draws)}` total draws).",
            f"- **Pre-specified criterion:** Connected 90% CI coverage ∈ `[0.86, 0.94]`, island 90% CI coverage ∈ `[0.86, 0.94]`, `RMSE(BYM2) < RMSE(raw SMR)`, and exceedance precision (`P(RR > 1.2) ≥ 0.80`) ≥ `0.75` in **every** cell.",
            f"- **Verdict:** **`{'PASSED (validated for median E >= 30)' if all_passed else 'FAILED (stays exploratory)'}`**.",
            "",
            "| Median E | σ | φ | Connected 90% Cov | Island 90% Cov | RMSE BYM2 | RMSE Raw SMR | Exc. Prec (≥0.8) | Pass? |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
        ]
        for c in cells:
            ep = f"{c['exceedance_precision_p80']:.4f}" if c["exceedance_precision_p80"] is not None else "n/a"
            lines.append(
                f"| {c['median_e']:.0f} | {c['sigma']:.2f} | {c['phi']:.2f} | "
                f"{c['coverage_connected_90']:.4f} | {c['coverage_islands_90']:.4f} | "
                f"{c['rmse_bym2']:.4f} | {c['rmse_raw_smr']:.4f} | {ep} | {'Yes' if c['passed'] else 'No'} |"
            )
        p = Path(out_md_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Multi-component BYM2 simulation calibration / 500-draw validation.")
    ap.add_argument("--validate-grid", action="store_true")
    ap.add_argument("--draws", type=int, default=30)
    args = ap.parse_args()
    if args.validate_grid:
        print(json.dumps(run_multicomponent_bym2_validation_grid(n_draws=args.draws), indent=2))
    else:
        print(json.dumps(run_multicomponent_bym2_calibration(n_draws=args.draws), indent=2))
