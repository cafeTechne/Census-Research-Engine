# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 219 tests: 4 new MCP recipes (44 total), aggregate_pums_areas + fgt_pums_exact_workflow
MCP tools & TOOL_SOURCES (98 Layer A tools), and multilevel3 national-scale share_intervals guard."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import mcp_server
from census.multilevel3 import fit_three_level
from census.recipes import RECIPES, get_recipe
from census.references import TOOL_SOURCES

NEW_RECIPES = [
    "causal_inference_triangulation",
    "multilevel_and_ecological_fallacy",
    "pums_inequality_and_decomposition",
    "meta_analysis_and_designation_audit",
]


def test_round219_recipes_registered_and_loadable() -> None:
    assert len(RECIPES) >= 44
    for name in NEW_RECIPES:
        assert name in RECIPES
        res = get_recipe(name=name)
        assert res["success"] is True
        assert len(res["steps"]) > 200


def test_round219_mcp_tools_and_tool_sources(tmp_path: Path) -> None:
    assert "aggregate_pums_areas" in TOOL_SOURCES
    assert "fgt_pums_exact_workflow" in TOOL_SOURCES
    assert len(TOOL_SOURCES) >= 98

    rng = np.random.default_rng(123)
    n = 80
    data = {
        "GEOID": np.repeat(["2600100", "2600200"], n // 2),
        "POVPIP": rng.integers(0, 400, n),
        "inc": rng.lognormal(10.5, 0.4, n),
        "PWGTP": rng.uniform(10.0, 20.0, n),
    }
    for i in range(1, 81):
        data[f"PWGTP{i}"] = data["PWGTP"] * rng.uniform(0.7, 1.3, n)
    csv_path = tmp_path / "pums_sample.csv"
    pd.DataFrame(data).to_csv(csv_path, index=False)

    r_agg = mcp_server.aggregate_pums_areas(
        str(csv_path),
        area_col="GEOID",
        specs=[{"name": "med_inc", "kind": "median", "value_col": "inc"}],
    )
    assert r_agg["ok"] is True
    assert r_agg["n_areas"] == 2
    json.dumps(r_agg)

    r_fgt = mcp_server.fgt_pums_exact_workflow(str(csv_path), area_col="GEOID")
    assert r_fgt["ok"] is True
    json.dumps(r_fgt)


def test_multilevel3_scale_guard_skips_jackknife_above_threshold() -> None:
    rng = np.random.default_rng(99)
    n = 120
    df = pd.DataFrame({
        "state": np.repeat(["S1", "S2", "S3", "S4"], n // 4),
        "county": [f"C{i % 12}" for i in range(n)],
        "le": rng.normal(76.0, 2.5, n),
    })
    res = fit_three_level("le ~ 1", df, groups=["state", "county"], share_intervals=True, max_n_share_intervals=50)
    assert res["share_intervals_skipped"] is True
    assert "share_intervals" not in res
    assert any("max_n_share_intervals" in note for note in res["notes"])
