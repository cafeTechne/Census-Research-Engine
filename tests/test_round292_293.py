# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 292 (verify_overnight_engine) and Round 293 (behavioral_health_desert_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import behavioral_health_desert_screen
from scripts.verify_overnight_engine import run_smoke


def test_verify_overnight_engine_smoke_passes():
    rep = run_smoke()
    assert rep["ok"] is True
    assert rep["checks"]["catalog_count"] >= 50
    assert rep["checks"]["layer_b_tools"] >= 27
    assert rep["checks"]["layer_b_rag_bib_ok"] is True


def test_behavioral_health_desert_screen_with_replicates():
    rng = np.random.default_rng(293)
    n = 8
    data = {
        "geoid": [f"72{i:03d}" for i in range(n)],
        "pop": np.array([30_000, 45_000, 60_000, 35_000, 50_000, 25_000, 40_000, 55_000]),
        "providers": np.array([3.0, 2.0, 2.0, 1.0, 1.0, 0.0, 0.0, 0.0]),
        "distress": np.linspace(12.0, 42.0, n),
        "uninsured": np.linspace(0.05, 0.28, n),
        "rural": np.array([0, 0, 0, 0, 1, 1, 1, 1]),
    }
    base = data["uninsured"]
    for r in range(1, 81):
        data[f"uninsured_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = behavioral_health_desert_screen(
        df,
        population_col="pop",
        providers_col="providers",
        distress_rate_col="distress",
        uninsured_col="uninsured",
        rural_col="rural",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_zero_provider_areas"] == 3
    assert res["total_deficit_fte"] > 3.0
    assert res["table"].iloc[0]["geoid"] == f"72{n - 1:03d}"
