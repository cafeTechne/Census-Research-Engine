# SPDX-License-Identifier: AGPL-3.0-or-later
"""Additional free, ungated open-science API clients for isolated Layer B.

Provides Crossref, NCBI PubMed/PMC (E-Utilities), and arXiv Atom API clients
with disk caching, polite exponential backoff on 429/5xx, and normalized
paper records compatible with ``LocalLiteratureIndex``.
Strictly isolated from ``census/`` (zero imports).
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .cache_utils import read_cache, read_text_cache, write_cache, write_text_cache

CROSSREF_BASE = "https://api.crossref.org/works"
PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
ARXIV_BASE = "https://export.arxiv.org/api/query"
DOAJ_BASE = "https://doaj.org/api/search/articles"
USER_AGENT = "ResearchIntelligence-LayerB/0.3"

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(text: str) -> str:
    return " ".join(_TAG_RE.sub(" ", text or "").split())


def _polite_get_json(
    url: str,
    params: Dict[str, Any],
    headers: Dict[str, str],
    *,
    max_retries: int = 3,
    timeout: int = 30,
) -> Dict[str, Any]:
    import requests

    for attempt in range(max(1, int(max_retries))):
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)
        if resp.status_code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
            retry_after = resp.headers.get("Retry-After")
            try:
                sleep_s = float(retry_after) if retry_after else 2.0 * (2 ** attempt)
            except ValueError:
                sleep_s = 2.0 * (2 ** attempt)
            time.sleep(min(30.0, max(0.5, sleep_s) * random.uniform(0.9, 1.1)))
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"HTTP JSON request failed after {max_retries} retries: {url}")


def _polite_get_text(
    url: str,
    params: Dict[str, Any],
    headers: Dict[str, str],
    *,
    max_retries: int = 3,
    timeout: int = 30,
) -> str:
    import requests

    for attempt in range(max(1, int(max_retries))):
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)
        if resp.status_code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
            retry_after = resp.headers.get("Retry-After")
            try:
                sleep_s = float(retry_after) if retry_after else 2.0 * (2 ** attempt)
            except ValueError:
                sleep_s = 2.0 * (2 ** attempt)
            time.sleep(min(30.0, max(0.5, sleep_s) * random.uniform(0.9, 1.1)))
            continue
        resp.raise_for_status()
        return resp.text
    raise RuntimeError(f"HTTP text request failed after {max_retries} retries: {url}")


class CrossrefClient:
    """Free Crossref Works REST API client with polite pool support and disk cache."""

    def __init__(
        self,
        cache_dir: Optional[str | Path] = None,
        http_get: Optional[Callable[[str, Dict[str, Any], Dict[str, str]], Dict[str, Any]]] = None,
        mailto: Optional[str] = None,
        max_retries: int = 3,
        cache_ttl_seconds: Optional[float] = 86400.0,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._http_get = http_get
        self.mailto = (
            mailto
            if mailto is not None
            else (os.environ.get("CROSSREF_MAILTO") or os.environ.get("OPENALEX_MAILTO") or "").strip()
        )
        self.max_retries = max(int(max_retries), 1)
        self.cache_ttl_seconds = cache_ttl_seconds

    def _headers(self) -> Dict[str, str]:
        ua = f"{USER_AGENT} (mailto:{self.mailto})" if self.mailto else USER_AGENT
        return {"User-Agent": ua, "Accept": "application/json"}

    def _cache_path(self, params: Dict[str, Any]) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        cache_params = {k: v for k, v in params.items() if k != "mailto"}
        key = hashlib.sha256(
            json.dumps({"source": "crossref", "params": cache_params}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"cr_{key}.json"

    @staticmethod
    def normalize_item(raw: Dict[str, Any]) -> Dict[str, Any]:
        doi = (raw.get("DOI") or "").strip()
        titles = raw.get("title") or []
        title = (titles[0] if isinstance(titles, list) and titles else str(titles or "")).strip()
        authors: List[str] = []
        for a in raw.get("author") or []:
            given = (a.get("given") or "").strip()
            family = (a.get("family") or "").strip()
            name = f"{given} {family}".strip() or (a.get("name") or "").strip()
            if name:
                authors.append(name)
        year: Optional[int] = None
        for k in ("published-print", "published-online", "issued", "created"):
            parts = ((raw.get(k) or {}).get("date-parts") or [[]])[0]
            if parts and str(parts[0]).isdigit():
                year = int(parts[0])
                break
        containers = raw.get("container-title") or []
        venue = (containers[0] if isinstance(containers, list) and containers else "").strip()
        return {
            "paperId": f"CR:{doi}" if doi else f"CR:{hashlib.sha1(title.encode('utf-8')).hexdigest()[:12]}",
            "title": title,
            "abstract": _strip_tags(raw.get("abstract") or ""),
            "year": year,
            "authors": authors,
            "venue": venue,
            "citationCount": int(raw.get("is-referenced-by-count") or 0),
            "doi": doi,
            "arxiv": "",
            "url": raw.get("URL") or (f"https://doi.org/{doi}" if doi else ""),
            "openAccessPdf": "",
        }

    def search_papers(self, query: str, limit: int = 20, page: int = 1) -> List[Dict[str, Any]]:
        rows = min(max(int(limit), 1), 50)
        offset = max(int(page) - 1, 0) * rows
        params: Dict[str, Any] = {"query": query, "rows": rows, "offset": offset}
        if self.mailto:
            params["mailto"] = self.mailto
        cpath = self._cache_path(params)
        data = read_cache(cpath, self.cache_ttl_seconds)
        if data is None:
            headers = self._headers()
            if self._http_get is not None:
                data = self._http_get(CROSSREF_BASE, params, headers)
            else:
                data = _polite_get_json(CROSSREF_BASE, params, headers, max_retries=self.max_retries)
            write_cache(cpath, data)
        items = (data.get("message") or {}).get("items") or []
        return [self.normalize_item(it) for it in items if it.get("title")]


class PubMedClient:
    """Free NCBI PubMed/PMC E-Utilities client (esearch + esummary) with disk caching."""

    def __init__(
        self,
        cache_dir: Optional[str | Path] = None,
        http_get: Optional[Callable[[str, Dict[str, Any], Dict[str, str]], Dict[str, Any]]] = None,
        api_key: Optional[str] = None,
        max_retries: int = 3,
        cache_ttl_seconds: Optional[float] = 86400.0,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._http_get = http_get
        self.api_key = api_key if api_key is not None else os.environ.get("NCBI_API_KEY", "").strip()
        self.max_retries = max(int(max_retries), 1)
        self.cache_ttl_seconds = cache_ttl_seconds

    def _cache_path(self, kind: str, params: Dict[str, Any]) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        cache_params = {k: v for k, v in params.items() if k != "api_key"}
        key = hashlib.sha256(
            json.dumps({"source": f"pubmed_{kind}", "params": cache_params}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"pm_{kind}_{key}.json"

    def _get(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        cpath = self._cache_path(endpoint, params)
        data = read_cache(cpath, self.cache_ttl_seconds)
        if data is not None:
            return data
        url = f"{PUBMED_BASE}/{endpoint}"
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if self._http_get is not None:
            data = self._http_get(url, params, headers)
        else:
            data = _polite_get_json(url, params, headers, max_retries=self.max_retries)
        write_cache(cpath, data)
        return data

    @staticmethod
    def normalize_summary(pmid: str, raw: Dict[str, Any]) -> Dict[str, Any]:
        title = (raw.get("title") or "").strip().rstrip(".")
        authors = [a.get("name", "").strip() for a in (raw.get("authors") or []) if a.get("name")]
        doi = ""
        pmcid = ""
        for aid in raw.get("articleids") or []:
            idtype = (aid.get("idtype") or "").lower()
            val = (aid.get("value") or "").strip()
            if idtype == "doi" and not doi:
                doi = val
            elif idtype == "pmc" and not pmcid:
                pmcid = val if val.upper().startswith("PMC") else f"PMC{val}"
        pubdate = str(raw.get("pubdate") or "")
        m = re.search(r"\b(19\d{2}|20\d{2})\b", pubdate)
        year = int(m.group(1)) if m else None
        oa_url = f"https://europepmc.org/articles/{pmcid}?pdf=render" if pmcid else ""
        return {
            "paperId": pmcid or f"PMID:{pmid}",
            "title": title,
            "abstract": "",
            "year": year,
            "authors": authors,
            "venue": (raw.get("fulljournalname") or raw.get("source") or "").strip(),
            "citationCount": int(raw.get("pmcrefcount") or 0),
            "doi": doi,
            "arxiv": "",
            "url": f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "openAccessPdf": oa_url,
        }

    def search_papers(self, query: str, limit: int = 20, page: int = 1) -> List[Dict[str, Any]]:
        retmax = min(max(int(limit), 1), 50)
        retstart = max(int(page) - 1, 0) * retmax
        s_params: Dict[str, Any] = {
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": retmax,
            "retstart": retstart,
            "sort": "relevance",
        }
        if self.api_key:
            s_params["api_key"] = self.api_key
        s_data = self._get("esearch.fcgi", s_params)
        idlist = (s_data.get("esearchresult") or {}).get("idlist") or []
        if not idlist:
            return []
        sum_params: Dict[str, Any] = {"db": "pubmed", "id": ",".join(str(i) for i in idlist), "retmode": "json"}
        if self.api_key:
            sum_params["api_key"] = self.api_key
        sum_data = self._get("esummary.fcgi", sum_params)
        res = sum_data.get("result") or {}
        out: List[Dict[str, Any]] = []
        for pmid in idlist:
            rec = res.get(str(pmid))
            if isinstance(rec, dict) and rec.get("title"):
                out.append(self.normalize_summary(str(pmid), rec))
        return out


class ArxivClient:
    """Free arXiv Atom XML API client (spatial statistics, Bayesian & causal methods)."""

    def __init__(
        self,
        cache_dir: Optional[str | Path] = None,
        http_get_text: Optional[Callable[[str, Dict[str, Any], Dict[str, str]], str]] = None,
        max_retries: int = 3,
        cache_ttl_seconds: Optional[float] = 86400.0,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._http_get_text = http_get_text
        self.max_retries = max(int(max_retries), 1)
        self.cache_ttl_seconds = cache_ttl_seconds

    def _cache_path(self, params: Dict[str, Any]) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        key = hashlib.sha256(
            json.dumps({"source": "arxiv", "params": params}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"arxiv_{key}.xml"

    @staticmethod
    def parse_atom(xml_text: str) -> List[Dict[str, Any]]:
        ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []
        papers: List[Dict[str, Any]] = []
        for entry in root.findall("a:entry", ns):
            title = " ".join((entry.findtext("a:title", "", ns) or "").split())
            if not title:
                continue
            abstract = " ".join((entry.findtext("a:summary", "", ns) or "").split())
            raw_id = (entry.findtext("a:id", "", ns) or "").strip()
            arxiv_id = raw_id.rsplit("/abs/", 1)[-1].split("v")[0] if "/abs/" in raw_id else raw_id.rsplit("/", 1)[-1]
            pub = (entry.findtext("a:published", "", ns) or "").strip()
            year = int(pub[:4]) if len(pub) >= 4 and pub[:4].isdigit() else None
            authors = [
                " ".join((a.findtext("a:name", "", ns) or "").split())
                for a in entry.findall("a:author", ns)
                if a.findtext("a:name", "", ns)
            ]
            doi = (entry.findtext("arxiv:doi", "", ns) or "").strip()
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else ""
            papers.append(
                {
                    "paperId": f"arXiv:{arxiv_id}" if arxiv_id else raw_id,
                    "title": title,
                    "abstract": abstract,
                    "year": year,
                    "authors": authors,
                    "venue": "arXiv",
                    "citationCount": 0,
                    "doi": doi,
                    "arxiv": arxiv_id,
                    "url": raw_id or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ""),
                    "openAccessPdf": pdf_url,
                }
            )
        return papers

    def search_papers(self, query: str, limit: int = 15, page: int = 1) -> List[Dict[str, Any]]:
        max_results = min(max(int(limit), 1), 30)
        start = max(int(page) - 1, 0) * max_results
        tokens = [t for t in re.findall(r"[A-Za-z0-9]+", query) if len(t) >= 3][:6]
        search_q = " AND ".join(f"all:{t}" for t in tokens) if tokens else f"all:{query}"
        params: Dict[str, Any] = {
            "search_query": search_q,
            "start": start,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        cpath = self._cache_path(params)
        xml_text = read_text_cache(cpath, self.cache_ttl_seconds)
        if xml_text is None:
            headers = {"User-Agent": USER_AGENT, "Accept": "application/atom+xml"}
            if self._http_get_text is not None:
                xml_text = self._http_get_text(ARXIV_BASE, params, headers)
            else:
                xml_text = _polite_get_text(ARXIV_BASE, params, headers, max_retries=self.max_retries)
            write_text_cache(cpath, xml_text)
        return self.parse_atom(xml_text)


class DOAJClient:
    """Free Directory of Open Access Journals article search client."""

    def __init__(
        self,
        cache_dir: Optional[str | Path] = None,
        http_get: Optional[Callable[[str, Dict[str, Any], Dict[str, str]], Dict[str, Any]]] = None,
        max_retries: int = 3,
        cache_ttl_seconds: Optional[float] = 86400.0,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._http_get = http_get
        self.max_retries = max(int(max_retries), 1)
        self.cache_ttl_seconds = cache_ttl_seconds

    def _cache_path(self, params: Dict[str, Any]) -> Optional[Path]:
        if self.cache_dir is None:
            return None
        key = hashlib.sha256(
            json.dumps({"source": "doaj", "params": params}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"doaj_{key}.json"

    @staticmethod
    def normalize_article(raw: Dict[str, Any]) -> Dict[str, Any]:
        bib = raw.get("bibjson") or {}
        title = (bib.get("title") or "").strip()
        identifiers = bib.get("identifier") or []
        doi = next(
            (str(item.get("id") or "").strip() for item in identifiers
             if str(item.get("type") or "").lower() == "doi" and item.get("id")),
            "",
        )
        journal = bib.get("journal") or {}
        links = bib.get("link") or []
        fulltext = next(
            (str(item.get("url") or "") for item in links
             if item.get("url") and str(item.get("type") or "").lower() in {"fulltext", "full text"}),
            "",
        )
        year_raw = bib.get("year")
        year = int(year_raw) if str(year_raw or "").isdigit() else None
        paper_id = f"DOAJ:{doi}" if doi else f"DOAJ:{hashlib.sha1(title.encode('utf-8')).hexdigest()[:16]}"
        return {
            "paperId": paper_id,
            "title": title,
            "abstract": (bib.get("abstract") or "").strip(),
            "year": year,
            "authors": [str(a.get("name") or "").strip() for a in bib.get("author") or [] if a.get("name")],
            "venue": str(journal.get("title") or "").strip(),
            "citationCount": 0,
            "doi": doi,
            "arxiv": "",
            "url": f"https://doi.org/{doi}" if doi else fulltext,
            "openAccessPdf": fulltext,
        }

    def search_papers(self, query: str, limit: int = 20, page: int = 1) -> List[Dict[str, Any]]:
        from urllib.parse import quote

        params: Dict[str, Any] = {"page": max(int(page), 1), "pageSize": min(max(int(limit), 1), 100)}
        url = f"{DOAJ_BASE}/{quote(query, safe='')}"
        cpath = self._cache_path({"query": query, **params})
        data = read_cache(cpath, self.cache_ttl_seconds)
        if data is None:
            headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
            if self._http_get is not None:
                data = self._http_get(url, params, headers)
            else:
                data = _polite_get_json(url, params, headers, max_retries=self.max_retries)
            write_cache(cpath, data)
        return [
            self.normalize_article(row)
            for row in data.get("results", [])
            if (row.get("bibjson") or {}).get("title")
        ]
