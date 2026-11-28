# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 296: Deterministic topical evidence-brief batch generator for Layer B.

Strictly isolated from census/ — generates structured Markdown evidence briefs
with BibTeX appendices for a list of domain queries using Layer B Hybrid RAG.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .bibtex_export import export_papers_bibtex
from .rag import query_hybrid_rag


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")
    return slug[:60] or "topic"


def generate_topic_briefs(
    queries: Sequence[str],
    *,
    db_path: Optional[str] = None,
    passages_db_path: Optional[str] = None,
    vector_db_path: Optional[str] = None,
    top_k_papers: int = 8,
    top_k_passages: int = 4,
    out_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate deterministic Markdown + BibTeX evidence briefs for a batch of queries."""
    clean_queries = [str(q).strip() for q in queries if str(q).strip()]
    if not clean_queries:
        raise ValueError("queries must contain at least one non-empty query string")

    out_path = Path(out_dir) if out_dir else None
    if out_path is not None:
        out_path.mkdir(parents=True, exist_ok=True)

    briefs: List[Dict[str, Any]] = []
    for q in clean_queries:
        rag = query_hybrid_rag(
            q,
            db_path=db_path,
            passages_db_path=passages_db_path,
            vector_db_path=vector_db_path,
            top_k_papers=top_k_papers,
            top_k_passages=top_k_passages,
        )
        lit_papers = [c for c in (rag.get("citations") or []) if c.get("kind") == "literature"]
        bib = export_papers_bibtex(lit_papers)
        slug = _slugify(q)

        md_parts = [
            f"# Evidence Brief: {q}",
            "",
            f"- **Layer B Status:** `exploratory_hypothesis_seed` (not validated Layer A inference)",
            f"- **Backend:** `{rag.get('backend', 'hybrid_rag')}`",
            f"- **Retrieved Papers:** `{len(lit_papers)}` | **Passages:** `{rag.get('passage_hits', 0)}`",
            f"- **RAG SHA-256:** `{rag.get('rag_sha256', '')}`",
            "",
            rag.get("context_markdown", "").strip(),
            "",
            "## BibTeX Appendix",
            "```bibtex",
            bib["bibtex"].strip(),
            "```",
            "",
        ]
        markdown = "\n".join(md_parts)
        brief_sha = hashlib.sha256(markdown.encode("utf-8")).hexdigest()

        md_file: Optional[str] = None
        bib_file: Optional[str] = None
        if out_path is not None:
            mp = out_path / f"{slug}.md"
            bp = out_path / f"{slug}.bib"
            mp.write_text(markdown, encoding="utf-8")
            bp.write_text(bib["bibtex"], encoding="utf-8")
            md_file = str(mp)
            bib_file = str(bp)

        briefs.append(
            {
                "query": q,
                "slug": slug,
                "paper_count": len(lit_papers),
                "passage_count": int(rag.get("passage_hits", 0)),
                "bibtex_count": int(bib["count"]),
                "brief_sha256": brief_sha,
                "bibtex_sha256": bib["bibtex_sha256"],
                "markdown_path": md_file,
                "bibtex_path": bib_file,
            }
        )

    return {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "topic_count": len(briefs),
        "out_dir": str(out_path) if out_path else None,
        "briefs": briefs,
    }
