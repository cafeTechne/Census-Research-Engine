# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 306: Layer B corpus domain-coverage & staleness alert checker.

Strictly isolated from census/ — scans the local SQLite FTS5 literature index
against required public-health & statistical-methods topic queries and flags
under-covered (< min_papers) or stale (low recent-year share) domains.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .local_index import LocalLiteratureIndex

DEFAULT_COVERAGE_TOPICS: List[str] = [
    "spatial BYM2 disease mapping",
    "ACS margins of error small area estimation",
    "environmental justice particulate mortality",
    "rural hospital closure healthcare access",
    "housing cost burden eviction health",
    "opioid overdose syndemic surveillance",
]


def check_corpus_coverage_alerts(
    topics: Optional[Sequence[str]] = None,
    *,
    db_path: Optional[str] = None,
    min_papers: int = 5,
    recent_cutoff_year: int = 2021,
    min_recent_share: float = 0.40,
    search_limit: int = 50,
) -> Dict[str, Any]:
    """Audit local Layer B corpus coverage across required topics and flag gaps."""
    topic_list = [str(t).strip() for t in (topics if topics is not None else DEFAULT_COVERAGE_TOPICS) if str(t).strip()]
    if not topic_list:
        raise ValueError("topics must contain at least one non-empty query")

    idx = LocalLiteratureIndex(db_path)
    rows: List[Dict[str, Any]] = []
    alerts: List[Dict[str, Any]] = []

    for topic in topic_list:
        hits = idx.search_fts(topic, limit=search_limit)
        n_hits = len(hits)
        n_recent = sum(1 for p in hits if (p.get("year") or 0) >= int(recent_cutoff_year))
        n_doi = sum(1 for p in hits if p.get("doi"))
        recent_share = (n_recent / n_hits) if n_hits > 0 else 0.0
        doi_share = (n_doi / n_hits) if n_hits > 0 else 0.0

        flags: List[str] = []
        if n_hits < int(min_papers):
            flags.append("under_covered")
        if n_hits > 0 and recent_share < float(min_recent_share):
            flags.append("stale")
        if n_hits == 0:
            flags.append("missing")

        row = {
            "topic": topic,
            "paper_hits": n_hits,
            "recent_hits": n_recent,
            "recent_share": round(recent_share, 3),
            "doi_share": round(doi_share, 3),
            "flags": flags,
            "status": "alert" if flags else "healthy",
        }
        rows.append(row)
        if flags:
            alerts.append(row)

    return {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "topics_checked": len(rows),
        "alert_count": len(alerts),
        "healthy_count": len(rows) - len(alerts),
        "thresholds": {
            "min_papers": int(min_papers),
            "recent_cutoff_year": int(recent_cutoff_year),
            "min_recent_share": float(min_recent_share),
        },
        "alerts": alerts,
        "coverage_table": rows,
    }
