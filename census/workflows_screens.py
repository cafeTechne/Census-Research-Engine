# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 213: MCP workflow wrappers for pro-social equity screens & unwired Layer A engines.

Exposes:
- ``list_equity_screens`` / ``run_equity_screen`` (unified dispatcher over ``census.screen_catalog``)
- ``spatial_spillover`` (SLX direct vs. neighbor spillover with auto TIGER Queen contiguity)
- ``spatial_accessibility`` (Luo-Qi E2SFCA / 2SFCA with auto TIGER centroid attachment)
- ``syndemic_screen`` (multi-outcome BY-FDR syndemic co-occurrence)
- ``ej_cumulative_burden`` (CalEnviroScreen-style multiplicative Exposure x Sensitivity index)
- ``poverty_severity_fgt`` (Foster-Greer-Thorbecke P0/P1/P2 with optional 80-rep SDR)
- ``real_income_gap`` (BEA-RPP purchasing-power inequality & hidden COL squeeze)
- ``stabilize_rates`` (Marshall 1991 Empirical-Bayes Poisson-Gamma / Beta-Binomial)
- ``hotspot_persistence`` (two-window persistent / emerging / improving hotspot classifier)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from . import screen_catalog


def _load_frame(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"input file not found: {path}")
    low = p.suffix.lower()
    if low == ".parquet":
        return pd.read_parquet(p)
    if low in (".tsv", ".txt"):
        return pd.read_csv(p, sep="\t", low_memory=False)
    return pd.read_csv(p, low_memory=False)


def _resolve_col(df: pd.DataFrame, col: str) -> str:
    if col in df.columns:
        return col
    cl = col.lower()
    for c in df.columns:
        if c.lower() == cl:
            return c
    raise ValueError(f"column {col!r} not found in frame (available: {list(df.columns)[:20]})")


def _sanitize_json(obj: Any) -> Any:
    """Recursively convert numpy scalars/arrays and DataFrames into strict JSON-safe Python objects."""
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, np.ndarray):
        return _sanitize_json(obj.tolist())
    if isinstance(obj, pd.DataFrame):
        return _sanitize_json(obj.to_dict(orient="records"))
    return obj


def _finalize_result(
    res: Dict[str, Any],
    *,
    output_path: Optional[str] = None,
    top_n: int = 10,
    default_validated: bool = False,
) -> Dict[str, Any]:
    out = dict(res)
    tbl = out.pop("table", None)
    if isinstance(tbl, pd.DataFrame):
        if output_path:
            op = Path(output_path)
            op.parent.mkdir(parents=True, exist_ok=True)
            if op.suffix.lower() == ".parquet":
                tbl.to_parquet(op, index=False)
            else:
                tbl.to_csv(op, index=False)
            out["output_path"] = str(op)
        out["table_rows"] = int(len(tbl))
        out["table_columns"] = list(tbl.columns)
        out["preview"] = tbl.head(max(1, int(top_n))).to_dict(orient="records")
    out.setdefault("validated", bool(default_validated))
    out.setdefault("note", "Exploratory Layer A small-area diagnostic.")
    return _sanitize_json(out)


def list_equity_screens(category: Optional[str] = None) -> Dict[str, Any]:
    """List available pro-social Layer A equity, access, environmental-justice, and epidemiology screens."""
    items = screen_catalog.list_prosocial_screens(category=category)
    cats = sorted({i["category"] for i in screen_catalog.list_prosocial_screens()})
    return {
        "ok": True,
        "count": len(items),
        "categories": cats,
        "screens": items,
        "validated": True,
        "note": "Catalog of registered Layer A screens callable via run_equity_screen.",
    }


def run_equity_screen(
    screen_name: str,
    input_path: str,
    params: Optional[Dict[str, Any]] = None,
    output_path: Optional[str] = None,
    top_n: int = 10,
) -> Dict[str, Any]:
    """Run any registered pro-social Layer A screen from ``census.screen_catalog`` on a CSV/Parquet frame."""
    fn = screen_catalog.get_prosocial_screen(screen_name)
    df = _load_frame(input_path)
    kwargs = dict(params or {})
    for id_key in ("geoid_col", "id_col"):
        if id_key in kwargs and isinstance(kwargs[id_key], str):
            kwargs[id_key] = _resolve_col(df, kwargs[id_key])
    res = fn(df, **kwargs)
    if not isinstance(res, dict):
        res = {"ok": True, "result": res}
    res["screen_name"] = screen_name
    return _finalize_result(res, output_path=output_path, top_n=top_n)


def spatial_spillover(
    input_path: str,
    outcome_col: str,
    exposure_col: str,
    edges_path: Optional[str] = None,
    covariates: Optional[List[str]] = None,
    geoid_col: str = "GEOID",
    year: int = 2022,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Decompose an area-level association into own-area direct vs. neighbor spatial spillover (SLX, HC3 SEs)."""
    from .spatial_spillover import spatial_spillover_decomposition

    df = _load_frame(input_path)
    gcol = _resolve_col(df, geoid_col)
    df[gcol] = df[gcol].astype(str)
    covs = list(covariates or [])
    need = [gcol, outcome_col, exposure_col, *covs]
    sub = df[need].copy()
    for c in [outcome_col, exposure_col, *covs]:
        sub[c] = pd.to_numeric(sub[c], errors="coerce")
    sub = sub.dropna().reset_index(drop=True)

    edges: List[Tuple[int, int]] = []
    if edges_path:
        edf = _load_frame(edges_path)
        if edf.shape[1] < 2:
            raise ValueError("edges_path must contain at least 2 columns of 0-based indices or GEOID pairs")
        c0, c1 = edf.columns[0], edf.columns[1]
        id_map = {g: i for i, g in enumerate(sub[gcol].tolist())}
        for a, b in zip(edf[c0], edf[c1]):
            sa, sb = str(a), str(b)
            if sa in id_map and sb in id_map:
                edges.append((id_map[sa], id_map[sb]))
            else:
                edges.append((int(a), int(b)))
    else:
        import geopandas as gpd
        from .boundaries import load_boundaries

        level = "tract" if (sub[gcol].str.len() >= 11).all() else "county"
        gdf = load_boundaries(level=level, year=year)[["GEOID", "geometry"]].copy()
        gdf["GEOID"] = gdf["GEOID"].astype(str)
        sub = sub[sub[gcol].isin(set(gdf["GEOID"]))].reset_index(drop=True)
        merged = gpd.GeoDataFrame(sub[[gcol]].merge(gdf, left_on=gcol, right_on="GEOID", how="left"), geometry="geometry")
        sindex = merged.sindex
        geoms = merged.geometry.to_list()
        for i, geom in enumerate(geoms):
            for j in sindex.intersection(geom.bounds):
                if j > i and geom.touches(geoms[j]):
                    edges.append((i, j))

    res = spatial_spillover_decomposition(
        sub, outcome_col, exposure_col, edges, covariates=covs, confidence_level=confidence_level
    )
    res["n_edges"] = len(edges)
    return _finalize_result(res)


def spatial_accessibility(
    demand_path: str,
    supply_path: Optional[str] = None,
    geoid_col: str = "GEOID",
    population_col: str = "population",
    supply_col: str = "providers",
    lat_col: str = "lat",
    lon_col: str = "lon",
    catchment_km: float = 50.0,
    gaussian_decay: bool = True,
    rate_multiplier: float = 10_000.0,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute Luo-Qi E2SFCA (Gaussian) or binary 2SFCA spatial accessibility scores per 10,000 residents."""
    from .spatial_access import two_step_floating_catchment

    dem = _load_frame(demand_path)
    gcol = _resolve_col(dem, geoid_col)
    dem[gcol] = dem[gcol].astype(str)
    sup = dem.copy() if supply_path is None else _load_frame(supply_path)

    if lat_col not in dem.columns or lon_col not in dem.columns:
        from .small_spatial import frame_coordinates
        coords = frame_coordinates(pd.DataFrame({"GEOID": dem[gcol].unique()}))[["GEOID", "lon", "lat"]]
        dem = dem.merge(coords, left_on=gcol, right_on="GEOID", how="inner")
        if supply_path is None:
            sup = dem.copy()
    if lat_col not in sup.columns or lon_col not in sup.columns:
        sgcol = _resolve_col(sup, geoid_col)
        sup[sgcol] = sup[sgcol].astype(str)
        from .small_spatial import frame_coordinates
        coords = frame_coordinates(pd.DataFrame({"GEOID": sup[sgcol].unique()}))[["GEOID", "lon", "lat"]]
        sup = sup.merge(coords, left_on=sgcol, right_on="GEOID", how="inner")

    res = two_step_floating_catchment(
        dem,
        sup,
        geoid_col=gcol,
        lat_col=lat_col,
        lon_col=lon_col,
        population_col=population_col,
        supply_col=supply_col,
        catchment_km=catchment_km,
        gaussian_decay=gaussian_decay,
        rate_multiplier=rate_multiplier,
    )
    return _finalize_result(res, output_path=output_path)


def syndemic_screen(
    input_path: str,
    outcome_cols: List[str],
    geoid_col: str = "GEOID",
    top_percentile: float = 75.0,
    alpha: float = 0.10,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Measure pairwise BY-FDR Spearman co-occurrence and flag multi-burden syndemic hotspot areas."""
    from .syndemic_screen import syndemic_cooccurrence_screen

    df = _load_frame(input_path)
    gcol = _resolve_col(df, geoid_col)
    res = syndemic_cooccurrence_screen(df, gcol, outcome_cols, top_percentile=top_percentile, alpha=alpha)
    return _finalize_result(res, output_path=output_path)


def ej_cumulative_burden(
    input_path: str,
    exposure_cols: List[str],
    sensitivity_cols: List[str],
    geoid_col: str = "GEOID",
    top_percentile_cutoff: float = 75.0,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute CalEnviroScreen-style multiplicative Exposure x Population-Sensitivity EJ burden index (0-100)."""
    from .cumulative_burden import ej_cumulative_burden_index

    df = _load_frame(input_path)
    gcol = _resolve_col(df, geoid_col)
    res = ej_cumulative_burden_index(
        df, gcol, exposure_cols, sensitivity_cols, top_percentile_cutoff=top_percentile_cutoff
    )
    return _finalize_result(res, output_path=output_path)


def poverty_severity_fgt(
    input_path: str,
    total_col: str,
    under_050_col: str,
    r050_099_col: str,
    geoid_col: str = "GEOID",
    confidence_level: float = 0.90,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute Foster-Greer-Thorbecke P0 (headcount), P1 (depth), P2 (severity), and deep-poverty share."""
    from .poverty_severity import fgt_poverty_severity

    df = _load_frame(input_path)
    gcol = _resolve_col(df, geoid_col)
    reps = None
    if all(f"{total_col}_rep{i}" in df.columns for i in range(1, 81)) and all(
        f"{under_050_col}_rep{i}" in df.columns for i in range(1, 81)
    ) and all(f"{r050_099_col}_rep{i}" in df.columns for i in range(1, 81)):
        reps = {
            total_col: df[[f"{total_col}_rep{i}" for i in range(1, 81)]].to_numpy(float),
            under_050_col: df[[f"{under_050_col}_rep{i}" for i in range(1, 81)]].to_numpy(float),
            r050_099_col: df[[f"{r050_099_col}_rep{i}" for i in range(1, 81)]].to_numpy(float),
        }
    res = fgt_poverty_severity(
        df, gcol, total_col, under_050_col, r050_099_col, replicates=reps, confidence_level=confidence_level
    )
    return _finalize_result(res, output_path=output_path)


def real_income_gap(
    input_path: str,
    income_col: str,
    rpp_col: str,
    population_col: str,
    id_col: str = "geoid",
    low_real_income_threshold: Optional[float] = None,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare nominal vs. BEA-RPP real household income inequality and flag hidden cost-of-living squeeze areas."""
    from .real_income_gap import real_purchasing_power_gap

    df = _load_frame(input_path)
    icol = _resolve_col(df, id_col)
    res = real_purchasing_power_gap(
        df,
        income_col,
        rpp_col,
        population_col,
        id_col=icol,
        low_real_income_threshold=low_real_income_threshold,
    )
    return _finalize_result(res, output_path=output_path)


def stabilize_rates(
    input_path: str,
    events_col: str,
    denominator_col: str,
    geoid_col: str = "GEOID",
    model: str = "poisson_gamma",
    rate_multiplier: float = 1_000.0,
    confidence_level: float = 0.90,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Stabilize noisy rare-event small-area rates via Marshall (1991) Empirical-Bayes Poisson-Gamma or Beta-Binomial."""
    from .rate_stabilizer import stabilize_rare_rates

    df = _load_frame(input_path)
    gcol = _resolve_col(df, geoid_col)
    res = stabilize_rare_rates(
        df,
        gcol,
        events_col,
        denominator_col,
        model=model,
        rate_multiplier=rate_multiplier,
        confidence_level=confidence_level,
    )
    return _finalize_result(res, output_path=output_path)


def hotspot_persistence(
    path_t0: str,
    path_t1: str,
    geoid_col: str = "GEOID",
    p_exceed_col: str = "p_exceed",
    rr_col: Optional[str] = "relative_risk",
    prob_cutoff: float = 0.80,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Classify areas into persistent_hotspot, emerging_hotspot, improving, or stable_low across two windows."""
    from .hotspot_persistence import classify_hotspot_persistence

    f0 = _load_frame(path_t0)
    f1 = _load_frame(path_t1)
    g0 = _resolve_col(f0, geoid_col)
    g1 = _resolve_col(f1, geoid_col)
    if g0 != geoid_col:
        f0 = f0.rename(columns={g0: geoid_col})
    if g1 != geoid_col:
        f1 = f1.rename(columns={g1: geoid_col})
    res = classify_hotspot_persistence(
        f0, f1, geoid_col=geoid_col, p_exceed_col=p_exceed_col, rr_col=rr_col, prob_cutoff=prob_cutoff
    )
    return _finalize_result(res, output_path=output_path)


def doubly_robust_did_workflow(
    input_path: str,
    outcome: str,
    treated: str,
    treatment_period: int,
    covariates: List[str],
    period: str = "Year",
    unit: str = "GEOID",
    cluster_col: Optional[str] = None,
    trim: float = 0.01,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Sant'Anna & Zhao (2020) Doubly-Robust 2-period DiD with baseline covariates and optional CR1 cluster SEs."""
    from .did import doubly_robust_did

    df = _load_frame(input_path)
    ucol = _resolve_col(df, unit)
    res = doubly_robust_did(
        df,
        outcome=outcome,
        treated=treated,
        treatment_period=treatment_period,
        covariates=covariates,
        period=period,
        unit=ucol,
        cluster_col=cluster_col,
        trim=trim,
        confidence_level=confidence_level,
    )
    return _finalize_result(res)


def aggregate_pums_areas(
    input_path: str,
    area_col: str,
    specs: List[Dict[str, Any]],
    weight_col: str = "PWGTP",
    rep_prefix: str = "PWGTP",
    n_reps: int = 80,
    output_format: str = "wide_screener",
    min_unweighted_count: int = 10,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Aggregate ACS PUMS microdata (total, share, mean, median, quantile) to areas with 80-rep SDR.

    ``output_format`` must be one of ``"long"``, ``"wide_screener"`` (default) or ``"replicate_dict"``
    (estimates table plus per-spec replicate estimates under ``replicates``); anything else raises ValueError.
    """
    from .pums_aggregate import aggregate_pums_to_areas

    if output_format not in ("long", "wide_screener", "replicate_dict"):
        raise ValueError(
            f"unsupported output_format {output_format!r}; use 'long', 'wide_screener', or 'replicate_dict'"
        )

    df = _load_frame(input_path)
    acol = _resolve_col(df, area_col)
    res_df = aggregate_pums_to_areas(
        df,
        acol,
        specs,
        weight_col=weight_col,
        rep_prefix=rep_prefix,
        n_reps=n_reps,
        output_format=output_format,
        min_unweighted_count=min_unweighted_count,
    )
    if output_format == "replicate_dict":
        res_df, rep_dict = res_df
        assert isinstance(res_df, pd.DataFrame)
        return _finalize_result(
            {
                "ok": True,
                "n_areas": int(len(res_df)),
                "table": res_df,
                "replicates": {k: np.asarray(v).tolist() for k, v in rep_dict.items()},
            },
            output_path=output_path,
        )
    assert isinstance(res_df, pd.DataFrame)
    return _finalize_result(
        {"ok": True, "n_areas": int(res_df[acol if acol in res_df.columns else "GEOID"].nunique()), "table": res_df},
        output_path=output_path,
    )


def fgt_pums_exact_workflow(
    input_path: str,
    area_col: str = "GEOID",
    povpip_col: str = "POVPIP",
    weight_col: str = "PWGTP",
    rep_prefix: str = "PWGTP",
    n_reps: int = 80,
    confidence_level: float = 0.90,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Exact continuous-POVPIP Foster-Greer-Thorbecke (P0, P1, P2) poverty severity with 80-rep SDR."""
    from .pums_aggregate import fgt_pums_exact

    df = _load_frame(input_path)
    acol = _resolve_col(df, area_col)
    res = fgt_pums_exact(
        df,
        acol,
        povpip_col=povpip_col,
        weight_col=weight_col,
        rep_prefix=rep_prefix,
        n_reps=n_reps,
        confidence_level=confidence_level,
    )
    return _finalize_result(res, output_path=output_path)
