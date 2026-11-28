# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 308 (Layer B coverage_alerts MCP/CLI) and Round 309 (telehealth_chronic_dual_gap_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import telehealth_chronic_dual_gap_screen
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.mcp_server import coverage_alerts, list_tool_names


def test_layer_b_coverage_alerts_mcp_wiring(tmp_path):
    assert "coverage_alerts" in list_tool_names()
    assert len(list_tool_names()) >= 29

    db = tmp_path / "index.sqlite"
    idx = LocalLiteratureIndex(db)
    idx.ingest_papers(
        [
            {
                "paper_id": "ca1",
                "title": "Telehealth Broadband Access for Rural Chronic Disease",
                "year": 2025,
                "doi": "10.1000/th.2025.1",
                "abstract": "Rural broadband enables telehealth for chronic disease management.",
            }
        ],
        source="test",
    )
    rep = coverage_alerts(["telehealth broadband chronic"], db_path=str(db), min_papers=1)
    assert rep["ok"] is True
    assert rep["healthy_count"] == 1


def test_telehealth_chronic_dual_gap_screen_with_replicates():
    rng = np.random.default_rng(309)
    n = 10
    data = {
        "geoid": [f"81{i:03d}" for i in range(n)],
        "pop": rng.integers(3_000, 25_000, size=n),
        "chronic": np.linspace(8.0, 24.0, n),
        "no_bb": np.linspace(0.05, 0.42, n),
        "dist_km": np.linspace(4.0, 55.0, n),
    }
    base = data["no_bb"]
    for r in range(1, 81):
        data[f"no_bb_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = telehealth_chronic_dual_gap_screen(
        df,
        population_col="pop",
        chronic_burden_col="chronic",
        no_broadband_col="no_bb",
        care_distance_km_col="dist_km",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_dual_gap_priority"] >= 3
    assert res["dual_gap_population"] > 0
    assert res["table"].iloc[0]["geoid"] == f"81{n - 1:03d}"
