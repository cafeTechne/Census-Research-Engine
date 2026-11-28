# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 286: Deterministic BibTeX and CSL-JSON bibliography exporter for Layer B.

Strictly isolated from census/ — formats Layer B Hybrid RAG or citation-hub
paper lists into clean, LaTeX-escaped BibTeX and CSL-JSON with DOI
normalization, deduplication, and SHA-256 reproducibility hashes.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Sequence

from .maintenance import normalize_doi

_STOPWORDS = {"a", "an", "the", "of", "in", "on", "for", "and", "or", "to", "with", "by", "from"}


def _escape_bibtex(text: str) -> str:
    s = str(text or "").strip()
    for ch, repl in (("\\", r"\textbackslash "), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_")):
        s = s.replace(ch, repl)
    return re.sub(r"\s+", " ", s)


def _extract_authors(paper: Dict[str, Any]) -> List[str]:
    raw = paper.get("authors")
    if isinstance(raw, list):
        out = []
        for item in raw:
            if isinstance(item, dict):
                name = str(item.get("name") or "").strip()
            else:
                name = str(item or "").strip()
            if name:
                out.append(name)
        return out
    if isinstance(raw, str) and raw.strip():
        return [a.strip() for a in re.split(r";|\band\b", raw) if a.strip()]
    return []


def _cite_key(paper: Dict[str, Any], used: set[str]) -> str:
    authors = _extract_authors(paper)
    if authors:
        first = authors[0]
        parts = [p for p in re.split(r"[\s,]+", first) if p]
        last = parts[0] if "," in first else (parts[-1] if parts else "anon")
    else:
        last = "anon"
    last_slug = re.sub(r"[^a-z0-9]", "", last.lower()) or "anon"
    year = str(paper.get("year") or "nd")
    year_slug = re.sub(r"[^0-9]", "", year)[:4] or "nd"
    words = re.findall(r"[a-z0-9]+", str(paper.get("title") or "").lower())
    title_word = next((w for w in words if w not in _STOPWORDS and len(w) >= 3), "paper")
    base = f"{last_slug}{year_slug}{title_word}"
    key = base
    suffix = 2
    while key in used:
        key = f"{base}_{suffix}"
        suffix += 1
    used.add(key)
    return key


def _dedupe_papers(papers: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen_doi: set[str] = set()
    seen_title: set[str] = set()
    out: List[Dict[str, Any]] = []
    for p in papers:
        if not isinstance(p, dict):
            continue
        doi = normalize_doi(p.get("doi"))
        title_norm = re.sub(r"[^a-z0-9]+", " ", str(p.get("title") or "").lower()).strip()
        if doi and doi in seen_doi:
            continue
        if title_norm and title_norm in seen_title:
            continue
        if doi:
            seen_doi.add(doi)
        if title_norm:
            seen_title.add(title_norm)
        out.append(p)
    return out


def export_papers_bibtex(papers: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Export a list of Layer B paper dicts to deterministic BibTeX with SHA-256 hash."""
    deduped = _dedupe_papers(papers)
    used_keys: set[str] = set()
    entries: List[str] = []
    keys: List[str] = []

    for p in deduped:
        key = _cite_key(p, used_keys)
        keys.append(key)
        authors = _extract_authors(p)
        doi = normalize_doi(p.get("doi"))
        lines = [f"@article{{{key},"]
        lines.append(f"  title = {{{_escape_bibtex(str(p.get('title') or 'Untitled'))}}},")
        if authors:
            lines.append(f"  author = {{{' and '.join(_escape_bibtex(a) for a in authors)}}},")
        if p.get("year"):
            lines.append(f"  year = {{{int(p['year'])}}},")
        venue = str(p.get("venue") or p.get("journal") or "").strip()
        if venue:
            lines.append(f"  journal = {{{_escape_bibtex(venue)}}},")
        if doi:
            lines.append(f"  doi = {{{doi}}},")
        url = str(p.get("url") or "").strip()
        if url:
            lines.append(f"  url = {{{url}}},")
        lines[-1] = lines[-1].rstrip(",")
        lines.append("}")
        entries.append("\n".join(lines))

    bibtex = "\n\n".join(entries) + ("\n" if entries else "")
    digest = hashlib.sha256(bibtex.encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "count": len(entries),
        "citation_keys": keys,
        "bibtex": bibtex,
        "bibtex_sha256": digest,
    }


def export_papers_csl_json(papers: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Export a list of Layer B paper dicts to deterministic CSL-JSON with SHA-256 hash."""
    deduped = _dedupe_papers(papers)
    used_keys: set[str] = set()
    items: List[Dict[str, Any]] = []

    for p in deduped:
        key = _cite_key(p, used_keys)
        authors = _extract_authors(p)
        csl_authors = []
        for a in authors:
            if "," in a:
                family, given = [x.strip() for x in a.split(",", 1)]
                csl_authors.append({"family": family, "given": given})
            else:
                parts = a.split()
                if len(parts) >= 2:
                    csl_authors.append({"family": parts[-1], "given": " ".join(parts[:-1])})
                else:
                    csl_authors.append({"literal": a})
        item: Dict[str, Any] = {
            "id": key,
            "type": "article-journal",
            "title": str(p.get("title") or "Untitled").strip(),
        }
        if csl_authors:
            item["author"] = csl_authors
        if p.get("year"):
            item["issued"] = {"date-parts": [[int(p["year"])]]}
        venue = str(p.get("venue") or p.get("journal") or "").strip()
        if venue:
            item["container-title"] = venue
        doi = normalize_doi(p.get("doi"))
        if doi:
            item["DOI"] = doi
        url = str(p.get("url") or "").strip()
        if url:
            item["URL"] = url
        items.append(item)

    payload = json.dumps(items, sort_keys=True, ensure_ascii=False, indent=2)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "count": len(items),
        "items": items,
        "csl_json": payload,
        "csl_sha256": digest,
    }
