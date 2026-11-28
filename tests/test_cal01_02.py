# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for CAL-01 (ReplicationLedger MCP/CLI wiring) and CAL-02 (Simpson's Paradox guard)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import respiratory_burden_screen
from layer_b_openscholar.mcp_server import list_tool_names, replication_summary, search_replications
from layer_b_openscholar.replication_ledger import ReplicationLedger


def test_cal01_replication_ledger_mcp_wiring(tmp_path):
    tools = list_tool_names()
    assert "search_replications" in tools
    assert "replication_summary" in tools
    assert len(tools) >= 31

    db = tmp_path / "ledger.sqlite"
    ledger = ReplicationLedger(db)
    ledger.upsert_study("T1", "PM2.5 and Rural Smoking Confounding")
    ledger.record_replication(
        "T1",
        "PM2.5 increases respiratory mortality",
        "clrd_rr",
        published_value=1.06,
        replicated_value=0.65,
        disparity_hypotheses="Rural smoking Simpson's Paradox",
    )
    summ = replication_summary(db_path=str(db))
    assert summ["ok"] is True
    assert summ["study_count"] == 1
    assert summ["replication_count"] == 1

    srch = search_replications("smoking Simpson", db_path=str(db))
    assert srch["ok"] is True
    assert srch["hit_count"] >= 1


def test_cal02_respiratory_screen_flags_simpsons_paradox_sign_reversal():
    rng = np.random.default_rng(313)
    n = 120
    # Confounder (e.g. rural smoking) is negatively correlated with PM2.5 and strongly increases deaths
    rural_smoking = rng.uniform(0.10, 0.35, size=n)
    pm25 = 16.0 - 28.0 * rural_smoking + rng.normal(0.0, 1.0, size=n)
    pop = rng.integers(30_000, 120_000, size=n)
    # True PM2.5 effect is positive (+0.04 per ug/m3), but smoking effect is huge (+5.5)
    log_rate = -8.5 + 0.04 * pm25 + 5.5 * rural_smoking
    deaths = rng.poisson(pop * np.exp(log_rate))

    df = pd.DataFrame(
        {
            "geoid": [f"90{i:03d}" for i in range(n)],
            "deaths": deaths,
            "pop": pop,
            "pm25": pm25,
            "rural_smoking": rural_smoking,
        }
    )
    res = respiratory_burden_screen(
        df,
        deaths_col="deaths",
        population_col="pop",
        exposure_col="pm25",
        confounders=("rural_smoking",),
        exposure_scale=5.0,
    )
    assert res["ok"] is True
    assert res["unadjusted"]["rr"] < 1.0
    assert res["adjusted"]["rr"] > 1.0
    assert res["sign_reversal_detected"] is True
    assert any("Sign reversal" in w for w in res["calibration_warnings"])
