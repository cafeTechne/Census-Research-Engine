# SPDX-License-Identifier: AGPL-3.0-or-later
"""Headless Census ACS data client and processing library."""

__version__ = "0.210.1"

from census.api import (
    DATASETS,
    GEO_LEVELS,
    CensusAPIClient,
    build_geo_params,
    fetch_census_data,
    infer_dataset,
)
from census.cache import QueryCache, default_cache_path, get_default_cache
from census.geo import (
    FIPS_MAPPING,
    STATE_FILES,
    STATE_MAPPING,
    add_geoid_column,
    build_geoid,
    counties_for_state,
    extract_state_abbr_from_filename,
    get_local_places_file,
    get_resource_path,
    load_places_from_local,
    load_zip2fips,
    resolve_zip,
    zctas_for_state,
)
from census.tables import (
    COMPARISON_PROFILE_TABLES,
    DATA_PROFILE_TABLES,
    DATASET_TABLES,
    SUBJECT_TABLES,
    VARIABLE_DEFINITIONS,
    get_variable_descriptions,
    default_metadata_file,
    load_table_catalog,
    load_table_universes,
    load_tables_from_local,
    load_variable_definitions,
    load_variable_metadata,
)
from census.export import (
    enhanced_melt,
    format_dataframe,
    handle_duplicate_columns,
    process_data_and_save,
    sanitize_filename,
    save_excel_workbook,
)
from census.stats import (
    add_reliability_columns,
    aggregate_columns,
    aggregate_estimates,
    calculate_cv,
    clean_census_sentinels,
    coefficient_of_variation,
    reliability_flag,
    standard_error,
    z_test,
)
from census.data_integrity import BundledDataIntegrityError
from census.inflation import (
    CPI_U_ANNUAL,
    DEFAULT_PRICE_INDEX,
    PRICE_INDEXES,
    PriceIndexUnavailable,
    adjust_inflation,
    boundary_shift_advisory,
    deflate_dataframe,
    home_value_advisory,
    load_price_index,
    price_index_info,
)
from census.metadata import (
    archived_vintages,
    available_vintages,
    describe_variable,
    latest_vintage,
    table_variables,
    vintage_groups,
    vintage_variables,
)
from census.concordance import (
    Concordance,
    apply_overrides,
    build_concordance,
    build_evidence,
    canonical_label,
    save_evidence,
    validate_all_crosswalks,
    validate_crosswalk_row,
)
from census.continuity import continuity_check
from census import errors
from census.panel import (
    build_tidy_panel,
    export_parquet,
    generate_codebook,
    make_slug_map,
)
from census.pipeline import (
    CONCORDANCE_MODES,
    OUTPUT_FORMATS,
    Entity,
    ResearchOptions,
    apply_concordance,
    build_entities,
    plan_extraction,
    prepare_frame,
    public_plan,
    resolve_metadata,
    run_batch,
)

from census.pipeline import (
    REPLAY_SCHEMA_VERSION,
    diff_frames,
    expand_states,
    file_sha256,
    is_nationwide,
    replay_extraction,
)
from census.inflation import C_CPI_U, provisional_advisory, provisional_years
from census.concordance import RULE_COLUMNS, build_rule_evidence, load_rules, rules_path, validate_rule_row
from census.review import draft_rule_override, record_rule_review
from census.variance import (
    DerivedEstimate,
    REPLICATE_COLUMNS,
    REPLICATE_COUNT,
    Z90,
    derived_from_replicates,
    moe_to_se,
    replicate_moe,
    replicate_se,
    replicate_variance,
    se_to_moe,
)
from census.derived import (
    METHOD_SCALE,
    derive_columns,
    difference,
    percent_change,
    product,
    proportion,
    ratio,
    scale,
    subset_relationship,
    sum_estimates,
)
from census.multitest import adjust_pvalues, batch_z_test
from census.aggregate import NonAdditiveError, aggregate_geographies, aggregate_then_derive
from census.replicate import (
    VREDownloadError,
    fetch_vre,
    read_vre_csv,
    replicate_apply,
    replicate_difference,
    replicate_proportion,
    replicate_ratio,
    replicate_sum,
    verify_published_moe,
    vre_availability,
    vre_available,
    vre_tables,
)
from census.medians import (
    distribution_brackets,
    median_for_group,
    median_for_rows,
    median_from_distribution,
    median_moe_approximate,
    median_moe_replicates,
)
from census.geo_crosswalk import apportion, harmonize_panel, tract_crosswalk, tract_vintage

from census.results import CorrelationResult, ModelResult, SmallAreaResult
from census.analysis import analysis_frame, attach_replicates, coverage_report
from census.segregation import segregation_indices, segregation_replicate
from census.rate_smoothing import eb_poisson_gamma
from census.models import fit_eiv, fit_replicate, regression_calibration, reliability_screen, simex
from census.sae import fay_herriot, fh_regression
from census.planning import aggregation_forecast, minimum_detectable_difference, reliability_profile
from census.trends import linear_trend_test, overlap_design_check
from census.correlation import correlation_matrix
from census.report_tables import compile_latex_pdf, lint_latex, results_bundle, verify_bundle
from census.standardize import confounding_adjustment_screen, indirect_standardize
from census.manifest import create_manifest, label_exploratory, manifest_hash, methods_section, run_manifest, validate_manifest
from census.models import INTERVAL_TARGETS
from census.boundaries import equal_area_crs, get_boundaries, join_boundaries, write_geo
from census.maps import choropleth, class_separability, significance_map, uncertainty_map
from census.spatial import local_morans, morans_i, spatial_regression, spatial_weights
from census.sae_spatial import spatial_fay_herriot
from census.block_weights import tract_weights
from census.custom_areas import aggregate_custom_areas, allocate_units, read_areas
from census.errata import errata_for, errata_summary
from census.pums import crosstab, fetch_pums, pums_regression, read_pums_csv, tabulate
from census.multilevel import fit_multilevel
from census.did import difference_in_differences
from census.rpp import adjust_for_place, adjust_for_place_and_time
from census.web_maps import web_choropleth
from census.api import PRODUCTS, dataset_for_product, dataset_product

from census.inequality import ridits, slope_index, concentration_index, inequality_replicate
from census.standardize import indirect_standardize

__all__ = [
    "ridits", "slope_index", "concentration_index", "inequality_replicate", "indirect_standardize",
    # api
    "CensusAPIClient",
    "fetch_census_data",
    "infer_dataset",
    "build_geo_params",
    "DATASETS",
    "GEO_LEVELS",
    # cache
    "QueryCache",
    "default_cache_path",
    "get_default_cache",
    # geo
    "STATE_FILES",
    "STATE_MAPPING",
    "FIPS_MAPPING",
    "extract_state_abbr_from_filename",
    "get_local_places_file",
    "get_resource_path",
    "load_places_from_local",
    "add_geoid_column",
    "build_geoid",
    "load_zip2fips",
    "resolve_zip",
    "zctas_for_state",
    "counties_for_state",
    # tables
    "VARIABLE_DEFINITIONS",
    "DATA_PROFILE_TABLES",
    "SUBJECT_TABLES",
    "COMPARISON_PROFILE_TABLES",
    "DATASET_TABLES",
    "load_tables_from_local",
    "load_variable_definitions",
    "load_variable_metadata",
    "load_table_universes",
    "load_table_catalog",
    "default_metadata_file",
    "get_variable_descriptions",
    # export
    "format_dataframe",
    "handle_duplicate_columns",
    "enhanced_melt",
    "sanitize_filename",
    "process_data_and_save",
    "save_excel_workbook",
    # stats
    "standard_error",
    "coefficient_of_variation",
    "reliability_flag",
    "calculate_cv",
    "z_test",
    "aggregate_estimates",
    "aggregate_columns",
    "add_reliability_columns",
    "clean_census_sentinels",
    # inflation
    "CPI_U_ANNUAL",
    "adjust_inflation",
    "deflate_dataframe",
    "boundary_shift_advisory",
    "home_value_advisory",
    "DEFAULT_PRICE_INDEX",
    "PRICE_INDEXES",
    "PriceIndexUnavailable",
    "BundledDataIntegrityError",
    "load_price_index",
    "price_index_info",
    # metadata
    "archived_vintages",
    "available_vintages",
    "describe_variable",
    "latest_vintage",
    "table_variables",
    "vintage_groups",
    "vintage_variables",
    # concordance
    "Concordance",
    "apply_overrides",
    "build_concordance",
    "build_evidence",
    "canonical_label",
    "save_evidence",
    "validate_all_crosswalks",
    "validate_crosswalk_row",
    "continuity_check",
    "errors",
    # panel
    "build_tidy_panel",
    "generate_codebook",
    "make_slug_map",
    "export_parquet",
    # pipeline
    "OUTPUT_FORMATS",
    "CONCORDANCE_MODES",
    "apply_concordance",
    "plan_extraction",
    "public_plan",
    "Entity",
    "ResearchOptions",
    "build_entities",
    "prepare_frame",
    "resolve_metadata",
    "run_batch",
    # pipeline: nationwide and replay
    "REPLAY_SCHEMA_VERSION",
    "diff_frames",
    "expand_states",
    "file_sha256",
    "is_nationwide",
    "replay_extraction",
    # price indexes
    "C_CPI_U",
    "provisional_advisory",
    "provisional_years",
    # concordance rules
    "RULE_COLUMNS",
    "build_rule_evidence",
    "load_rules",
    "rules_path",
    "validate_rule_row",
    "draft_rule_override",
    "record_rule_review",
    # variance and derived estimates
    "DerivedEstimate",
    "REPLICATE_COLUMNS",
    "REPLICATE_COUNT",
    "Z90",
    "derived_from_replicates",
    "moe_to_se",
    "replicate_moe",
    "replicate_se",
    "replicate_variance",
    "se_to_moe",
    "METHOD_SCALE",
    "derive_columns",
    "difference",
    "percent_change",
    "product",
    "proportion",
    "ratio",
    "scale",
    "subset_relationship",
    "sum_estimates",
    # multiple comparisons
    "adjust_pvalues",
    "batch_z_test",
    # aggregation
    "NonAdditiveError",
    "aggregate_geographies",
    "aggregate_then_derive",
    # replicate tables
    "VREDownloadError",
    "fetch_vre",
    "read_vre_csv",
    "replicate_apply",
    "replicate_difference",
    "replicate_proportion",
    "replicate_ratio",
    "replicate_sum",
    "verify_published_moe",
    "vre_availability",
    "vre_available",
    "vre_tables",
    # medians
    "distribution_brackets",
    "median_for_group",
    "median_for_rows",
    "median_from_distribution",
    "median_moe_approximate",
    "median_moe_replicates",
    # tract crosswalk
    "apportion",
    "harmonize_panel",
    "tract_crosswalk",
    "tract_vintage",
    # Round 8: inference
    "CorrelationResult",
    "ModelResult",
    "SmallAreaResult",
    "analysis_frame",
    "attach_replicates",
    "coverage_report",
    "fit_replicate",
    "eb_poisson_gamma",
    "segregation_indices",
    "segregation_replicate",
    "regression_calibration",
    "fit_eiv",
    "reliability_screen",
    "simex",
    "fay_herriot",
    "fh_regression",
    "aggregation_forecast",
    "minimum_detectable_difference",
    "reliability_profile",
    "linear_trend_test",
    "overlap_design_check",
    "correlation_matrix",
    "results_bundle",
    "create_manifest",
    "label_exploratory",
    "manifest_hash",
    "methods_section",
    "run_manifest",
    "validate_manifest",
    "INTERVAL_TARGETS",
    # Round 9: geography, maps, spatial
    "equal_area_crs",
    "get_boundaries",
    "join_boundaries",
    "write_geo",
    "choropleth",
    "class_separability",
    "significance_map",
    "uncertainty_map",
    "local_morans",
    "morans_i",
    "spatial_regression",
    "spatial_weights",
    "spatial_fay_herriot",
    "tract_weights",
    "aggregate_custom_areas",
    "allocate_units",
    "read_areas",
    "errata_for",
    "errata_summary",
    # Round 10: microdata, 1-year, designs, places
    "crosstab",
    "fetch_pums",
    "pums_regression",
    "read_pums_csv",
    "tabulate",
    "fit_multilevel",
    "difference_in_differences",
    "adjust_for_place",
    "adjust_for_place_and_time",
    "web_choropleth",
    "side_by_side_choropleth",
    "ct_county_planning_region_crosswalk",
    "harmonize_ct_county_counts",
    "spatiotemporal_bym2",
    "disease_map_cv",
    "erreygers_concentration_index",
    "equity_priority_screen",
    "suppression_audit",
    "summarize_plain_language",
    "validate_analysis_frame",
    "bivariate_ej_screen",
    "weighting_sensitivity",
    "diff_results_bundles",
    "adjust_multiplicity",
    "urban_rural_effect_modification",
    "fgt_poverty_severity",
    "excess_mortality_counterfactual",
    "housing_vulnerability_index",
    "spatial_spillover_decomposition",
    "stabilize_rare_rates",
    "run_public_health_audit",
    "telehealth_readiness_screen",
    "snap_participation_gap",
    "two_step_floating_catchment",
    "heat_vulnerability_index",
    "disability_support_screen",
    "education_equity_diagnostic",
    "childcare_burden_screen",
    "inequality_convergence_test",
    "language_access_screen",
    "community_resilience_balance_sheet",
    "uninsured_outreach_screen",
    "classify_hotspot_persistence",
    "transit_equity_screen",
    "league_table_rank_intervals",
    "ej_cumulative_burden_index",
    "veteran_senior_need_screen",
    "format_disclosure_safe_table",
    "atkinson_gini_equity",
    "syndemic_cooccurrence_screen",
    "youth_opportunity_index",
    "check_vintage_alignment",
    "affordable_housing_deficit",
    "workforce_shortage_screen",
    "tier_opportunity_comparison",
    "respiratory_burden_screen",
    "maternal_care_desert_screen",
    "simulate_facility_closure",
    "real_purchasing_power_gap",
    "build_svi_index",
    "lead_hazard_priority_screen",
    "evacuation_vulnerability_screen",
    "essential_workforce_exposure_screen",
    "community_anchor_access_screen",
    "list_prosocial_screens",
    "get_prosocial_screen",
    "broadband_affordability_screen",
    "utility_infrastructure_screen",
    "behavioral_health_desert_screen",
    "energy_burden_liheap_screen",
    "hard_to_count_outreach_screen",
    "spatial_theil_decomposition",
    "pharmacy_desert_screen",
    "child_nutrition_cep_screen",
    "disaster_resilience_gap_screen",
    "displacement_pressure_screen",
    "dental_care_desert_screen",
    "homeownership_equity_gap",
    "commuter_burden_equity_screen",
    "aging_in_place_vulnerability_screen",
    "telehealth_chronic_dual_gap_screen",
    "preschool_enrollment_gap_screen",
    "harm_reduction_priority_screen",
    "lint_latex",
    "compile_latex_pdf",
    "PRODUCTS",
    "dataset_for_product",
    "dataset_product",
]

from census.geo_crosswalk import (  # noqa: E402
    ct_county_planning_region_crosswalk,
    harmonize_ct_county_counts,
)
from census.atkinson_equity import atkinson_gini_equity  # noqa: E402
from census.bundle_diff import diff_results_bundles  # noqa: E402
from census.childcare_burden import childcare_burden_screen  # noqa: E402
from census.climate_vulnerability import heat_vulnerability_index  # noqa: E402
from census.community_resilience import community_resilience_balance_sheet  # noqa: E402
from census.cumulative_burden import ej_cumulative_burden_index  # noqa: E402
from census.rank_intervals import league_table_rank_intervals  # noqa: E402
from census.inequality_trends import inequality_convergence_test  # noqa: E402
from census.language_access import language_access_screen  # noqa: E402
from census.mobility_gap import tier_opportunity_comparison  # noqa: E402
from census.respiratory_screen import respiratory_burden_screen  # noqa: E402
from census.maternal_access import maternal_care_desert_screen  # noqa: E402
from census.hospital_impact import simulate_facility_closure  # noqa: E402
from census.real_income_gap import real_purchasing_power_gap  # noqa: E402
from census.svi_builder import build_svi_index  # noqa: E402
from census.lead_hazard_screen import lead_hazard_priority_screen  # noqa: E402
from census.evacuation_screen import evacuation_vulnerability_screen  # noqa: E402
from census.workforce_exposure import essential_workforce_exposure_screen  # noqa: E402
from census.community_anchor_access import community_anchor_access_screen  # noqa: E402
from census.screen_catalog import get_prosocial_screen, list_prosocial_screens  # noqa: E402
from census.broadband_affordability import broadband_affordability_screen  # noqa: E402
from census.utility_vulnerability import utility_infrastructure_screen  # noqa: E402
from census.behavioral_health_access import behavioral_health_desert_screen  # noqa: E402
from census.energy_burden import energy_burden_liheap_screen  # noqa: E402
from census.hard_to_count import hard_to_count_outreach_screen  # noqa: E402
from census.spatial_theil import spatial_theil_decomposition  # noqa: E402
from census.pharmacy_access import pharmacy_desert_screen  # noqa: E402
from census.child_nutrition_gap import child_nutrition_cep_screen  # noqa: E402
from census.disaster_resilience_gap import disaster_resilience_gap_screen  # noqa: E402
from census.displacement_pressure import displacement_pressure_screen  # noqa: E402
from census.dental_access import dental_care_desert_screen  # noqa: E402
from census.homeownership_gap import homeownership_equity_gap  # noqa: E402
from census.commuter_burden import commuter_burden_equity_screen  # noqa: E402
from census.aging_in_place import aging_in_place_vulnerability_screen  # noqa: E402
from census.telehealth_chronic_gap import telehealth_chronic_dual_gap_screen  # noqa: E402
from census.preschool_access import preschool_enrollment_gap_screen  # noqa: E402
from census.harm_reduction_priority import harm_reduction_priority_screen  # noqa: E402
from census.digital_divide import telehealth_readiness_screen  # noqa: E402
from census.disability_access import disability_support_screen  # noqa: E402
from census.disclosure_table import format_disclosure_safe_table  # noqa: E402
from census.veteran_senior_need import veteran_senior_need_screen  # noqa: E402
from census.vintage_checker import check_vintage_alignment  # noqa: E402
from census.education_equity import education_equity_diagnostic  # noqa: E402
from census.disease_mapping import disease_map_cv  # noqa: E402
from census.public_health_audit import run_public_health_audit  # noqa: E402
from census.ej_screen import bivariate_ej_screen  # noqa: E402
from census.excess_mortality import excess_mortality_counterfactual  # noqa: E402
from census.food_access_gap import snap_participation_gap  # noqa: E402
from census.housing_gap import affordable_housing_deficit  # noqa: E402
from census.housing_vulnerability import housing_vulnerability_index  # noqa: E402
from census.workforce_shortage import workforce_shortage_screen  # noqa: E402
from census.hotspot_persistence import classify_hotspot_persistence  # noqa: E402
from census.insurance_gap import uninsured_outreach_screen  # noqa: E402
from census.spatial_access import two_step_floating_catchment  # noqa: E402
from census.spatial_spillover import spatial_spillover_decomposition  # noqa: E402
from census.multiplicity import adjust_multiplicity  # noqa: E402
from census.poverty_severity import fgt_poverty_severity  # noqa: E402
from census.urban_rural_gradient import urban_rural_effect_modification  # noqa: E402
from census.weighting_sensitivity import weighting_sensitivity  # noqa: E402
from census.equity_diagnostics import (  # noqa: E402
    equity_priority_screen,
    erreygers_concentration_index,
)
from census.plain_language import summarize_plain_language  # noqa: E402
from census.rate_stabilizer import stabilize_rare_rates  # noqa: E402
from census.report_tables import compile_latex_pdf, lint_latex  # noqa: E402
from census.schema_validator import validate_analysis_frame  # noqa: E402
from census.spatiotemporal_bym2 import spatiotemporal_bym2  # noqa: E402
from census.suppression_audit import suppression_audit  # noqa: E402
from census.syndemic_screen import syndemic_cooccurrence_screen  # noqa: E402
from census.transit_equity import transit_equity_screen  # noqa: E402
from census.youth_opportunity import youth_opportunity_index  # noqa: E402
from census.web_maps import side_by_side_choropleth  # noqa: E402
