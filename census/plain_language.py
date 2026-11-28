# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 226: Automated plain-language public-health brief generator for community stakeholders.

Translates Layer A statistical outputs (rate ratios, 90% CIs, BYM2 exceedance probabilities,
confounding screens, equity priority screens, and suppression audits) into jargon-free,
statistically honest plain-language summaries — always preserving uncertainty, ecologic
caveats, and exploratory vs. validated status.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _rr_phrase(rr: float, lo: Optional[float] = None, hi: Optional[float] = None) -> str:
    pct = abs(rr - 1.0) * 100.0
    if abs(rr - 1.0) < 0.01:
        core = "essentially no difference in rates (rate ratio ~1.00)"
    elif rr > 1.0:
        core = f"a {pct:.1f}% higher rate (rate ratio {rr:.2f})"
    else:
        core = f"a {pct:.1f}% lower rate (rate ratio {rr:.2f})"
    if lo is not None and hi is not None:
        crosses = (lo <= 1.0 <= hi)
        qual = " — however, the 90% uncertainty range crosses no-difference, so this could reflect chance" if crosses else ""
        return f"{core} (90% CI: {lo:.2f} to {hi:.2f}){qual}"
    return core


def summarize_plain_language(
    result: Dict[str, Any],
    *,
    topic: str = "Community health outcome",
    exposure_label: str = "a 10-percentage-point increase in the exposure",
    area_unit: str = "counties",
) -> Dict[str, Any]:
    """Generate a structured, jargon-free plain-language brief from a Layer A result dict."""
    bullets: List[str] = []
    caveats: List[str] = [
        "Area-level associations describe places, not individuals (avoid ecologic fallacy).",
    ]
    kind = "generic"

    # 1. Confounding screen result
    if "crude" in result and "adjusted" in result and "sign_flipped" in result:
        kind = "confounding_screen"
        c = result["crude"]
        a = result["adjusted"]
        n_obs = result.get("n_obs", "?")
        bullets.append(
            f"Across {n_obs} {area_unit}, before adjusting for other differences, {exposure_label} was linked to "
            f"{_rr_phrase(c['rr'], c.get('ci_lower'), c.get('ci_upper'))}."
        )
        confs = ", ".join(result.get("confounders") or [])
        bullets.append(
            f"After accounting for {confs}, the same difference corresponded to "
            f"{_rr_phrase(a['rr'], a.get('ci_lower'), a.get('ci_upper'))}."
        )
        if result.get("sign_flipped"):
            bullets.append(
                "Important: adjusting for demographics/urbanicity reversed the apparent direction of the association "
                "(a classic confounding / Simpson's-paradox pattern), so unadjusted rates would be misleading."
            )

    # 2. BYM2 disease map result
    elif "table" in result and "threshold" in result and "sigma" in result:
        kind = "disease_map"
        tab = result["table"]
        thr = float(result["threshold"])
        n_hi = int((tab["p_exceed"] >= 0.80).sum()) if hasattr(tab, "__getitem__") else 0
        n_tot = int(len(tab))
        bullets.append(
            f"Spatial smoothing across {n_tot} {area_unit} identified {n_hi} {area_unit} with at least an 80% "
            f"posterior probability of having rates more than {(thr - 1.0) * 100:.0f}% above the overall benchmark "
            f"(relative risk > {thr:g})."
        )
        if not result.get("validated", False):
            caveats.append("These smoothed intervals are labeled exploratory and should guide follow-up, not final policy.")

    # 3. Equity priority screen result
    elif "top_priority" in result and "threshold_used" in result:
        kind = "equity_priority_screen"
        n_tot = result.get("n_areas", 0)
        n_unrel = result.get("n_unreliable_high_cv", 0)
        top_unrel = result.get("top_k_unreliable_count", 0)
        bullets.append(
            f"Out of {n_tot} {area_unit}, priority rankings were ordered by the probability of exceeding the "
            f"benchmark ({result['threshold_used']}) rather than noisy point estimates alone."
        )
        if n_unrel > 0:
            bullets.append(
                f"Data-quality caution: {n_unrel} {area_unit} overall ({top_unrel} in the top priority list) have "
                f"high survey sampling error (CV > {result.get('max_cv_pct', 30):g}%) and should be verified with "
                "small-area smoothing before allocating resources."
            )

    # 4. Suppression audit result
    elif "overall" in result and "manski_rate_lower" in result.get("overall", {}):
        kind = "suppression_audit"
        ov = result["overall"]
        bullets.append(
            f"Small-cell privacy suppression affects {ov['n_suppressed']} of {ov['n_areas']} {area_unit} "
            f"({ov['suppression_area_pct']}% of areas, {ov['suppression_pop_pct']}% of population)."
        )
        bullets.append(
            f"Even under worst-case assumptions for suppressed cells (0 to {result.get('suppression_cap', 9)} events each), "
            f"the true aggregate rate lies between {ov['manski_rate_lower']} and {ov['manski_rate_upper']} "
            f"per {int(result.get('rate_multiplier', 100000)):,}."
        )

    # 5. Spatio-temporal BYM2 result
    elif "global_time_trend" in result:
        kind = "spatiotemporal_bym2"
        gt = result["global_time_trend"]
        bullets.append(
            f"Across {result.get('n_areas')} {area_unit} and {result.get('n_periods')} time periods, the overall "
            f"per-period trend showed {_rr_phrase(gt['rr_per_period'], gt.get('ci90_lower'), gt.get('ci90_upper'))}."
        )
        caveats.append("Spatio-temporal model intervals are currently exploratory.")

    else:
        bullets.append(f"Summary generated for {topic}; inspect underlying statistical tables for full estimates.")

    if result.get("validated") is True:
        status_line = "Validated method (finite-sample interval calibration verified)."
    else:
        status_line = "Exploratory diagnostic (interpret alongside uncertainty intervals and domain context)."

    md_lines = [
        f"## Plain-Language Summary: {topic}",
        "",
        f"- **Evidence status:** {status_line}",
    ]
    for b in bullets:
        md_lines.append(f"- {b}")
    md_lines.append("")
    md_lines.append("### Key Caveats")
    for c in caveats:
        md_lines.append(f"- {c}")

    return {
        "ok": True,
        "kind": kind,
        "topic": topic,
        "status": status_line,
        "bullets": bullets,
        "caveats": caveats,
        "markdown": "\n".join(md_lines) + "\n",
    }
