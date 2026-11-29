# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline unit tests for Crossref, PubMed, arXiv clients and multi-source resilient CorpusMiner."""
from pathlib import Path

from layer_b_openscholar.corpus_miner import DOMAIN_TOPICS, CorpusMiner
from layer_b_openscholar.epmc_client import EuropePMCClient
from layer_b_openscholar.extra_clients import ArxivClient, CrossrefClient, PubMedClient
from layer_b_openscholar.s2_client import OpenAlexClient


def test_extra_clients_and_fault_isolated_miner(tmp_path: Path):
    def failing_oa(url, params, headers):
        raise RuntimeError("429 Too Many Requests")

    def fake_epmc(url, params, headers):
        return {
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
        enable_extra_sources=True,
        auto_sync_vectors=False,
        auto_harvest_fulltext=False,
        sleep_fn=lambda _: None,
    )
    rep = miner.run_once()
    assert rep["ok"] is True
    assert rep["topic_errors"] == 0
    assert rep["stats"]["paper_count"] == 4
    assert set(rep["source_counts"].keys()) == {"epmc", "crossref", "pubmed", "arxiv"}
