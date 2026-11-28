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
