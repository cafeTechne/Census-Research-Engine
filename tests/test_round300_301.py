# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 300 (disaster_resilience_gap_screen) and Round 301 (Layer B topic_briefs MCP/CLI)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import disaster_resilience_gap_screen
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import generate_topic_briefs, list_tool_names


def test_disaster_resilience_gap_screen_with_replicates():
    rng = np.random.default_rng(300)
    n = 10
    data = {
        "geoid": [f"76{i:03d}" for i in range(n)],
        "pop": rng.integers(3_000, 25_000, size=n),
        "hazard": np.linspace(10.0, 95.0, n),
        "renter": np.linspace(0.15, 0.70, n),
        "mobile": np.linspace(0.02, 0.35, n),
        "poverty": np.linspace(0.06, 0.38, n),
    }
    for col in ("renter", "mobile", "poverty"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = disaster_resilience_gap_screen(
        df,
        population_col="pop",
        hazard_exposure_col="hazard",
        renter_col="renter",
        mobile_home_col="mobile",
        poverty_col="poverty",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_bric_priority"] >= 3
    assert res["bric_priority_population"] > 0
    assert res["table"].iloc[0]["geoid"] == f"76{n - 1:03d}"


def test_layer_b_generate_topic_briefs_mcp_wiring(tmp_path):
    assert "generate_topic_briefs" in list_tool_names()
    assert len(list_tool_names()) >= 28

    db = tmp_path / "index.sqlite"
    idx = LocalLiteratureIndex(db)
    idx.ingest_papers(
        [
            {
                "paper_id": "d1",
                "title": "Flood Hazard Mitigation and Social Vulnerability in Rural Counties",
                "authors": ["Maria Lopez"],
                "year": 2025,
                "venue": "Natural Hazards Review",
                "doi": "10.1061/nhr.2025.01",
                "abstract": "Rural flood vulnerability concentrates in mobile-home communities.",
            }
        ],
        source="test",
    )
    rep = generate_topic_briefs(["flood hazard rural mobile home"], db_path=str(db), top_k_papers=5, top_k_passages=0)
    assert rep["ok"] is True
    assert rep["topic_count"] == 1
    assert rep["briefs"][0]["paper_count"] == 1
