#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 292: Offline end-to-end Layer A + Layer B reproducible smoke verifier.

Runs representative Layer A pro-social screens and Layer B offline Hybrid RAG +
BibTeX export in a temporary directory without mutating repository state.
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import numpy as np
import pandas as pd

import census
from layer_b_openscholar.bibtex_export import export_papers_bibtex
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import list_tool_names as layer_b_tools
from layer_b_openscholar.rag import query_hybrid_rag


def run_smoke() -> Dict[str, Any]:
    t0 = time.perf_counter()
    checks: Dict[str, Any] = {}

    # 1. Layer A screen catalog resolution
    catalog = census.list_prosocial_screens()
    checks["catalog_count"] = len(catalog)
    assert len(catalog) >= 50

    # 2. Layer A SVI builder
    df_svi = pd.DataFrame(
        {
            "geoid": [f"010{i:02d}" for i in range(6)],
            "pop": [10_000, 12_000, 8_000, 15_000, 9_000, 11_000],
            "pov": [0.08, 0.12, 0.25, 0.18, 0.30, 0.10],
            "eld": [0.12, 0.15, 0.20, 0.14, 0.24, 0.11],
            "lep": [0.02, 0.04, 0.15, 0.08, 0.18, 0.03],
            "noveh": [0.03, 0.05, 0.18, 0.09, 0.22, 0.04],
        }
    )
    svi = census.build_svi_index(
        df_svi,
        themes={
            "socioeconomic": ("pov",),
            "household": ("eld",),
            "language": ("lep",),
            "housing_transport": ("noveh",),
        },
        population_col="pop",
    )
    checks["svi_ok"] = bool(svi["ok"] and svi["n_areas"] == 6)

    # 3. Layer A hospital closure simulator
    demand = pd.DataFrame(
        {"geoid": ["A", "B"], "lat": [35.0, 35.0], "lon": [-90.0, -89.2], "population": [10_000, 15_000]}
    )
    facs = pd.DataFrame(
        {"facility_id": ["H1", "H2"], "lat": [35.0, 35.0], "lon": [-90.01, -89.21], "beds": [40, 200]}
    )
    hosp = census.simulate_facility_closure(demand, facs, closed_facility_ids=["H1"], capacity_col="beds")
    checks["hospital_sim_ok"] = bool(hosp["ok"] and hosp["n_affected_areas"] == 1)

    # 4. Layer A disclosure-safe table (redacting 1-9)
    disc = census.format_disclosure_safe_table(
        pd.DataFrame({"geoid": ["01", "02", "03"], "deaths": [4, 18, 45], "rate": [12.1, 14.5, 16.0]}),
        count_cols=("deaths",),
    )
    checks["disclosure_safe_ok"] = bool(disc["ok"] and disc["redacted_small_cells"]["deaths"] == 1)

    # 5. Layer B isolated offline RAG + BibTeX export
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "index.sqlite"
        idx = LocalLiteratureIndex(db)
        idx.ingest_papers(
            [
                {
                    "paper_id": "smoke1",
                    "title": "Small-Area Spatial Epidemiology and Poverty Surveillance",
                    "authors": ["Jane Doe", "John Smith"],
                    "year": 2025,
                    "venue": "American Journal of Epidemiology",
                    "doi": "10.1093/aje/smoke2025",
                    "abstract": "Spatial BYM2 models stabilize small-area mortality rates.",
                }
            ],
            source="smoke",
        )
        rag = query_hybrid_rag("spatial BYM2 small-area mortality", db_path=str(db), top_k_papers=5, top_k_passages=0)
        papers = [c for c in rag.get("citations", []) if c.get("kind") == "literature"]
        bib = export_papers_bibtex(papers)
        checks["layer_b_tools"] = len(layer_b_tools())
        checks["layer_b_rag_bib_ok"] = bool(rag["ok"] and bib["ok"] and bib["count"] == 1)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    ok = all(v is True for k, v in checks.items() if k.endswith("_ok"))
    return {"ok": ok, "elapsed_ms": elapsed_ms, "checks": checks}


if __name__ == "__main__":
    rep = run_smoke()
    print(json.dumps(rep, indent=2))
    raise SystemExit(0 if rep["ok"] else 1)
