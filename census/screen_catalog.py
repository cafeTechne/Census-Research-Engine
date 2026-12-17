# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 291: Machine-readable catalog of pro-social Layer A small-area screens & diagnostics.

Provides discovery metadata (domain category, SE propagation mode, disclosure
safety, and callable resolution) for public-health, equity, environmental
justice, and community-resilience diagnostics in ``census``.
"""
from __future__ import annotations

import importlib
from typing import Any, Callable, Dict, List, Optional

PROSOCIAL_SCREEN_CATALOG: List[Dict[str, Any]] = [
    # Spatial & Epidemiological Modeling / Surveillance
    {"name": "spatiotemporal_bym2", "module": "census.spatiotemporal_bym2", "category": "epidemiology", "se_mode": "laplace_grid_mixture", "summary": "Knorr-Held Type I space-time BYM2 with grid-integrated hyperparameter uncertainty."},
    {"name": "disease_map_cv", "module": "census.disease_mapping", "category": "epidemiology", "se_mode": "spatial_block_cv", "summary": "BFS spatial block cross-validation for BYM2 disease maps."},
    {"name": "stabilize_rare_rates", "module": "census.rate_stabilizer", "category": "epidemiology", "se_mode": "empirical_bayes_ci", "summary": "Empirical-Bayes Poisson-Gamma & Beta-Binomial shrinkage for rare maternal/infant rates."},
    {"name": "excess_mortality_counterfactual", "module": "census.excess_mortality", "category": "epidemiology", "se_mode": "poisson_delta_ci", "summary": "Counterfactual excess deaths and population-attributable fraction vs. benchmark stratum."},
    {"name": "classify_hotspot_persistence", "module": "census.hotspot_persistence", "category": "epidemiology", "se_mode": "exceedance_probability", "summary": "Two-window BYM2 hotspot persistence classifier (persistent, emerging, improving, stable)."},
    {"name": "syndemic_cooccurrence_screen", "module": "census.syndemic_screen", "category": "epidemiology", "se_mode": "by_fdr_adjusted", "summary": "Multi-outcome deaths-of-despair syndemic overlap and BY-adjusted rank correlation."},
    {"name": "respiratory_burden_screen", "module": "census.respiratory_screen", "category": "environmental_health", "se_mode": "hc3_poisson_evalue", "summary": "Air-quality vs. respiratory mortality HC3 Poisson RR screen with VanderWeele-Ding E-values."},
    # Equity, Inequality & Poverty
    {"name": "erreygers_concentration_index", "module": "census.equity_diagnostics", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "Bounded Erreygers concentration index with 80-replicate SDR standard errors."},
    {"name": "equity_priority_screen", "module": "census.equity_diagnostics", "category": "equity", "se_mode": "exceedance_cv_gated", "summary": "Uncertainty-aware priority ranking gating noisy CV > 30% small areas."},
    {"name": "fgt_poverty_severity", "module": "census.poverty_severity", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "Foster-Greer-Thorbecke P0/P1/P2 poverty depth & severity from ACS C17002 brackets."},
    {"name": "atkinson_gini_equity", "module": "census.atkinson_equity", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "Population-weighted Gini & Atkinson inequality indices with SDR 90% CIs."},
    {"name": "inequality_convergence_test", "module": "census.inequality_trends", "category": "equity", "se_mode": "hc3_robust", "summary": "Two-period sigma-convergence & HC3 beta-convergence inequality tracker."},
    {"name": "real_purchasing_power_gap", "module": "census.real_income_gap", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "BEA-RPP adjusted real household income & hidden cost-of-living squeeze screen."},
    {"name": "tier_opportunity_comparison", "module": "census.mobility_gap", "category": "equity", "se_mode": "kruskal_by_fdr", "summary": "Urban/suburban/rural opportunity comparison with Kruskal-Wallis & BY-adjusted Mann-Whitney."},
    {"name": "education_equity_diagnostic", "module": "census.education_equity", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "Small-area educational attainment Theil inequality and P90-P10 bachelor's gap."},
    {"name": "youth_opportunity_index", "module": "census.youth_opportunity", "category": "equity", "se_mode": "acs_80_replicate_sdr", "summary": "Disconnected-youth, child poverty, broadband, and education opportunity index."},
    # Environmental Justice & Climate / Hazards
    {"name": "bivariate_ej_screen", "module": "census.ej_screen", "category": "environmental_justice", "se_mode": "bivariate_exceedance", "summary": "Joint dual-burden exceedance probability P(X > cX and Y > cY) with CV gating."},
    {"name": "ej_cumulative_burden_index", "module": "census.cumulative_burden", "category": "environmental_justice", "se_mode": "percentile_index", "summary": "CalEnviroScreen-style multiplicative Exposure x Population-Sensitivity index."},
    {"name": "heat_vulnerability_index", "module": "census.climate_vulnerability", "category": "environmental_justice", "se_mode": "acs_80_replicate_sdr", "summary": "Extreme-heat vulnerability index (elderly alone, poverty, pre-1980 housing, no vehicle)."},
    {"name": "lead_hazard_priority_screen", "module": "census.lead_hazard_screen", "category": "environmental_justice", "se_mode": "acs_80_replicate_sdr", "summary": "Childhood lead-paint remediation screen (pre-1980/1960 housing, under-6 pop, poverty)."},
    {"name": "evacuation_vulnerability_screen", "module": "census.evacuation_screen", "category": "environmental_justice", "se_mode": "acs_80_replicate_sdr", "summary": "Disaster-evacuation priority screen (no vehicle, mobile homes, elderly, disability, LEP)."},
    {"name": "build_svi_index", "module": "census.svi_builder", "category": "environmental_justice", "se_mode": "acs_80_replicate_sdr", "summary": "Transparent CDC-SVI-style 4-theme percentile vulnerability index with SDR bands."},
    # Healthcare, Housing, Infrastructure & Social Services
    {"name": "two_step_floating_catchment", "module": "census.spatial_access", "category": "access_infrastructure", "se_mode": "haversine_2sfca", "summary": "Two-step floating catchment area (2SFCA) healthcare & transit accessibility score."},
    {"name": "simulate_facility_closure", "module": "census.hospital_impact", "category": "access_infrastructure", "se_mode": "haversine_network", "summary": "Rural hospital closure travel-distance, new care desert, and neighbor surge simulator."},
    {"name": "workforce_shortage_screen", "module": "census.workforce_shortage", "category": "access_infrastructure", "se_mode": "hrsa_benchmark", "summary": "HRSA primary-care, mental-health, and dental FTE provider deficit screen."},
    {"name": "maternal_care_desert_screen", "module": "census.maternal_access", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Maternal & prenatal care desert priority screen with facility distance & SDR SEs."},
    {"name": "uninsured_outreach_screen", "module": "census.insurance_gap", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Uninsured & Medicaid outreach priority screen with exceedance probability & SDR SEs."},
    {"name": "housing_vulnerability_index", "module": "census.housing_vulnerability", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Housing cost-burden & displacement vulnerability index with SDR SEs."},
    {"name": "affordable_housing_deficit", "module": "census.housing_gap", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Affordable units per 100 low-income renter households & exact unit deficit estimator."},
    {"name": "telehealth_readiness_screen", "module": "census.digital_divide", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Broadband, device, elderly, and poverty telehealth-readiness gap screen."},
    {"name": "community_anchor_access_screen", "module": "census.community_anchor_access", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Public-library & community-anchor Haversine distance + broadband-desert screen."},
    {"name": "snap_participation_gap", "module": "census.food_access_gap", "category": "housing_community", "se_mode": "se_propagated_gap", "summary": "SNAP participation vs. poverty baseline under-enrollment gap diagnostic."},
    {"name": "childcare_burden_screen", "module": "census.childcare_burden", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Young-family childcare & housing burden priority screen with SDR SEs."},
    {"name": "disability_support_screen", "module": "census.disability_access", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Disability prevalence + mobility/broadband/poverty ADA outreach screen."},
    {"name": "language_access_screen", "module": "census.language_access", "category": "housing_community", "se_mode": "cv_gated", "summary": "Title VI limited-English-proficiency (LEP) safe-harbor translation priority screen."},
    {"name": "veteran_senior_need_screen", "module": "census.veteran_senior_need", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Veteran poverty/disability & senior living-alone VA/AAA outreach screen."},
    {"name": "transit_equity_screen", "module": "census.transit_equity", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Long-commute (>=60 min), zero-vehicle, and poverty transit-equity screen."},
    {"name": "essential_workforce_exposure_screen", "module": "census.workforce_exposure", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "High-contact/outdoor essential workforce + uninsured + crowding exposure screen."},
    {"name": "community_resilience_balance_sheet", "module": "census.community_resilience", "category": "housing_community", "se_mode": "asset_quadrant", "summary": "Asset-based protective-factors vs. vulnerability quadrant balance sheet."},
    {"name": "behavioral_health_desert_screen", "module": "census.behavioral_health_access", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "HRSA-style behavioral-health & mental-care desert priority screen with SDR SEs."},
    {"name": "dental_care_desert_screen", "module": "census.dental_access", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "HRSA-style dental-care shortage & oral-health outreach screen with SDR SEs."},
    {"name": "broadband_affordability_screen", "module": "census.broadband_affordability", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Broadband-affordability & Lifeline subsidy outreach screen with CV gating."},
    {"name": "telehealth_chronic_dual_gap_screen", "module": "census.telehealth_chronic_gap", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Chronic-disease burden + broadband + distance telehealth dual-gap screen."},
    {"name": "harm_reduction_priority_screen", "module": "census.harm_reduction_priority", "category": "epidemiology", "se_mode": "acs_80_replicate_sdr", "summary": "Overdose mortality + uninsurance + hospital-distance naloxone priority screen."},
    {"name": "commuter_burden_equity_screen", "module": "census.commuter_burden", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Transit-vs-auto commute-time penalty & zero-vehicle commuter equity screen."},
    {"name": "preschool_enrollment_gap_screen", "module": "census.preschool_access", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Early-childhood ages 3-4 preschool enrollment & Head Start priority screen."},
    {"name": "child_nutrition_cep_screen", "module": "census.child_nutrition_gap", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "USDA Community Eligibility Provision (CEP) universal school-meal screen."},
    {"name": "homeownership_equity_gap", "module": "census.homeownership_gap", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Homeownership gap & price-to-income affordability equity diagnostic."},
    {"name": "aging_in_place_vulnerability_screen", "module": "census.aging_in_place", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Senior aging-in-place vulnerability (alone, disability, pre-1980, no vehicle/broadband)."},
    {"name": "pharmacy_desert_screen", "module": "census.pharmacy_access", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Community pharmacy distance + chronic/elderly/no-vehicle desert screen."},
    {"name": "disaster_resilience_gap_screen", "module": "census.disaster_resilience_gap", "category": "environmental_justice", "se_mode": "acs_80_replicate_sdr", "summary": "Hazard exposure x renter/mobile-home/poverty disaster-resilience gap screen."},
    {"name": "energy_burden_liheap_screen", "module": "census.energy_burden", "category": "housing_community", "se_mode": "acs_80_replicate_sdr", "summary": "Household energy-burden & LIHEAP utility assistance priority screen."},
    {"name": "utility_infrastructure_screen", "module": "census.utility_vulnerability", "category": "access_infrastructure", "se_mode": "acs_80_replicate_sdr", "summary": "Plumbing, heating-fuel, and utility infrastructure vulnerability screen."},
    {"name": "hard_to_count_outreach_screen", "module": "census.hard_to_count", "category": "governance_qa", "se_mode": "acs_80_replicate_sdr", "summary": "Census hard-to-count (renter, multi-unit, LEP, poverty, no-broadband) outreach screen."},
    # Governance, Validation, Sensitivity & Communication
    {"name": "validate_analysis_frame", "module": "census.schema_validator", "category": "governance_qa", "se_mode": "preflight_audit", "summary": "Pre-flight FIPS padding, CT planning-region, sentinel, and negative-SE validator."},
    {"name": "check_vintage_alignment", "module": "census.vintage_checker", "category": "governance_qa", "se_mode": "preflight_audit", "summary": "Two-frame GEOID overlap and CT/SD/AK/VA historical boundary-shift checker."},
    {"name": "suppression_audit", "module": "census.suppression_audit", "category": "governance_qa", "se_mode": "manski_bounds", "summary": "Small-cell suppression audit with aggregate Manski [0, 9] worst-case bounds."},
    {"name": "format_disclosure_safe_table", "module": "census.disclosure_table", "category": "governance_qa", "se_mode": "primary_secondary_redaction", "summary": "Disclosure-safe Markdown/CSV formatter redacting counts 1-9 with secondary suppression."},
    {"name": "weighting_sensitivity", "module": "census.weighting_sensitivity", "category": "governance_qa", "se_mode": "hc3_robust", "summary": "Unweighted vs. population-weighted vs. IVW regression leverage comparator."},
    {"name": "urban_rural_effect_modification", "module": "census.urban_rural_gradient", "category": "governance_qa", "se_mode": "hc3_poisson_interaction", "summary": "Urban vs. rural slope divergence & ratio-of-RRs heterogeneity test."},
    {"name": "spatial_spillover_decomposition", "module": "census.spatial_spillover", "category": "governance_qa", "se_mode": "hc3_slx", "summary": "SLX own-area direct vs. queen-neighbor spatial lag spillover decomposition."},
    {"name": "adjust_multiplicity", "module": "census.multiplicity", "category": "governance_qa", "se_mode": "bh_by_holm", "summary": "Benjamini-Yekutieli, Benjamini-Hochberg, and Holm-Bonferroni multiplicity control."},
    {"name": "league_table_rank_intervals", "module": "census.rank_intervals", "category": "governance_qa", "se_mode": "parametric_mc_90", "summary": "Vectorized Monte Carlo 90% rank intervals for noisy small-area league tables."},
    {"name": "diff_results_bundles", "module": "census.bundle_diff", "category": "governance_qa", "se_mode": "sha256_audit", "summary": "Cryptographic SHA-256 diff & tamper verifier across results_bundle versions."},
    {"name": "summarize_plain_language", "module": "census.plain_language", "category": "governance_qa", "se_mode": "uncertainty_honest_text", "summary": "Jargon-free plain-language brief generator for community stakeholders."},
    {"name": "run_public_health_audit", "module": "census.public_health_audit", "category": "governance_qa", "se_mode": "end_to_end_pipeline", "summary": "End-to-end public-health audit chaining validation, suppression, confounding, and summary."},
]


def list_prosocial_screens(category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return catalog entries for pro-social Layer A screens, optionally filtered by category."""
    if category is None:
        return [dict(item) for item in PROSOCIAL_SCREEN_CATALOG]
    cat = category.strip().lower()
    return [dict(item) for item in PROSOCIAL_SCREEN_CATALOG if item["category"] == cat]


def get_prosocial_screen(name: str) -> Callable[..., Any]:
    """Resolve and return the callable for a named screen in the pro-social catalog."""
    for item in PROSOCIAL_SCREEN_CATALOG:
        if item["name"] == name:
            mod = importlib.import_module(item["module"])
            return getattr(mod, name)
    raise KeyError(f"unknown pro-social screen: {name!r}")
