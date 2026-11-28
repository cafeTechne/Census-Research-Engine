# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 240: Layer B methodological-design & evidence-tension synthesizer (strictly zero census imports).

Classifies retrieved literature abstracts by study design (spatial/BYM2/SAE, causal/quasi-experimental,
microdata/individual-level, ecologic/area-level, review/meta-analysis) and detects directional or
methodological tensions (e.g., positive vs. null/negative findings across designs) to help researchers
spot confounding or ecologic-fallacy disagreements early.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Sequence

_DESIGN_PATTERNS = (
    ("spatial_sae", re.compile(r"\b(bym2?|icar|small[\s-]area|fay[\s-]herriot|spatial autocorrelation|moran|kriging|disease mapping)\b", re.I)),
    ("causal_quasi_exp", re.compile(r"\b(difference[\s-]in[\s-]differences|synthetic control|regression discontinuity|instrumental variable|propensity|marginal structural|target trial|causal)\b", re.I)),
    ("microdata_individual", re.compile(r"\b(microdata|pums|individual[\s-]level|cohort|longitudinal|survey respondents|multilevel)\b", re.I)),
    ("review_meta", re.compile(r"\b(meta[\s-]analysis|systematic review|scoping review|umbrella review)\b", re.I)),
    ("ecologic_area", re.compile(r"\b(county[\s-]level|tract[\s-]level|ecologic|ecological|aggregate|zip[\s-]code|census tract)\b", re.I)),
)

_POS_RE = re.compile(r"\b(higher|increased|elevated|positive association|positively associated|greater risk|excess mortality|worsened)\b", re.I)
_NEG_NULL_RE = re.compile(r"\b(no significant|null|no association|inversely associated|negative association|lower risk|attenuated|disappeared after adjusting|confounded)\b", re.I)


def synthesize_evidence_tensions(papers: Sequence[Dict[str, Any]], *, query: str = "") -> Dict[str, Any]:
    """Group candidate papers by methodological design and flag directional/design tensions."""
    design_counts: Counter[str] = Counter()
    direction_counts: Counter[str] = Counter()
    classified: List[Dict[str, Any]] = []

    for p in papers:
        blob = f"{p.get('title', '')}. {p.get('abstract', '')}"
        designs = [name for name, pat in _DESIGN_PATTERNS if pat.search(blob)] or ["unclassified"]
        primary = designs[0]
        design_counts[primary] += 1

        has_pos = bool(_POS_RE.search(blob))
        has_neg_null = bool(_NEG_NULL_RE.search(blob))
        if has_pos and has_neg_null:
            direction = "mixed_or_attenuated"
        elif has_pos:
            direction = "positive_or_elevated"
        elif has_neg_null:
            direction = "null_or_inverse"
        else:
            direction = "unspecified"
        direction_counts[direction] += 1

        classified.append({
            "paperId": p.get("paperId"),
            "title": str(p.get("title") or ""),
            "year": p.get("year"),
            "doi": p.get("doi"),
            "primary_design": primary,
            "all_designs": designs,
            "direction_signal": direction,
        })

    tensions: List[str] = []
    if direction_counts["positive_or_elevated"] > 0 and (
        direction_counts["null_or_inverse"] > 0 or direction_counts["mixed_or_attenuated"] > 0
    ):
        tensions.append(
            f"Directional tension detected: {direction_counts['positive_or_elevated']} paper(s) report elevated/positive "
            f"associations while {direction_counts['null_or_inverse'] + direction_counts['mixed_or_attenuated']} report "
            "null, inverse, or attenuated findings after adjustment."
        )
    if design_counts["ecologic_area"] > 0 and design_counts["microdata_individual"] > 0:
        tensions.append(
            "Cross-level design mix (both ecologic area-level and individual/microdata studies): check for ecologic fallacy "
            "or contextual confounding when comparing magnitudes."
        )

    return {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "query": query,
        "n_papers": len(classified),
        "design_breakdown": dict(design_counts),
        "direction_breakdown": dict(direction_counts),
        "tension_detected": len(tensions) > 0,
        "tensions": tensions,
        "papers": classified,
    }
