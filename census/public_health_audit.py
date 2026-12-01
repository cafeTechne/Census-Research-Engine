# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 242: End-to-end pro-social public-health diagnostic audit pipeline.

Chains six independent engine safeguards into one reproducible diagnostic report:
1. ``validate_analysis_frame`` (FIPS padding, CT coding, Census sentinels, denominators),
2. ``suppression_audit`` (small-cell suppression shares + Manski aggregate bounds),
3. ``confounding_adjustment_screen`` (crude vs. confounder-adjusted Poisson RR & sign-flip check),
4. ``weighting_sensitivity`` (unweighted vs. population-weighted WLS leverage check),
5. ``excess_mortality_counterfactual`` (attributable deaths vs. lowest-exposure quintile),
6. ``summarize_plain_language`` (jargon-free stakeholder summary + caveats).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd

from .excess_mortality import excess_mortality_counterfactual
from .plain_language import summarize_plain_language
from .schema_validator import validate_analysis_frame
from .standardize import confounding_adjustment_screen
from .suppression_audit import suppression_audit
from .weighting_sensitivity import weighting_sensitivity


def run_public_health_audit(
    frame: pd.DataFrame,
    *,
    geoid_col: str = "GEOID",
    deaths_col: str,
    population_col: str,
    exposure_col: str,
    confounders: Sequence[str],
    stratum_col: Optional[str] = None,
    exposure_scale: float = 10.0,
    topic: str = "Community mortality surveillance",
) -> Dict[str, Any]:
    """Run a unified 6-stage pro-social public-health diagnostic audit on a county/tract frame."""
    schema = validate_analysis_frame(frame, geoid_col=geoid_col, population_col=population_col)
    supp = suppression_audit(frame, deaths_col, population_col, stratum_col=stratum_col)

    df = frame.copy()
    df["_deaths_num"] = pd.to_numeric(df[deaths_col], errors="coerce")
    df["_pop_num"] = pd.to_numeric(df[population_col], errors="coerce")
    obs = df.dropna(subset=["_deaths_num", "_pop_num"]).copy()
    obs = obs[(obs["_deaths_num"] >= 0) & (obs["_pop_num"] > 0)].reset_index(drop=True)
    obs["_rate_100k"] = 100_000.0 * obs["_deaths_num"] / obs["_pop_num"]

    conf = confounding_adjustment_screen(
        obs, "_deaths_num", "_pop_num", exposure_col, confounders, exposure_scale=exposure_scale
    )
    w_sens = weighting_sensitivity(
        obs, "_rate_100k", exposure_col, "_pop_num", covariates=confounders
    )
    excess = excess_mortality_counterfactual(
        obs, "_deaths_num", "_pop_num", exposure_col=exposure_col, n_quantiles=5, reference_low_exposure=True
    )
    plain = summarize_plain_language(
        conf,
        topic=topic,
        exposure_label=f"a {exposure_scale:g}-unit increase in {exposure_col}",
    )

    flags = []
    if not schema["ok"]:
        flags.append("schema_validation_errors")
    if supp["risk_flag"] != "low_suppression":
        flags.append(supp["risk_flag"])
    if conf["sign_flipped"]:
        flags.append("confounding_sign_flip")
    if w_sens["sensitivity_flag"] != "weighting_consistent":
        flags.append(w_sens["sensitivity_flag"])

    payload = {
        "ok": True,
        "topic": topic,
        "diagnostic_flags": flags,
        "schema_validation": schema,
        "suppression_audit": supp,
        "confounding_screen": conf,
        "weighting_sensitivity": w_sens,
        "excess_mortality": excess,
        "plain_language": plain,
    }
    sha = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["audit_sha256"] = sha
    return payload
