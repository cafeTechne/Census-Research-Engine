# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 227: Pre-flight ACS/WONDER frame schema & codebook validator.

Catches common silent data-engineering bugs before statistical modeling:
- Unpadded or malformed FIPS / GEOID strings (e.g. 4-digit county FIPS missing leading '0'),
- Connecticut 2022+ planning-region (09110-09190) vs. legacy-county (09001-09015) coding mismatches,
- Uncleaned Census Bureau sentinel values (-666666666, -999999999, -888888888, -222222222, -333333333),
- Negative standard errors / margins of error or zero/negative population denominators,
- Duplicate GEOID keys within a cross-sectional frame.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

CENSUS_SENTINEL_VALUES = (-999999999, -888888888, -666666666, -555555555, -333333333, -222222222)
CT_LEGACY_FIPS = {"09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015"}
CT_PLANNING_FIPS = {"09110", "09120", "09130", "09140", "09150", "09160", "09170", "09180", "09190"}


def validate_analysis_frame(
    frame: pd.DataFrame,
    *,
    geoid_col: str = "GEOID",
    expected_geoid_len: Optional[int] = 5,
    se_cols: Sequence[str] = (),
    population_col: Optional[str] = None,
    allow_duplicate_geoids: bool = False,
) -> Dict[str, Any]:
    """Run pre-flight structural and statistical hygiene checks on an ACS/WONDER analysis frame."""
    errors: List[str] = []
    warnings: List[str] = []

    if frame is None or len(frame) == 0:
        return {"ok": False, "errors": ["frame is empty"], "warnings": [], "n_rows": 0}

    # 1. GEOID checks
    ct_coding = "none"
    if geoid_col not in frame.columns:
        errors.append(f"missing required geoid column {geoid_col!r}")
    else:
        raw_g = frame[geoid_col].astype(str).str.strip()
        if raw_g.isna().any() or (raw_g == "").any() or (raw_g == "nan").any():
            errors.append(f"{geoid_col} contains missing or empty values")
        if expected_geoid_len is not None:
            bad_len = raw_g[raw_g.str.len() != int(expected_geoid_len)]
            if len(bad_len) > 0:
                errors.append(
                    f"{len(bad_len)} rows have {geoid_col} length != {expected_geoid_len} "
                    f"(likely missing leading zero; sample: {bad_len.head(3).tolist()})"
                )
        if not allow_duplicate_geoids:
            n_dup = int(raw_g.duplicated().sum())
            if n_dup > 0:
                errors.append(f"{n_dup} duplicate {geoid_col} rows in cross-sectional frame")
        g5 = raw_g.str[:5]
        has_ct_leg = bool(g5.isin(CT_LEGACY_FIPS).any())
        has_ct_plan = bool(g5.isin(CT_PLANNING_FIPS).any())
        if has_ct_leg and has_ct_plan:
            ct_coding = "mixed_legacy_and_planning"
            errors.append("Connecticut mixes legacy counties (09001-09015) and 2022+ planning regions (09110-09190)")
        elif has_ct_leg:
            ct_coding = "legacy_counties"
            warnings.append("Connecticut uses pre-2022 legacy county FIPS (09001-09015); harmonize before joining 2022+ ACS/TIGER.")
        elif has_ct_plan:
            ct_coding = "planning_regions"

    # 2. Census sentinel scan across numeric columns
    sentinel_hits: Dict[str, int] = {}
    for col in frame.columns:
        if col == geoid_col:
            continue
        vals = pd.to_numeric(frame[col], errors="coerce")
        hit_cnt = int(vals.isin(CENSUS_SENTINEL_VALUES).sum())
        if hit_cnt > 0:
            sentinel_hits[str(col)] = hit_cnt
    if sentinel_hits:
        errors.append(f"uncleaned Census sentinel values detected in columns: {sentinel_hits}")

    # 3. Standard-error / MOE non-negativity
    for sc in se_cols:
        if sc not in frame.columns:
            errors.append(f"declared SE/MOE column {sc!r} not found")
            continue
        sv = pd.to_numeric(frame[sc], errors="coerce")
        neg = int((sv < 0).sum())
        if neg > 0:
            errors.append(f"SE/MOE column {sc!r} has {neg} negative value(s)")

    # 4. Population denominator positivity
    if population_col:
        if population_col not in frame.columns:
            errors.append(f"population column {population_col!r} not found")
        else:
            pv = pd.to_numeric(frame[population_col], errors="coerce")
            nonpos = int((pv <= 0).sum())
            if nonpos > 0:
                errors.append(f"population column {population_col!r} has {nonpos} zero or negative value(s)")

    return {
        "ok": len(errors) == 0,
        "n_rows": int(len(frame)),
        "ct_coding": ct_coding,
        "sentinel_hits": sentinel_hits,
        "errors": errors,
        "warnings": warnings,
    }


def clean_chr_frame(
    frame: pd.DataFrame,
    *,
    fips_col: str = "5-digit FIPS Code",
    county_code_col: str = "County FIPS Code",
    out_geoid_col: str = "GEOID",
    drop_state_totals: bool = True,
    drop_legacy_ct: bool = True,
) -> pd.DataFrame:
    """Clean an official County Health Rankings (CHR) county CSV frame.

    Adds zero-padded 5-digit ``out_geoid_col``, optionally removes US/state aggregate rows
    (``County FIPS Code == 0``), and drops legacy Connecticut counties (``09001-09015``)
    whenever 2022+ Connecticut Planning Regions (``09110-09190``) are also present (fixing
    the mixed-CT double-counting discovered in official CHR 2025).
    """
    out = frame.copy()
    if fips_col in out.columns:
        geoid = out[fips_col].astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(5)
    elif out_geoid_col in out.columns:
        geoid = out[out_geoid_col].astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(5)
    else:
        raise ValueError(f"missing FIPS column {fips_col!r} (and fallback {out_geoid_col!r})")
    out[out_geoid_col] = geoid

    mask = pd.Series(True, index=out.index)
    if drop_state_totals:
        if county_code_col in out.columns:
            mask &= pd.to_numeric(out[county_code_col], errors="coerce").fillna(-1).astype(int) != 0
        else:
            mask &= out[out_geoid_col].str[2:] != "000"
    if drop_legacy_ct and bool(out.loc[mask, out_geoid_col].isin(CT_PLANNING_FIPS).any()):
        mask &= ~out[out_geoid_col].isin(CT_LEGACY_FIPS)
    return out.loc[mask].reset_index(drop=True)
