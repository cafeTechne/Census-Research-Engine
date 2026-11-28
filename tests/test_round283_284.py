# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 283 (lead_hazard_priority_screen) and Round 284 (evacuation_vulnerability_screen)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import evacuation_vulnerability_screen, lead_hazard_priority_screen


def test_lead_hazard_priority_screen_with_replicates():
    rng = np.random.default_rng(283)
    n = 10
    data = {
        "geoid": [f"40{i:03d}" for i in range(n)],
        "under6": rng.integers(500, 4_000, size=n),
        "pre1980": np.linspace(0.20, 0.90, n),
        "pre1960": np.linspace(0.05, 0.70, n),
        "poverty": np.linspace(0.05, 0.35, n),
    }
    for col in ("pre1980", "pre1960", "poverty"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.02, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = lead_hazard_priority_screen(
        df,
        under6_pop_col="under6",
        pre1980_housing_col="pre1980",
        pre1960_housing_col="pre1960",
        poverty_col="poverty",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_priority"] >= 3
    assert res["total_est_under6_in_pre1980_housing"] > 0
    tbl = res["table"]
    assert tbl.iloc[0]["geoid"] == f"40{n - 1:03d}"
    assert tbl["score_se"].notna().all()


def test_evacuation_vulnerability_screen_with_replicates():
    rng = np.random.default_rng(284)
    n = 10
    data = {
        "geoid": [f"50{i:03d}" for i in range(n)],
        "pop": rng.integers(3_000, 25_000, size=n),
        "no_veh": np.linspace(0.02, 0.40, n),
        "mobile": np.linspace(0.01, 0.35, n),
        "elderly": np.linspace(0.05, 0.30, n),
        "disab": np.linspace(0.06, 0.32, n),
        "lep": np.linspace(0.01, 0.25, n),
    }
    for col in ("no_veh", "mobile", "elderly", "disab", "lep"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = evacuation_vulnerability_screen(
        df,
        population_col="pop",
        no_vehicle_col="no_veh",
        mobile_home_col="mobile",
        elderly_alone_col="elderly",
        disability_col="disab",
        lep_col="lep",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_critical_evac_priority"] >= 1
    assert res["critical_evac_population"] > 0
    tbl = res["table"]
    assert tbl.iloc[0]["geoid"] == f"50{n - 1:03d}"
    assert (tbl["ci_upper_90"] >= tbl["ci_lower_90"]).all()
