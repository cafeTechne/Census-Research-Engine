#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Full-scale 50-state + DC engine stress test for multi-component BYM2 & confounding_screen.

100% offline using cached 2024 TIGER/Cartographic county boundaries (cb_2024_us_county_500k.zip),
cached 2024 ACS B17001 VRE (poverty + exact 65+ age share), and local CDC WONDER 2018-2022 county
exports (zero automated WONDER access; zero raw sub-national counts 1-9 emitted).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from census.boundaries import join_boundaries
from census.disease_mapping import disease_map
from census.disease_mapping_core import graph_components
from census.geo_crosswalk import harmonize_ct_county_counts
from census.replicate import fetch_vre
from census.standardize import confounding_adjustment_screen

AGE65_VARS = (
    "B17001_015", "B17001_016", "B17001_029", "B17001_030",
    "B17001_044", "B17001_045", "B17001_058", "B17001_059",
)
STRESS_CAUSES = ["all_causes", "heart_disease", "drug_overdose", "suicide", "stroke"]


def _load_national_covariates():
    pov = fetch_vre("B17001", 2024, "county")
    pov = pov[pov["GEOID"].str[:2].astype(int) <= 56].copy()  # 50 states + DC (exclude PR/territories)
    piv = pov.pivot_table(index="GEOID", columns="variable", values="estimate", aggfunc="first")
    tot = piv["B17001_001"].astype(float)
    below = piv["B17001_002"].astype(float)
    age65 = piv[list(AGE65_VARS)].astype(float).sum(axis=1)
    df = pd.DataFrame({
        "GEOID": piv.index.astype(str),
        "poverty_pct": 100.0 * below / tot,
        "pct_65_plus": 100.0 * age65 / tot,
        "acs_pop": tot,
    }).dropna().reset_index(drop=True)
    gdf = join_boundaries(df, "county", year=2024, geoid_col="GEOID").dropna(subset=["geometry"]).copy()
    gdf_proj = gdf.to_crs("EPSG:5070")
    area_km2 = np.maximum(gdf_proj.geometry.area.to_numpy(float) / 1e6, 0.1)
    gdf["log_pop_density"] = np.log(np.maximum(gdf["acs_pop"].to_numpy(float) / area_km2, 0.1))
    return gdf.reset_index(drop=True)


def _load_wonder_national(cause: str) -> pd.DataFrame:
    path = ROOT / f"external_data/wonder/ucd/2018-2022/county/{cause}.tsv"
    raw = pd.read_csv(path, sep="\t", dtype=str)
    raw = raw[raw["Notes"].isna() & raw["County Code"].notna()].copy()
    raw["GEOID"] = raw["County Code"].str.zfill(5)
    raw = raw[raw["GEOID"].str[:2].astype(int) <= 56].copy()
    raw["deaths"] = pd.to_numeric(raw["Deaths"], errors="coerce")
    raw["population"] = pd.to_numeric(raw["Population"], errors="coerce")
    raw = raw.dropna(subset=["deaths"])
    raw = raw[raw["deaths"] >= 10].reset_index(drop=True)
    # Harmonize CT legacy counties (09001-09015) to 2022+ planning regions (09110-09190)
    out = harmonize_ct_county_counts(
        raw[["GEOID", "deaths", "population"]],
        count_cols=["deaths", "population"],
        direction="legacy_to_planning",
        round_counts=True,
    )
    return out


def _queen_edges(gdf) -> List[Tuple[int, int]]:
    from libpysal.weights import Queen

    w = Queen.from_dataframe(gdf, use_index=False, silence_warnings=True)
    edges: List[Tuple[int, int]] = []
    for i, nbrs in w.neighbors.items():
        for j in nbrs:
            if i < j:
                edges.append((int(i), int(j)))
    return edges


def run_stress_test() -> Dict[str, Any]:
    t0 = time.perf_counter()
    gdf_cov = _load_national_covariates()
    t_load = round(time.perf_counter() - t0, 2)

    # 1. Confounding screen across 5 national causes (50 states + DC)
    conf_results: Dict[str, Any] = {}
    t_conf0 = time.perf_counter()
    cov_df = pd.DataFrame(gdf_cov[["GEOID", "poverty_pct", "pct_65_plus", "log_pop_density", "acs_pop"]])
    for cause in STRESS_CAUSES:
        wdf = _load_wonder_national(cause)
        m = wdf.merge(cov_df, on="GEOID", how="inner")
        # WONDER 2018-2022 marks CT legacy-county population "Not Applicable"; fall back to 5 * ACS pop
        m["population"] = np.where(m["population"] > 0, m["population"], 5.0 * m["acs_pop"])
        res = confounding_adjustment_screen(
            m,
            deaths_col="deaths",
            population_col="population",
            exposure_col="poverty_pct",
            confounders=["pct_65_plus", "log_pop_density"],
            exposure_scale=10.0,
        )
        conf_results[cause] = {
            "n_counties": res["n_obs"],
            "n_states": int(m["GEOID"].str[:2].nunique()),
            "crude_rr_10pp": res["crude"]["rr"],
            "adjusted_rr_10pp": res["adjusted"]["rr"],
            "adjusted_ci90": [res["adjusted"]["ci_lower"], res["adjusted"]["ci_upper"]],
            "cie_pct": res["cie_pct"],
            "sign_flipped": res["sign_flipped"],
        }
    t_conf = round(time.perf_counter() - t_conf0, 2)

    # 2. Full 50-state + DC multi-component BYM2 stress test on all_causes
    w_all = _load_wonder_national("all_causes")
    nat = gdf_cov.merge(w_all, on="GEOID", how="inner").reset_index(drop=True)
    nat["population"] = np.where(nat["population"] > 0, nat["population"], 5.0 * nat["acs_pop"])
    nat["state_fips"] = nat["GEOID"].str[:2]
    nat_rate = float(nat["deaths"].sum() / nat["population"].sum())
    nat["expected"] = nat["population"] * nat_rate

    t_graph0 = time.perf_counter()
    edges = _queen_edges(nat)
    comps = graph_components(len(nat), edges)
    comp_sizes = sorted([len(c) for c in comps], reverse=True)
    n_islands = sum(1 for sz in comp_sizes if sz == 1)
    t_graph = round(time.perf_counter() - t_graph0, 2)

    # Verify strict mode refuses disconnected national graph
    refused_disconnected = False
    try:
        disease_map(nat, "deaths", "expected", edges, method="B1", allow_disconnected=False)
    except ValueError:
        refused_disconnected = True

    # Fit multi-component BYM2 (B1 coarse-to-fine grid for fast national inference)
    t_b1_0 = time.perf_counter()
    res_b1 = disease_map(
        nat, "deaths", "expected", edges, threshold=1.2, method="B1",
        allow_disconnected=True, grid="coarse_to_fine",
    )
    t_b1 = round(time.perf_counter() - t_b1_0, 2)

    tab_b1 = res_b1["table"]
    rr_b1 = tab_b1["relative_risk"].to_numpy(float)
    lo_b1 = tab_b1["ci_lower"].to_numpy(float)
    hi_b1 = tab_b1["ci_upper"].to_numpy(float)
    pexc_b1 = tab_b1["p_exceed"].to_numpy(float)
    finite_ok = bool(
        np.isfinite(rr_b1).all()
        and np.isfinite(lo_b1).all()
        and np.isfinite(hi_b1).all()
        and np.isfinite(pexc_b1).all()
        and (lo_b1 <= rr_b1).all()
        and (rr_b1 <= hi_b1).all()
    )

    ak_mask = nat["state_fips"] == "02"
    hi_mask = nat["state_fips"] == "15"
    island_indices = {c[0] for c in comps if len(c) == 1}
    isl_mask = np.array([i in island_indices for i in range(len(nat))], dtype=bool)

    return {
        "ok": bool(finite_ok and refused_disconnected),
        "n_counties": int(len(nat)),
        "n_states_plus_dc": int(nat["state_fips"].nunique()),
        "n_edges": int(len(edges)),
        "n_components": int(len(comps)),
        "top_component_sizes": comp_sizes[:6],
        "n_islands": int(n_islands),
        "strict_mode_refused_disconnected": refused_disconnected,
        "bym2_b1": {
            "runtime_seconds": t_b1,
            "grid": res_b1["grid"],
            "grid_points_evaluated": res_b1["grid_points_evaluated"],
            "all_finite_and_ordered_ci": finite_ok,
            "sigma_hat": round(float(res_b1["sigma"]), 4),
            "phi_hat": round(float(res_b1["phi"]), 4),
            "rr_min_median_max": [
                round(float(np.min(rr_b1)), 4),
                round(float(np.median(rr_b1)), 4),
                round(float(np.max(rr_b1)), 4),
            ],
            "n_exceed_p80": int((pexc_b1 >= 0.8).sum()),
            "ak_counties_fitted": int(ak_mask.sum()),
            "hi_counties_fitted": int(hi_mask.sum()),
            "island_median_rr": round(float(np.median(rr_b1[isl_mask])), 4) if isl_mask.any() else None,
        },
        "confounding_screen_50state": conf_results,
        "timings_seconds": {
            "load_covariates_and_geometry": t_load,
            "confounding_screen_5_causes": t_conf,
            "queen_contiguity_graph": t_graph,
            "bym2_b1_national": t_b1,
        },
    }


if __name__ == "__main__":
    print(json.dumps(run_stress_test(), indent=2))
