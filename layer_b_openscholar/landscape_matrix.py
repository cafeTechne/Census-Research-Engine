# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 266: Layer B multi-query research landscape & evidence-density matrix (zero census imports).

Runs a batch of related domain research queries through Layer B's Hybrid RAG index and summarizes
paper hit counts, passage hit counts, DOI density, recent (2022+) share, and evidence-gap flags
to pinpoint under-researched sub-questions before designing a Layer A pre-registered study.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .rag import query_hybrid_rag


def build_landscape_matrix(
    queries: Sequence[str],
    *,
    db_path: Optional[str | Path] = None,
    passages_db_path: Optional[str | Path] = None,
    vector_db_path: Optional[str | Path] = None,
    top_k_papers: int = 8,
    top_k_passages: int = 3,
    vector_model: Optional[str] = None,
    recent_cutoff_year: int = 2022,
) -> Dict[str, Any]:
    """Evaluate a list of research queries and return a structured evidence-density landscape matrix."""
    cleaned = [str(q).strip() for q in queries if str(q).strip()]
    if not cleaned:
        raise ValueError("queries must contain at least one non-empty query string")

    rows: List[Dict[str, Any]] = []
    for q in cleaned:
        rag = query_hybrid_rag(
            q,
            db_path=db_path,
            passages_db_path=passages_db_path,
            vector_db_path=vector_db_path,
            top_k_papers=top_k_papers,
            top_k_passages=top_k_passages,
            vector_model=vector_model,
        )
        lit = [c for c in rag["citations"] if c["kind"] == "literature"]
        pas = [c for c in rag["citations"] if c["kind"] == "passage"]
        dois = [c["doi"] for c in lit if c.get("doi")]
        recent = [c for c in lit if isinstance(c.get("year"), int) and c["year"] >= int(recent_cutoff_year)]
        density = "sparse_gap" if len(lit) < 3 else ("moderate" if len(lit) < top_k_papers else "dense")
        rows.append({
            "query": q,
            "paper_hits": len(lit),
            "passage_hits": len(pas),
            "doi_count": len(dois),
            "recent_hits": len(recent),
            "recent_share_pct": round(100.0 * len(recent) / max(len(lit), 1), 1) if lit else 0.0,
            "evidence_density": density,
            "top_title": lit[0]["title"] if lit else None,
        })

    rows_sorted = sorted(rows, key=lambda r: (r["paper_hits"], r["recent_hits"]))
    sparse_queries = [r["query"] for r in rows_sorted if r["evidence_density"] == "sparse_gap"]

    return {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "n_queries": len(rows),
        "recent_cutoff_year": int(recent_cutoff_year),
        "n_sparse_gaps": len(sparse_queries),
        "sparse_gap_queries": sparse_queries,
        "rows": rows_sorted,
    }
