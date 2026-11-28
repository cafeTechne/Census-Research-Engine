# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit tests for Round 285 (essential_workforce_exposure_screen) and Round 286 (Layer B BibTeX/CSL export)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from census import essential_workforce_exposure_screen
from layer_b_openscholar.bibtex_export import export_papers_bibtex, export_papers_csl_json


def test_essential_workforce_exposure_screen_with_replicates():
    rng = np.random.default_rng(285)
    n = 10
    data = {
        "geoid": [f"60{i:03d}" for i in range(n)],
        "wpop": rng.integers(4_000, 30_000, size=n),
        "high_exp": np.linspace(0.10, 0.55, n),
        "uninsured": np.linspace(0.05, 0.30, n),
        "crowding": np.linspace(0.01, 0.20, n),
    }
    for col in ("high_exp", "uninsured", "crowding"):
        base = data[col]
        for r in range(1, 81):
            data[f"{col}_rep{r}"] = np.clip(base + rng.normal(0.0, 0.015, size=n), 0.0, 1.0)
    df = pd.DataFrame(data)

    res = essential_workforce_exposure_screen(
        df,
        workforce_pop_col="wpop",
        high_exposure_share_col="high_exp",
        uninsured_col="uninsured",
        crowding_col="crowding",
    )
    assert res["ok"] is True
    assert res["se_method"] == "acs_80_replicate_sdr"
    assert res["n_high_risk_areas"] >= 1
    assert res["total_est_high_exposure_workers"] > 0
    assert res["table"].iloc[0]["geoid"] == f"60{n - 1:03d}"


def test_layer_b_bibtex_and_csl_export_determinism_and_dedupe():
    papers = [
        {
            "title": "Small-Area Spatial & Bayesian Mortality Modeling",
            "authors": ["Andrea Riebler", "Sigrunn H. Sørbye"],
            "year": 2016,
            "venue": "Statistical Methods in Medical Research",
            "doi": "https://doi.org/10.1177/0962280216660421",
        },
        {
            # Duplicate DOI in different case/prefix
            "title": "Small-Area Spatial & Bayesian Mortality Modeling",
            "authors": ["A. Riebler"],
            "year": 2016,
            "doi": "10.1177/0962280216660421",
        },
        {
            "title": "Poverty & Life Expectancy Trends in 50% of Counties",
            "authors": ["Chetty, Raj", "Stepner, Michael"],
            "year": 2016,
            "venue": "JAMA",
            "doi": "10.1001/jama.2016.4226",
        },
    ]
    b1 = export_papers_bibtex(papers)
    b2 = export_papers_bibtex(papers)
    assert b1["ok"] is True
    assert b1["count"] == 2
    assert b1["bibtex_sha256"] == b2["bibtex_sha256"]
    assert r"\&" in b1["bibtex"]
    assert r"\%" in b1["bibtex"]
    assert "riebler2016small" in b1["citation_keys"]

    c1 = export_papers_csl_json(papers)
    c2 = export_papers_csl_json(papers)
    assert c1["ok"] is True
    assert c1["count"] == 2
    assert c1["csl_sha256"] == c2["csl_sha256"]
    assert c1["items"][0]["DOI"] == "10.1177/0962280216660421"
