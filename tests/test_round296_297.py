# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 296 (Layer B topic_briefs) and Round 297 (spatial_theil_decomposition)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from census import spatial_theil_decomposition
from layer_b_openscholar.local_index import LocalLiteratureIndex
from layer_b_openscholar.topic_briefs import generate_topic_briefs


def test_layer_b_generate_topic_briefs_writes_deterministic_files(tmp_path):
    db = tmp_path / "index.sqlite"
    idx = LocalLiteratureIndex(db)
    idx.ingest_papers(
        [
            {
                "paper_id": "tb1",
                "title": "Energy Burden and Respiratory Morbidity in Low-Income Households",
                "authors": ["Alice Chen", "Bob Ortiz"],
                "year": 2024,
                "venue": "Environmental Health Perspectives",
                "doi": "10.1289/ehp.2024.001",
                "abstract": "High household energy burden increases respiratory hospital admissions.",
            },
            {
                "paper_id": "tb2",
                "title": "Maternal Care Deserts and Rural Obstetric Hospital Closures",
                "authors": ["Carla Diaz"],
                "year": 2025,
                "venue": "Health Affairs",
                "doi": "10.1377/hlthaff.2025.002",
                "abstract": "Rural obstetric closures expand maternal care deserts across counties.",
            },
        ],
        source="test",
    )
    out = tmp_path / "briefs"
    r1 = generate_topic_briefs(
        ["energy burden respiratory", "maternal care deserts rural"],
        db_path=str(db),
        top_k_papers=5,
        top_k_passages=0,
        out_dir=str(out),
    )
    r2 = generate_topic_briefs(
        ["energy burden respiratory", "maternal care deserts rural"],
        db_path=str(db),
        top_k_papers=5,
        top_k_passages=0,
        out_dir=str(out),
    )
    assert r1["ok"] is True
    assert r1["topic_count"] == 2
    assert r1["briefs"][0]["brief_sha256"] == r2["briefs"][0]["brief_sha256"]
    assert Path(r1["briefs"][0]["markdown_path"]).exists()
    assert Path(r1["briefs"][0]["bibtex_path"]).exists()


def test_spatial_theil_decomposition_exact_additivity_and_sdr():
    rng = np.random.default_rng(297)
    data = {
        "state": ["S1", "S1", "S1", "S2", "S2", "S2"],
        "income": np.array([35_000.0, 42_000.0, 48_000.0, 78_000.0, 92_000.0, 115_000.0]),
        "pop": np.array([15_000, 20_000, 18_000, 25_000, 30_000, 22_000]),
    }
    base = data["income"]
    for r in range(1, 81):
        data[f"income_rep{r}"] = np.maximum(base + rng.normal(0.0, 1800.0, size=6), 5_000.0)
    df = pd.DataFrame(data)

    res = spatial_theil_decomposition(df, value_col="income", weight_col="pop", group_col="state")
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["identity_error"] < 1e-8
    assert res["between_share_pct"] > 50.0
    assert res["theil_total"]["se"] is not None and res["theil_total"]["se"] > 0
    assert res["theil_between"]["estimate"] + res["theil_within"]["estimate"] > 0
