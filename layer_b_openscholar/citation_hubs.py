# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 229: Layer B citation-network hub & seminal-paper detector (strictly zero census imports)."""
from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from .local_index import resolve_index_path


def detect_citation_hubs(
    *,
    db_path: Optional[str | Path] = None,
    top_k_seminal: int = 10,
    top_k_rising: int = 10,
    recent_cutoff_year: int = 2023,
    domain_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """Identify foundational high-citation hubs and recent high-velocity rising papers in ``index.sqlite``."""
    lit_path = resolve_index_path(db_path)
    if not lit_path.exists():
        return {"ok": True, "status": "exploratory_hypothesis_seed", "paper_count": 0, "seminal": [], "rising": [], "by_source_top": []}

    with sqlite3.connect(lit_path) as conn:
        rows = conn.execute(
            "SELECT paper_id, title, year, venue, doi, citation_count, source FROM papers"
        ).fetchall()

    filtered = []
    df_low = (domain_filter or "").strip().lower()
    for pid, title, year, venue, doi, cites, source in rows:
        if df_low:
            blob = f"{title or ''} {source or ''} {venue or ''}".lower()
            if df_low not in blob:
                continue
        c = int(cites or 0)
        yr = int(year) if isinstance(year, int) else None
        filtered.append({
            "paperId": pid,
            "title": str(title or ""),
            "year": yr,
            "venue": str(venue or ""),
            "doi": str(doi or "") or None,
            "citationCount": c,
            "source": str(source or ""),
            "hub_score": round(math.log1p(c) * (1.15 if doi else 1.0), 4),
        })

    seminal = sorted(filtered, key=lambda r: (-r["citationCount"], -r["hub_score"], r["title"]))[: max(int(top_k_seminal), 1)]
    recent = [r for r in filtered if r["year"] is not None and r["year"] >= int(recent_cutoff_year)]
    rising = sorted(
        recent,
        key=lambda r: (-(r["citationCount"] / max(2027 - r["year"], 1)), -r["year"], r["title"]),
    )[: max(int(top_k_rising), 1)]

    by_topic: Dict[str, Dict[str, Any]] = {}
    for r in filtered:
        src = r["source"]
        topic = src.split(":")[1] if src.startswith("miner:") and len(src.split(":")) >= 2 else (src or "other")
        cur = by_topic.get(topic)
        if cur is None or r["citationCount"] > cur["citationCount"]:
            by_topic[topic] = {
                "topic": topic,
                "paperId": r["paperId"],
                "title": r["title"],
                "year": r["year"],
                "doi": r["doi"],
                "citationCount": r["citationCount"],
            }
    by_source_top = sorted(by_topic.values(), key=lambda x: -x["citationCount"])[:15]

    return {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "paper_count": len(filtered),
        "domain_filter": domain_filter,
        "recent_cutoff_year": int(recent_cutoff_year),
        "seminal": seminal,
        "rising": rising,
        "by_topic_top": by_source_top,
    }
