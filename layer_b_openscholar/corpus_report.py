# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 246: Layer B corpus health, vector parity & growth telemetry digest (zero census imports)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from .citation_hubs import detect_citation_hubs
from .daemon_ops import corpus_health_report
from .neural_bridge import neural_runtime_status


def build_corpus_digest(
    *,
    db_path: Optional[str | Path] = None,
    passages_db_path: Optional[str | Path] = None,
    vector_db_path: Optional[str | Path] = None,
    state_path: Optional[str | Path] = None,
    out_md_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Build a unified JSON + optional Markdown digest of Layer B's corpus, vectors, passages, and hubs."""
    health = corpus_health_report(db_path=db_path, passages_db_path=passages_db_path, state_path=state_path)
    neural = neural_runtime_status(vector_db_path=vector_db_path)
    hubs = detect_citation_hubs(db_path=db_path, top_k_seminal=5, top_k_rising=5)

    lit = health.get("literature_index") or {}
    pas = health.get("passage_index") or {}
    vmodels = (neural.get("vector_store") or {}).get("models") or {}
    paper_cnt = int(lit.get("paper_count") or 0)
    passage_cnt = int(pas.get("passage_count") or 0)
    neural_cnt = sum(v for k, v in vmodels.items() if not k.startswith("hash_projection_"))

    digest = {
        "ok": True,
        "status": "exploratory_hypothesis_seed",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "paper_count": paper_cnt,
        "doi_coverage_pct": lit.get("doi_coverage_pct"),
        "abstract_coverage_pct": lit.get("abstract_coverage_pct"),
        "recent_2020_plus_pct": lit.get("recent_2020_plus_pct"),
        "passage_count": passage_cnt,
        "passage_doc_count": int(pas.get("doc_count") or 0),
        "vector_models": vmodels,
        "neural_vector_count": int(neural_cnt),
        "miner_cycles_completed": health.get("miner_cycles_completed"),
        "top_seminal": hubs.get("seminal", [])[:5],
        "top_rising": hubs.get("rising", [])[:5],
    }

    if out_md_path is not None:
        lines = [
            "# Layer B Corpus Health & Growth Digest",
            "",
            f"- **Timestamp (UTC):** `{digest['timestamp_utc']}`",
            f"- **Papers:** `{paper_cnt}` (`{digest['doi_coverage_pct']}%` DOI, `{digest['abstract_coverage_pct']}%` abstract, `{digest['recent_2020_plus_pct']}%` 2020+)",
            f"- **Full-Text Passages:** `{passage_cnt}` across `{digest['passage_doc_count']}` docs",
            f"- **Vector Models:** `{vmodels}` (`{neural_cnt}` dense neural vectors)",
            f"- **Miner Cycles Completed:** `{digest['miner_cycles_completed']}`",
            "",
            "## Top 5 Rising Recent Papers",
        ]
        for r in digest["top_rising"]:
            lines.append(f"- {r['title']} ({r.get('year') or 'n.d.'}) — cites: `{r['citationCount']}`" + (f", DOI:`{r['doi']}`" if r.get("doi") else ""))
        p = Path(out_md_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return digest
