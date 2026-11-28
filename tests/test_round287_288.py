# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 287 (community_anchor_access_screen) and Round 288 (Layer B export_bibtex MCP/CLI)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import community_anchor_access_screen
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import export_bibtex, list_tool_names


def test_community_anchor_access_screen_with_replicates():
    rng = np.random.default_rng(287)
    areas = {
        "geoid": ["T1", "T2", "T3", "T4"],
        "lat": [40.0, 40.02, 40.25, 40.30],
        "lon": [-83.0, -83.01, -83.0, -83.0],
        "population": [5_000, 6_000, 4_000, 3_500],
        "no_broadband": np.array([0.08, 0.12, 0.30, 0.38]),
        "poverty": np.array([0.07, 0.10, 0.25, 0.32]),
    }
    for col in ("no_broadband", "poverty"):
        base = areas[col]
        for r in range(1, 81):
            areas[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=4), 0.0, 1.0)
    anchors = pd.DataFrame({"anchor_id": ["LIB_MAIN"], "lat": [40.01], "lon": [-83.0]})

    res = community_anchor_access_screen(pd.DataFrame(areas), anchors, desert_distance_km=15.0)
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_anchor_desert_areas"] == 2
    assert res["anchor_desert_population"] == 7_500
    assert res["table"].iloc[0]["geoid"] == "T4"


def test_layer_b_export_bibtex_mcp_wiring(tmp_path):
    assert "export_bibtex" in list_tool_names()
    assert len(list_tool_names()) >= 27

    db = tmp_path / "index.sqlite"
    idx = LocalLiteratureIndex(db)
    idx.ingest_papers(
        [
            {
                "paper_id": "p1",
                "title": "Broadband Equity and Public Library Anchors in Rural Counties",
                "authors": ["Jane Doe", "John Smith"],
                "year": 2024,
                "venue": "Journal of Community Informatics",
                "doi": "10.1234/broadband.2024.01",
                "abstract": "Public libraries provide vital broadband access in rural counties.",
            }
        ],
        source="test",
    )
    bib = export_bibtex("broadband public library rural", db_path=str(db), top_k_papers=5, fmt="bibtex")
    assert bib["ok"] is True
    assert bib["count"] == 1
    assert "@article{" in bib["bibtex"]
    csl = export_bibtex("broadband public library rural", db_path=str(db), top_k_papers=5, fmt="csl")
    assert csl["ok"] is True
    assert csl["count"] == 1
