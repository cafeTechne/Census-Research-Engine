# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 306 (Layer B coverage_alerts) and Round 307 (aging_in_place_vulnerability_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import aging_in_place_vulnerability_screen
from layer_b_openscholar.coverage_alerts import check_corpus_coverage_alerts
from layer_b_openscholar.local_index import LocalLiteratureIndex


def test_layer_b_coverage_alerts_flags_missing_and_stale(tmp_path):
    db = tmp_path / "index.sqlite"
    idx = LocalLiteratureIndex(db)
    idx.ingest_papers(
        [
            {
                "paper_id": f"c{i}",
                "title": f"Spatial BYM2 Disease Mapping Study {i}",
                "year": 2024,
                "doi": f"10.1000/bym2.{i}",
                "abstract": "Spatial BYM2 models improve small-area mortality estimates.",
            }
            for i in range(4)
        ]
        + [
            {
                "paper_id": "old1",
                "title": "Legacy Housing Cost Study",
                "year": 2012,
                "doi": "10.1000/old.1",
                "abstract": "Housing cost burden in 2012.",
            }
        ],
        source="test",
    )
    rep = check_corpus_coverage_alerts(
        ["spatial BYM2 disease mapping", "housing cost burden", "quantum teleportation"],
        db_path=str(db),
        min_papers=3,
        recent_cutoff_year=2021,
    )
    assert rep["ok"] is True
    assert rep["topics_checked"] == 3
    assert rep["healthy_count"] == 1
    assert rep["alert_count"] == 2
    by_t = {r["topic"]: r for r in rep["coverage_table"]}
    assert by_t["spatial BYM2 disease mapping"]["status"] == "healthy"
    assert "stale" in by_t["housing cost burden"]["flags"]
    assert "missing" in by_t["quantum teleportation"]["flags"]


def test_aging_in_place_vulnerability_screen_with_replicates():
    rng = np.random.default_rng(307)
    n = 8
    data = {
        "geoid": [f"80{i:03d}" for i in range(n)],
        "spop": rng.integers(1_500, 12_000, size=n),
        "alone": np.linspace(0.15, 0.45, n),
        "disab": np.linspace(0.18, 0.48, n),
        "old_h": np.linspace(0.25, 0.85, n),
        "no_veh": np.linspace(0.05, 0.30, n),
        "no_bb": np.linspace(0.08, 0.40, n),
    }
    for col in ("alone", "disab", "old_h", "no_veh", "no_bb"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = aging_in_place_vulnerability_screen(
        df,
        senior_pop_col="spop",
        living_alone_col="alone",
        disability_col="disab",
        pre1980_housing_col="old_h",
        no_vehicle_col="no_veh",
        no_broadband_col="no_bb",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_aging_need"] >= 3
    assert res["total_est_seniors_living_alone"] > 0
    assert res["table"].iloc[0]["geoid"] == f"80{n - 1:03d}"
