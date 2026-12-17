# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 215: Unified 80-replicate ACS PUMS-to-Area SDR aggregator & exact microdata FGT severity.

Eliminates manual ``np.bincount`` boilerplate when feeding ACS PUMS person/household microdata
(1M+ rows with ``PWGTP`` + ``PWGTP1..PWGTP80``) into area-level Layer A equity screens, FGT poverty
severity, or ``aggregate_then_derive``.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd
from scipy import stats

from .variance import REPLICATE_COUNT, REPLICATE_FACTOR, Z90

_VALID_SPEC_KEYS = frozenset({"name", "kind", "mask", "den_mask", "value_col", "q"})


def load_pums_person_housing(
    person_zip: Union[str, Path],
    housing_zip: Union[str, Path],
    *,
    person_cols: Sequence[str] = ("SERIALNO", "STATE", "PUMA", "AGEP", "PWGTP"),
    housing_cols: Sequence[str] = ("SERIALNO", "TYPEHUGQ", "NP", "TEN", "YRBLT", "VEH", "HINCP"),
    include_person_replicates: bool = False,
    occupied_only: bool = True,
) -> pd.DataFrame:
    """Load and join ACS PUMS person + housing ZIP archives with 2022->2023 schema normalization.

    Automatically maps legacy ``ST -> STATE`` and ``PUMA20 -> PUMA`` columns, drops ``-9``
    non-2020-PUMA sentinel rows, optionally filters occupied housing units
    (``TYPEHUGQ == 1`` and ``NP >= 1``), and builds a zero-padded 7-digit ``geoid``.
    """
    with zipfile.ZipFile(housing_zip) as zh:
        h_name = [n for n in zh.namelist() if n.endswith(".csv")][0]
        h_avail = set(pd.read_csv(zh.open(h_name), nrows=0).columns.tolist())
        h_use = [c for c in dict.fromkeys(list(housing_cols) + ["SERIALNO", "TYPEHUGQ", "NP"]) if c in h_avail]
        h = pd.read_csv(zh.open(h_name), usecols=h_use, low_memory=False)
    if occupied_only and "TYPEHUGQ" in h.columns and "NP" in h.columns:
        h = h[(h["TYPEHUGQ"] == 1) & (h["NP"] >= 1)].copy()

    with zipfile.ZipFile(person_zip) as zp:
        p_name = [n for n in zp.namelist() if n.endswith(".csv")][0]
        p_avail = set(pd.read_csv(zp.open(p_name), nrows=0).columns.tolist())
        st_col = "STATE" if "STATE" in p_avail else "ST"
        puma_col = "PUMA20" if "PUMA20" in p_avail else "PUMA"
        base_p: List[str] = []
        for c in person_cols:
            if c == "STATE":
                base_p.append(st_col)
            elif c == "PUMA":
                base_p.append(puma_col)
            elif c in p_avail:
                base_p.append(c)
        if include_person_replicates:
            base_p.extend([f"PWGTP{i}" for i in range(1, REPLICATE_COUNT + 1) if f"PWGTP{i}" in p_avail])
        p_use = [c for c in dict.fromkeys(["SERIALNO", st_col, puma_col] + base_p) if c in p_avail]
        p = pd.read_csv(zp.open(p_name), usecols=p_use, low_memory=False)

    if st_col != "STATE":
        p = p.rename(columns={st_col: "STATE"})
    if puma_col != "PUMA":
        p = p.rename(columns={puma_col: "PUMA"})
    p = p[pd.to_numeric(p["PUMA"], errors="coerce") != -9].copy()

    h_extra = [c for c in h.columns if c == "SERIALNO" or c not in p.columns]
    merged = p.merge(h[h_extra], on="SERIALNO", how="inner")
    merged["geoid"] = (
        merged["STATE"].astype(int).astype(str).str.zfill(2)
        + merged["PUMA"].astype(int).astype(str).str.zfill(5)
    )
    return merged


def _to_bool_mask(df: pd.DataFrame, mask: Any) -> np.ndarray:
    if mask is None:
        return np.ones(len(df), dtype=bool)
    if callable(mask):
        return np.asarray(mask(df), dtype=bool)
    if isinstance(mask, str):
        return df.eval(mask).to_numpy(dtype=bool)
    return np.asarray(mask, dtype=bool)


def aggregate_pums_to_areas(
    df: pd.DataFrame,
    area_col: str,
    specs: Sequence[Dict[str, Any]],
    *,
    weight_col: str = "PWGTP",
    rep_prefix: str = "PWGTP",
    n_reps: int = REPLICATE_COUNT,
    output_format: str = "wide_screener",
    min_unweighted_count: int = 10,
) -> Union[pd.DataFrame, Tuple[pd.DataFrame, Dict[str, np.ndarray]]]:
    """Vectorized PUMS-to-area aggregator with exact 80-replicate ACS SDR weights.

    Each item in ``specs`` is a dict with:
    - ``name`` (str): output column/variable name.
    - ``kind`` (str): ``'total'``, ``'share'``, or ``'mean'``.
    - ``mask`` (optional): boolean array, callable ``f(df)``, or pandas eval string for numerator/subset.
    - ``den_mask`` (optional, for ``'share'``): denominator universe mask (defaults to all rows).
    - ``value_col`` (required for ``'mean'``): numeric column to average over ``mask``.

    ``output_format``:
    - ``'wide_screener'``: returns a DataFrame with ``[area_col, name, name_rep1..name_rep80, ...]``.
    - ``'replicate_dict'``: returns ``(estimates_df, {name: np.ndarray(n_areas, n_reps)})``.
    - ``'long'``: returns ``[GEOID, variable, estimate, moe, rep_1..rep_80]``.
    """
    if output_format not in ("wide_screener", "replicate_dict", "long"):
        raise ValueError("output_format must be 'wide_screener', 'replicate_dict', or 'long'")
    if area_col not in df.columns or weight_col not in df.columns:
        raise ValueError(f"missing required area_col={area_col!r} or weight_col={weight_col!r}")
    if not specs:
        raise ValueError("specs must be a non-empty sequence of aggregation specifications")

    areas = sorted(df[area_col].astype(str).unique())
    idx_map = {a: i for i, a in enumerate(areas)}
    codes = df[area_col].astype(str).map(idx_map).to_numpy(dtype=np.int64)
    n_areas = len(areas)

    w0 = pd.to_numeric(df[weight_col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    rep_cols = [f"{rep_prefix}{i}" for i in range(1, int(n_reps) + 1)]
    has_reps = all(c in df.columns for c in rep_cols)
    Wrep = (
        df[rep_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0).to_numpy(dtype=float)
        if has_reps
        else None
    )

    est_data: Dict[str, Any] = {area_col: areas}
    rep_dict: Dict[str, np.ndarray] = {}

    for spec in specs:
        unknown_keys = set(spec.keys()) - _VALID_SPEC_KEYS
        if unknown_keys:
            raise ValueError(
                f"unknown spec key(s) {sorted(unknown_keys)} in spec {spec.get('name')!r}; "
                f"allowed keys are {sorted(_VALID_SPEC_KEYS)}"
            )
        name = str(spec["name"])
        kind = str(spec.get("kind", "total")).lower()
        num_m = _to_bool_mask(df, spec.get("mask"))
        unw_n = np.bincount(codes, weights=num_m.astype(float), minlength=n_areas)

        if kind == "total":
            val = np.bincount(codes, weights=w0 * num_m, minlength=n_areas)
            if min_unweighted_count > 0:
                # Privacy guard: suppress raw small cells 1..(min_unweighted_count - 1)
                small = (unw_n > 0) & (unw_n < min_unweighted_count)
                val = np.where(small, np.nan, val)
            est_data[name] = val
            if Wrep is not None:
                arr = np.zeros((n_areas, int(n_reps)), dtype=float)
                for r in range(int(n_reps)):
                    rv = np.bincount(codes, weights=Wrep[:, r] * num_m, minlength=n_areas)
                    arr[:, r] = np.where(small, np.nan, rv) if min_unweighted_count > 0 else rv
                rep_dict[name] = arr

        elif kind == "share":
            den_m = _to_bool_mask(df, spec.get("den_mask"))
            num0 = np.bincount(codes, weights=w0 * (num_m & den_m), minlength=n_areas)
            den0 = np.bincount(codes, weights=w0 * den_m, minlength=n_areas)
            val = np.where(den0 > 0, num0 / np.where(den0 > 0, den0, 1.0), np.nan)
            est_data[name] = val
            if Wrep is not None:
                arr = np.zeros((n_areas, int(n_reps)), dtype=float)
                nm = (num_m & den_m).astype(float)
                dm = den_m.astype(float)
                for r in range(int(n_reps)):
                    wr = Wrep[:, r]
                    nr = np.bincount(codes, weights=wr * nm, minlength=n_areas)
                    dr = np.bincount(codes, weights=wr * dm, minlength=n_areas)
                    arr[:, r] = np.where(dr > 0, nr / np.where(dr > 0, dr, 1.0), np.nan)
                rep_dict[name] = arr

        elif kind == "mean":
            vcol = str(spec["value_col"])
            v = pd.to_numeric(df[vcol], errors="coerce").to_numpy(dtype=float)
            ok = num_m & np.isfinite(v)
            v_clean = np.where(ok, v, 0.0)
            num0 = np.bincount(codes, weights=w0 * v_clean, minlength=n_areas)
            den0 = np.bincount(codes, weights=w0 * ok, minlength=n_areas)
            val = np.where(den0 > 0, num0 / np.where(den0 > 0, den0, 1.0), np.nan)
            est_data[name] = val
            if Wrep is not None:
                arr = np.zeros((n_areas, int(n_reps)), dtype=float)
                ok_f = ok.astype(float)
                for r in range(int(n_reps)):
                    wr = Wrep[:, r]
                    nr = np.bincount(codes, weights=wr * v_clean, minlength=n_areas)
                    dr = np.bincount(codes, weights=wr * ok_f, minlength=n_areas)
                    arr[:, r] = np.where(dr > 0, nr / np.where(dr > 0, dr, 1.0), np.nan)
                rep_dict[name] = arr
        elif kind in ("quantile", "median"):
            vcol = str(spec["value_col"])
            q = 0.5 if kind == "median" else float(spec.get("q", 0.5))
            if not (0.0 <= q <= 1.0):
                raise ValueError(f"quantile q must be in [0, 1], got {q}")
            v = pd.to_numeric(df[vcol], errors="coerce").to_numpy(dtype=float)
            ok = num_m & np.isfinite(v)
            val = np.full(n_areas, np.nan, dtype=float)
            arr = np.full((n_areas, int(n_reps)), np.nan, dtype=float) if Wrep is not None else None
            for i in range(n_areas):
                m_i = ok & (codes == i)
                if not np.any(m_i):
                    continue
                vi = v[m_i]
                wi0 = w0[m_i]
                order = np.argsort(vi, kind="mergesort")
                vs = vi[order]
                ws0 = np.maximum(wi0[order], 0.0)
                tot0 = float(ws0.sum())
                if tot0 > 0:
                    val[i] = float(np.interp(q, np.cumsum(ws0) / tot0, vs))
                if Wrep is not None and arr is not None:
                    W_sub = np.maximum(Wrep[m_i][order], 0.0)
                    csum = np.cumsum(W_sub, axis=0)
                    tots = csum[-1, :]
                    for r in range(int(n_reps)):
                        if tots[r] > 0:
                            arr[i, r] = float(np.interp(q, csum[:, r] / tots[r], vs))
            est_data[name] = val
            if arr is not None:
                rep_dict[name] = arr
        else:
            raise ValueError(
                f"unsupported spec kind {kind!r}; use 'total', 'share', 'mean', 'median', or 'quantile'"
            )

    est_df = pd.DataFrame(est_data)
    if output_format == "replicate_dict":
        return est_df, rep_dict

    if output_format == "wide_screener":
        extra: Dict[str, Any] = {}
        for name, arr in rep_dict.items():
            for r in range(arr.shape[1]):
                extra[f"{name}_rep{r + 1}"] = arr[:, r]
        return pd.concat([est_df, pd.DataFrame(extra)], axis=1) if extra else est_df

    # output_format == "long"
    rows: List[pd.DataFrame] = []
    for spec in specs:
        name = str(spec["name"])
        est = est_df[name].to_numpy(dtype=float)
        block: Dict[str, Any] = {"GEOID": areas, "variable": name, "estimate": est}
        if name in rep_dict:
            arr = rep_dict[name]
            with np.errstate(invalid="ignore"):
                se = np.sqrt(REPLICATE_FACTOR * np.sum((arr - est[:, None]) ** 2, axis=1))
            block["moe"] = Z90 * se
            for r in range(arr.shape[1]):
                block[f"rep_{r + 1}"] = arr[:, r]
        else:
            block["moe"] = np.full(n_areas, np.nan, dtype=float)
        rows.append(pd.DataFrame(block))
    return pd.concat(rows, ignore_index=True)


def fgt_pums_exact(
    df: pd.DataFrame,
    area_col: str,
    *,
    povpip_col: str = "POVPIP",
    weight_col: str = "PWGTP",
    rep_prefix: str = "PWGTP",
    n_reps: int = REPLICATE_COUNT,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Exact continuous-POVPIP Foster-Greer-Thorbecke (P0, P1, P2) with 80-replicate ACS SDR.

    Eliminates the -5.6% P1 / -20.0% P2 downward midpoint compression identified in REP-162 when
    exact PUMS ``POVPIP`` microdata are available.
    """
    if area_col not in df.columns or povpip_col not in df.columns or weight_col not in df.columns:
        raise ValueError(f"missing required column(s) among {area_col!r}, {povpip_col!r}, {weight_col!r}")

    pov = pd.to_numeric(df[povpip_col], errors="coerce")
    sub = df.loc[pov.notna()].copy()
    if sub.empty:
        raise ValueError("no valid rows with finite POVPIP")
    pov_v = pov.loc[sub.index].to_numpy(dtype=float)
    sub["_fgt_p0"] = (pov_v < 100.0).astype(float)
    gap = np.where(pov_v < 100.0, np.clip(1.0 - pov_v / 100.0, 0.0, 1.0), 0.0)
    sub["_fgt_p1"] = gap
    sub["_fgt_p2"] = gap ** 2
    sub["_fgt_u50"] = (pov_v < 50.0).astype(float)

    specs = [
        {"name": "fgt_p0_headcount", "kind": "mean", "value_col": "_fgt_p0"},
        {"name": "fgt_p1_depth", "kind": "mean", "value_col": "_fgt_p1"},
        {"name": "fgt_p2_severity", "kind": "mean", "value_col": "_fgt_p2"},
        {"name": "deep_poverty_share", "kind": "share", "mask": pov_v < 50.0, "den_mask": pov_v < 100.0},
    ]
    est_df, reps = aggregate_pums_to_areas(
        sub,
        area_col,
        specs,
        weight_col=weight_col,
        rep_prefix=rep_prefix,
        n_reps=n_reps,
        output_format="replicate_dict",
        min_unweighted_count=0,
    )
    zcrit = float(stats.norm.ppf(0.5 + float(confidence_level) / 2.0))
    se_basis = "acs_sdr_80_replicates" if reps else "point_only"
    out = pd.DataFrame({
        area_col: est_df[area_col].astype(str),
        "fgt_p0_headcount": np.round(est_df["fgt_p0_headcount"].to_numpy(float), 5),
        "fgt_p1_depth": np.round(est_df["fgt_p1_depth"].to_numpy(float), 5),
        "fgt_p2_severity": np.round(est_df["fgt_p2_severity"].to_numpy(float), 5),
        "deep_poverty_share": np.round(np.nan_to_num(est_df["deep_poverty_share"].to_numpy(float), nan=0.0), 5),
    })
    if reps:
        for col, short in (("fgt_p0_headcount", "fgt_p0"), ("fgt_p1_depth", "fgt_p1"), ("fgt_p2_severity", "fgt_p2")):
            est = est_df[col].to_numpy(float)
            se = np.sqrt(REPLICATE_FACTOR * np.sum((reps[col] - est[:, None]) ** 2, axis=1))
            out[f"{short}_se"] = np.round(se, 5)
            if short == "fgt_p2":
                out["fgt_p2_ci_lower"] = np.round(np.clip(est - zcrit * se, 0.0, 1.0), 5)
                out["fgt_p2_ci_upper"] = np.round(np.clip(est + zcrit * se, 0.0, 1.0), 5)

    return {
        "ok": True,
        "n_areas": int(len(out)),
        "se_basis": se_basis,
        "mean_p0_headcount": round(float(est_df["fgt_p0_headcount"].mean()), 5),
        "mean_p1_depth": round(float(est_df["fgt_p1_depth"].mean()), 5),
        "mean_p2_severity": round(float(est_df["fgt_p2_severity"].mean()), 5),
        "mean_deep_poverty_share": round(float(np.nanmean(est_df["deep_poverty_share"])), 5),
        "table": out,
        "validated": False,
        "note": (
            "Exact continuous-POVPIP Foster-Greer-Thorbecke poverty indices (P0/P1/P2) with 80-replicate ACS SDR; "
            "avoids 2-bracket C17002 midpoint compression."
        ),
    }
