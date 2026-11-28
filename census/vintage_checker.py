# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 270: Spatial boundary-mismatch & vintage-alignment preflight checker.

Inspects two county/tract frames before merging (e.g., 2024 ACS + TIGER vs. 2018-2022 CDC WONDER)
and reports:
- Overlap rate and unmatched GEOIDs on left/right sides,
- Connecticut 2022+ planning-region (09110-09190) vs. legacy-county (09001-09015) mismatch with
  exact recommendation to call ``harmonize_ct_county_counts()``,
- Known historical US county FIPS transitions (Shannon SD 46113 -> Oglala Lakota 46102; Wade
  Hampton AK 02270 -> Kusilvak 02158; Valdez-Cordova AK 02261 -> Chugach 02063 / Copper River 02066;
  Bedford city VA 51515 -> Bedford County 51019).
"""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from .schema_validator import CT_LEGACY_FIPS, CT_PLANNING_FIPS

KNOWN_COUNTY_TRANSITIONS = {
    "46113": ("46102", "Shannon County, SD renamed Oglala Lakota County (2015)"),
    "02270": ("02158", "Wade Hampton Census Area, AK renamed Kusilvak Census Area (2015)"),
    "51515": ("51019", "Bedford city, VA absorbed into Bedford County (2013)"),
    "02261": ("02063/02066", "Valdez-Cordova Census Area, AK split into Chugach & Copper River (2019)"),
}


def check_vintage_alignment(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_geoid_col: str = "GEOID",
    right_geoid_col: str = "GEOID",
) -> Dict[str, Any]:
    """Preflight vintage-alignment audit between two GEOID-keyed area frames before merging."""
    l_ids = set(left[left_geoid_col].astype(str).str.strip())
    r_ids = set(right[right_geoid_col].astype(str).str.strip())
    overlap = l_ids & r_ids
    left_only = sorted(l_ids - r_ids)
    right_only = sorted(r_ids - l_ids)

    l5 = {g[:5] for g in l_ids}
    r5 = {g[:5] for g in r_ids}
    ct_mismatch = bool(
        (bool(l5 & CT_LEGACY_FIPS) and bool(r5 & CT_PLANNING_FIPS))
        or (bool(l5 & CT_PLANNING_FIPS) and bool(r5 & CT_LEGACY_FIPS))
    )

    known_hits: List[Dict[str, str]] = []
    unmatched_5 = {g[:5] for g in left_only + right_only}
    for old_fips, (new_fips, desc) in KNOWN_COUNTY_TRANSITIONS.items():
        if old_fips in unmatched_5:
            known_hits.append({"old_fips": old_fips, "new_fips": new_fips, "detail": desc})

    recommendations: List[str] = []
    if ct_mismatch:
        recommendations.append(
            "Connecticut vintage mismatch detected (legacy counties 09001-09015 vs. 2022+ planning regions 09110-09190): "
            "run census.harmonize_ct_county_counts() before merging."
        )
    if known_hits:
        recommendations.append(
            f"{len(known_hits)} historical county FIPS transition(s) detected in unmatched keys; harmonize or document."
        )

    union_n = max(len(l_ids | r_ids), 1)
    jaccard = round(len(overlap) / union_n, 4)
    return {
        "ok": True,
        "left_unique": len(l_ids),
        "right_unique": len(r_ids),
        "overlap_count": len(overlap),
        "jaccard_overlap": jaccard,
        "left_only_count": len(left_only),
        "right_only_count": len(right_only),
        "left_only_sample": left_only[:10],
        "right_only_sample": right_only[:10],
        "ct_vintage_mismatch": ct_mismatch,
        "known_historical_transitions": known_hits,
        "recommendations": recommendations,
    }
