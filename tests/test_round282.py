# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 282 (build_svi_index)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import build_svi_index


def test_build_svi_index_four_themes_with_sdr_replicates():
    rng = np.random.default_rng(282)
    n = 16
    data = {
        "geoid": [f"30{i:03d}" for i in range(n)],
        "pop": rng.integers(5_000, 40_000, size=n),
        "poverty": np.linspace(0.05, 0.38, n),
        "median_income": np.linspace(110_000.0, 32_000.0, n),
        "elderly_alone": np.linspace(0.08, 0.25, n),
        "disability": np.linspace(0.07, 0.24, n),
        "lep": np.linspace(0.01, 0.22, n),
        "no_vehicle": np.linspace(0.02, 0.20, n),
        "crowding": np.linspace(0.01, 0.14, n),
    }
    ind_cols = ["poverty", "median_income", "elderly_alone", "disability", "lep", "no_vehicle", "crowding"]
    for col in ind_cols:
        base = data[col]
        scale = 2500.0 if col == "median_income" else 0.015
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.maximum(base + rng.normal(0.0, scale, size=n), 0.001)
    df = pd.DataFrame(data)

    themes = {
        "socioeconomic": ("poverty", "median_income"),
        "household": ("elderly_alone", "disability"),
        "minority_language": ("lep",),
        "housing_transport": ("no_vehicle", "crowding"),
    }
    res = build_svi_index(
        df,
        themes=themes,
        population_col="pop",
        reverse_cols=("median_income",),
        high_vulnerability_threshold=0.75,
    )
    assert res["ok"] is True
    assert res["n_themes"] == 4
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_vulnerability"] >= 4
    assert res["high_vulnerability_population"] > 0
    tbl = res["table"]
    assert tbl.iloc[0]["geoid"] == f"30{n - 1:03d}"
    assert tbl["svi_se"].notna().all()
    assert (tbl["svi_ci_upper_90"] >= tbl["svi_ci_lower_90"]).all()
