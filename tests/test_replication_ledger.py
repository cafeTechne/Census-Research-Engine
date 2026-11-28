# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for the SQLite + FTS5 Replication & Engine Calibration Ledger."""
from __future__ import annotations

from layer_b_openscholar.replication_ledger import ReplicationLedger


def test_replication_ledger_tracks_studies_disparities_and_fts(tmp_path):
    db = tmp_path / "replication_ledger.sqlite"
    ledger = ReplicationLedger(db)

    ledger.upsert_study(
        "PMC12256702",
        "2025 Heart Disease and Stroke Statistics",
        pmcid="PMC12256702",
        doi="10.1161/cir.0000000000001303",
        year=2025,
        data_sources="CDC WONDER 2018-2022 heart_disease.tsv + US2000 standard pop",
        replicability_tier="full_text_ready",
    )
    rep = ledger.record_replication(
        "PMC12256702",
        "US age-adjusted heart disease mortality rate ~167.2 per 100,000",
        "age_adjusted_rate_100k",
        published_value=167.2,
        replicated_value=173.4,
        direction_match=True,
        engine_method="indirect_standardize + direct_us2000",
        data_vintage="WONDER 2018-2022",
        disparity_hypotheses="5-year pooled 2018-2022 includes COVID-era 2020-2022 CVD elevation vs 2022 single-year.",
    )
    assert rep["ok"] is True
    assert rep["disparity_rel_pct"] is not None and rep["disparity_rel_pct"] > 0

    exp = ledger.record_disparity_experiment(
        rep["run_id"],
        "PMC12256702",
        hypothesis="Compare 2013-2017 pre-COVID baseline vs 2018-2022 pooled window",
        adjustment_applied="vintage_2013_2017_vs_2018_2022",
        new_replicated_value=166.8,
        explained_disparity=True,
        evidence_summary="Pre-COVID 2013-2017 aligns within 0.24% of published benchmark.",
    )
    assert exp["ok"] is True
    assert exp["delta_disparity_pct"] > 0
    assert exp["explained_disparity"] is True

    hits = ledger.search_fts("COVID elevation heart disease mortality")
    assert len(hits) >= 1
    assert hits[0]["study_id"] == "PMC12256702"

    summ = ledger.summary()
    assert summ["study_count"] == 1
    assert summ["replication_count"] == 1
    assert summ["experiment_count"] == 1
    assert summ["status_counts"]["calibrated"] == 1
