# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline unit tests for Crossref, PubMed, arXiv clients and multi-source resilient CorpusMiner."""
import io
import json
import signal
from pathlib import Path

from layer_b_openscholar.corpus_miner import DOMAIN_TOPICS, CorpusMiner
from layer_b_openscholar.daemon_ops import corpus_health_report
from layer_b_openscholar.epmc_client import EuropePMCClient
from layer_b_openscholar.extra_clients import ArxivClient, CrossrefClient, DOAJClient, PubMedClient
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.s2_client import OpenAlexClient, SemanticScholarClient


def test_extra_clients_and_fault_isolated_miner(tmp_path: Path):
    def failing_oa(url, params, headers):
        raise RuntimeError("429 Too Many Requests")

    def fake_epmc(url, params, headers):
        return {
            "nextCursorMark": "NEXT1",  # more results remain: cursor must advance
            "resultList": {
                "result": [
                    {
                        "pmcid": "PMC1234567",
                        "title": "County PM2.5 respiratory mortality disparities",
                        "pubYear": "2024",
                        "doi": "10.1000/epmc.pm25",
                        "isOpenAccess": "Y",
                        "abstractText": "Open access US county air pollution analysis.",
                    }
                ]
            }
        }

    def fake_crossref(url, params, headers):
        return {
            "message": {
                "items": [
                    {
                        "DOI": "10.1000/cr.svi",
                        "title": ["Social Vulnerability Index and cardiovascular mortality"],
                        "author": [{"given": "Ada", "family": "Lovelace"}],
                        "issued": {"date-parts": [[2023]]},
                        "container-title": ["Journal of Public Health"],
                        "is-referenced-by-count": 42,
                        "abstract": "<jats:p>County SVI strongly predicts CVD mortality.</jats:p>",
                    }
                ]
            }
        }

    def fake_pubmed(url, params, headers):
        if "esearch" in url:
            return {"esearchresult": {"idlist": ["38000001"]}}
        return {
            "result": {
                "38000001": {
                    "title": "Rural hospital closures and county mortality trends.",
                    "authors": [{"name": "Smith J"}],
                    "pubdate": "2025 Jan",
                    "fulljournalname": "Health Affairs",
                    "articleids": [
                        {"idtype": "doi", "value": "10.1000/pm.rural"},
                        {"idtype": "pmc", "value": "PMC7654321"},
                    ],
                }
            }
        }

    def fake_arxiv(url, params, headers):
        return """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>http://arxiv.org/abs/2501.01234v1</id>
            <title>Spatial BYM2 Smoothing for Small-Area Health Rates</title>
            <summary>Bayesian spatial disease mapping across US counties.</summary>
            <published>2025-01-15T00:00:00Z</published>
            <author><name>Grace Hopper</name></author>
          </entry>
        </feed>"""

    s2_offsets = []

    def fake_s2(url, params, headers):
        s2_offsets.append(params.get("offset", 0))
        return {
            "data": [
                {
                    "paperId": "S2:paper",
                    "title": "Community health disparities and county policy",
                    "abstract": "A Semantic Scholar indexed study.",
                    "year": 2024,
                    "authors": [{"name": "Katherine Johnson"}],
                    "venue": "Public Health",
                    "citationCount": 4,
                    "externalIds": {"DOI": "10.1000/s2.health"},
                    "url": "https://example.test/s2",
                }
            ]
        }

    def fake_doaj(url, params, headers):
        return {
            "results": [
                {
                    "bibjson": {
                        "title": "Open access rural health evidence",
                        "abstract": "A DOAJ-indexed open access article.",
                        "year": "2023",
                        "author": [{"name": "Dorothy Vaughan"}],
                        "journal": {"title": "Open Health"},
                        "identifier": [{"type": "doi", "id": "10.1000/doaj.health"}],
                        "link": [{"type": "fulltext", "url": "https://example.test/article.pdf"}],
                    }
                }
            ]
        }

    miner = CorpusMiner(
        db_path=tmp_path / "index.sqlite",
        state_path=tmp_path / "miner_state.json",
        cache_dir=tmp_path / "cache",
        topics=DOMAIN_TOPICS[:1],
        limit_per_query=5,
        delay_seconds=0.0,
        openalex_client=OpenAlexClient(http_get=failing_oa),
        epmc_client=EuropePMCClient(http_get=fake_epmc),
        crossref_client=CrossrefClient(http_get=fake_crossref),
        pubmed_client=PubMedClient(http_get=fake_pubmed),
        arxiv_client=ArxivClient(http_get_text=fake_arxiv),
        semantic_scholar_client=SemanticScholarClient(http_get=fake_s2),
        doaj_client=DOAJClient(http_get=fake_doaj),
        enable_extra_sources=True,
        auto_sync_vectors=False,
        auto_harvest_fulltext=False,
        sleep_fn=lambda _: None,
    )
    rep = miner.run_once()
    assert rep["ok"] is False
    assert rep["topic_errors"] == 0
    assert rep["stats"]["paper_count"] == 6
    assert rep["new_records"] == 6
    assert set(rep["source_records"]) == {"epmc", "crossref", "pubmed", "arxiv", "semantic_scholar", "doaj"}
    state = json.loads((tmp_path / "miner_state.json").read_text(encoding="utf-8"))
    assert state["source_pages"]["D01"]["openalex"] == 1
    assert state["source_pages"]["D01"]["epmc"] == 2
    rep2 = miner.run_once()
    assert s2_offsets == [0, 5]
    assert rep2["new_records"] == 0
    assert rep2["unchanged_records"] == 6
    health = corpus_health_report(
        db_path=tmp_path / "index.sqlite",
        passages_db_path=tmp_path / "passages.sqlite",
        state_path=tmp_path / "miner_state.json",
    )
    assert health["ok"] is False
    assert health["miner_provider_health"]["openalex"]["topics_in_failure"] == 1
    daemon_log = io.StringIO()
    original_sigterm = signal.getsignal(signal.SIGTERM)
    assert miner.run_forever(max_cycles=1, log_stream=daemon_log) == 0
    assert signal.getsignal(signal.SIGTERM) == original_sigterm
    assert "source-errors=1" in daemon_log.getvalue()


def test_cache_expiry_and_ingestion_counts(tmp_path: Path):
    calls = 0

    def fake_openalex(url, params, headers):
        nonlocal calls
        calls += 1
        return {"results": [{"id": "https://openalex.org/W1", "title": f"Paper version {calls}"}]}

    client = OpenAlexClient(cache_dir=tmp_path / "cache", http_get=fake_openalex, cache_ttl_seconds=0)
    assert client.search_papers("county health")[0]["title"] == "Paper version 1"
    assert client.search_papers("county health")[0]["title"] == "Paper version 2"
    assert calls == 2

    index = LocalLiteratureIndex(tmp_path / "index.sqlite")
    paper = {"paperId": "W1", "title": "County health", "abstract": "Initial abstract"}
    assert index.ingest_papers_detailed([paper]) == {"new": 1, "updated": 0, "unchanged": 0}
    assert index.ingest_papers_detailed([paper]) == {"new": 0, "updated": 0, "unchanged": 1}
    assert index.ingest_papers_detailed([paper], source="another-domain") == {
        "new": 0,
        "updated": 0,
        "unchanged": 1,
    }
    revised = {**paper, "abstract": "Revised abstract"}
    assert index.ingest_papers_detailed([revised]) == {"new": 0, "updated": 1, "unchanged": 0}
