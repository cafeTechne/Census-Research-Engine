# SPDX-License-Identifier: AGPL-3.0-or-later
"""Census Research Engine: MCP server.

Exposes discovery, extraction, cross-vintage concordance review, and research
statistics tools over the Model Context Protocol. The server instructions and
``get_research_protocol`` tell agents how to plan extractions and how to draft
and independently review concordance overrides (docs/agent_protocol.md).
"""

import os
from typing import Any, Dict, List, Optional, Union

from mcp.server.fastmcp import FastMCP
import pandas as pd

from census import (
    DATASET_TABLES,
    PRICE_INDEXES,
    STATE_MAPPING,
    CensusAPIClient,
    PriceIndexUnavailable,
    ResearchOptions,
    add_geoid_column,
    add_reliability_columns,
    archived_vintages,
    available_vintages,
    build_concordance,
    build_entities,
    clean_census_sentinels,
    counties_for_state,
    errors,
    get_default_cache,
    get_local_places_file,
    infer_dataset,
    latest_vintage,
    load_places_from_local,
    is_nationwide,
    load_price_index,
    provisional_advisory,
    load_table_catalog,
    plan_extraction as _plan_extraction,
    price_index_info,
    public_plan,
    resolve_metadata,
    resolve_zip,
    run_batch,
    table_variables,
    validate_all_crosswalks,
    z_test,
    zctas_for_state,
)
from census import adjust_inflation as _adjust_inflation
from census import apply_overrides
from census import calculate_cv as _calculate_cv
from census import describe_variable as _describe_variable
from census import generate_codebook as _generate_codebook
from census.concordance import BLOCKING_KINDS
from census.data_integrity import BundledDataIntegrityError, integrity_error_result, integrity_errors
from census.decennial import DISCLOSURE_AVOIDANCE_ADVISORY, is_decennial, uncertainty_record
from census.metadata import preflight_archives, table_universe
from census.panel import IDENTIFIER_COLUMNS, describe_columns
from census.review import draft_override, record_override
from census.stats import acs_overlap_years
from census import mcp_profiles, recipes, workflows, workflows_geo, workflows_inference, workflows_microdata, workflows_screens, workflows_verification

from census.env import load_environment

load_environment()

ROOT = os.path.dirname(os.path.abspath(__file__))
PROTOCOL_PATH = os.path.join(ROOT, "docs", "agent_protocol.md")

from census.mcp_instructions import INSTRUCTIONS, _INSTR_HEAD, _INSTR_MID, _INSTR_TAIL, _RULES_A, _RULES_B  # noqa: E402


mcp = FastMCP("US-Census-ACS-Downloader", instructions=INSTRUCTIONS)


from census.references import attributed  # noqa: E402


def _tool(fn: Any) -> Any:
    """Register ``fn`` as an MCP tool behind the one integrity boundary: a
    bundled data/metadata checksum failure anywhere below returns
    BUNDLED_DATA_INTEGRITY instead of escaping or being misreported."""
    mcp.tool()(integrity_errors(attributed(fn)))  # successful results carry method_sources (Round 88)
    return fn


def _default_year(dataset: str = "acs5") -> int:
    return latest_vintage(dataset) or 2024


def _client(use_cache: bool = True) -> CensusAPIClient:
    return CensusAPIClient(cache=get_default_cache() if use_cache else None)


def _options(**kwargs: Any) -> ResearchOptions:
    return ResearchOptions(**{k: v for k, v in kwargs.items() if v is not None})


def _entities_for(
    geo_level: str,
    state_code: Optional[str],
    place_codes: Optional[List[str]],
    county_codes: Optional[List[str]],
    zcta_codes: Optional[List[str]],
    msa_codes: Optional[List[str]],
    include_pr: bool = False,
) -> Any:
    codes: Optional[List[str]] = None
    names: Dict[str, str] = {}
    if geo_level == "place":
        codes = place_codes
        places_file = None if is_nationwide(state_code) else get_local_places_file(state_code or "")
        if places_file and os.path.exists(places_file):
            names = {p[1]: p[2] for p in load_places_from_local(places_file)}
    elif geo_level in ("county", "tract", "block"):
        codes = county_codes
    elif geo_level == "zcta":
        codes = zcta_codes
    elif geo_level == "msa":
        codes = msa_codes
    return build_entities(geo_level, state_code, codes, names, include_pr=include_pr)


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


@_tool
def get_research_protocol() -> Dict[str, Any]:
    """Return the full agent protocol: extraction workflow, concordance modes,
    issue kinds, the draft/independent-review process for overrides and rules,
    derived statistics (approximate vs replicate MOEs, medians, multiple
    comparisons), geography changes, and validation against Census values."""
    with open(PROTOCOL_PATH, encoding="utf-8") as f:
        protocol = f.read()
    rules_path = os.path.join(ROOT, "docs", "rule_overrides.md")
    rules = ""
    if os.path.exists(rules_path):
        with open(rules_path, encoding="utf-8") as f:
            rules = f.read()
    return {"path": PROTOCOL_PATH, "protocol": protocol, "rule_overrides": rules}


# ---------------------------------------------------------------------------
# Discovery tools
# ---------------------------------------------------------------------------


@_tool
def list_states() -> List[Dict[str, str]]:
    """List all supported US states and territories with their 2-digit FIPS codes."""
    return [
        {"state_code": code, "state_name": name}
        for code, name in sorted(STATE_MAPPING.items(), key=lambda x: x[1])
    ]


@_tool
@integrity_errors
def list_vintages(dataset: str = "acs5", refresh: bool = False) -> Dict[str, Any]:
    """List ACS 5-year release years available for a dataset.

    Args:
        dataset: 'acs5' (detailed), 'profile', 'subject', or 'cprofile'.
        refresh: Also query the live Census API catalog for releases newer than
            the offline metadata archive.
    """
    years = available_vintages(dataset, _client() if refresh else None, refresh)
    return {
        "dataset": dataset,
        "years": years,
        "archived_years": archived_vintages(dataset),
        "not_in_archive": sorted(set(years) - set(archived_vintages(dataset))),
    }


@_tool
def list_places(
    state_code: str, search: str = "", limit: int = 100
) -> List[Dict[str, str]]:
    """List incorporated places, cities, towns, and CDPs for a state FIPS code.

    Args:
        state_code: 2-digit state FIPS code (e.g. '36' for New York, '48' for Texas).
        search: Optional substring query to filter place names (case-insensitive).
        limit: Maximum number of places to return (default: 100).
    """
    places_file = get_local_places_file(state_code)
    if not places_file or not os.path.exists(places_file):
        return []
    results: List[Dict[str, str]] = []
    query = search.strip().lower()
    for p in load_places_from_local(places_file):
        if not query or query in p[2].lower():
            results.append(
                {
                    "state_code": p[0],
                    "place_code": p[1],
                    "place_name": p[2],
                    "place_type": p[3],
                    "counties": p[4],
                    "geoid": f"{p[0]}{p[1]}",
                }
            )
            if len(results) >= limit:
                break
    return results


@_tool
def list_counties(state_code: str, year: Optional[int] = None) -> List[Dict[str, str]]:
    """List counties (name + 3-digit FIPS + 5-digit GEOID) in a state.

    Uses the Census API; falls back to county codes from zip2fips.json offline.
    """
    rows = _client().list_geographies(year or _default_year(), "county", state_code=state_code)
    if rows:
        return sorted(
            (
                {
                    "county_code": r.get("county", ""),
                    "county_name": r.get("NAME", ""),
                    "geoid": f"{r.get('state', '')}{r.get('county', '')}",
                }
                for r in rows
            ),
            key=lambda r: r["county_code"],
        )
    return [
        {"county_code": c, "county_name": "", "geoid": f"{state_code}{c}"}
        for c in counties_for_state(state_code)
    ]


@_tool
def list_tracts(
    state_code: str, county_code: str, year: Optional[int] = None
) -> Dict[str, Any]:
    """List all Census tracts (summary level 140) in a county with 11-digit GEOIDs.

    Args:
        state_code: 2-digit state FIPS (e.g. '36').
        county_code: 3-digit county FIPS (e.g. '061' for New York County).
        year: ACS release; 2020+ uses 2020 Census tracts, 2019 and earlier 2010 tracts.
    """
    year = year or _default_year()
    client = _client()
    rows = client.list_geographies(year, "tract", state_code=state_code, county_code=county_code)
    if not rows:
        return errors.error_result(
            errors.API_HTTP_ERROR, client.last_error or "No tracts returned.", tracts=[]
        )
    tracts = sorted(
        (
            {
                "tract_code": r.get("tract", ""),
                "name": r.get("NAME", ""),
                "geoid": f"{r.get('state', '')}{r.get('county', '')}{r.get('tract', '')}",
            }
            for r in rows
        ),
        key=lambda r: r["geoid"],
    )
    return {
        "success": True,
        "state_code": state_code,
        "county_code": county_code,
        "year": year,
        "tract_count": len(tracts),
        "tracts": tracts,
    }


@_tool
def list_zctas(
    state_code: Optional[str] = None,
    county_code: Optional[str] = None,
    zip_code: Optional[str] = None,
    limit: int = 500,
) -> Dict[str, Any]:
    """List ZIP Code Tabulation Areas in a state/county, or resolve a ZIP code.

    Uses the bundled zip2fips.json crosswalk (ZIP -> primary county).

    Args:
        state_code: 2-digit state FIPS (e.g. '48').
        county_code: Optional 3-digit county FIPS to narrow results.
        zip_code: Resolve a single 5-digit ZIP to its state/county instead.
        limit: Maximum ZCTAs returned (default 500).
    """
    if zip_code:
        resolved = resolve_zip(zip_code)
        if not resolved:
            return errors.error_result(errors.INVALID_INPUT, f"ZIP code {zip_code} not found.")
        return {"success": True, "resolved": resolved}
    if not state_code:
        return errors.error_result(errors.INVALID_INPUT, "Provide state_code or zip_code.")
    zctas = zctas_for_state(state_code, county_code)
    return {
        "success": True,
        "state_code": state_code,
        "county_code": county_code,
        "zcta_count": len(zctas),
        "zctas": zctas[:limit],
        "has_more": len(zctas) > limit,
        "note": "ZIP codes are USPS routes; ZCTAs approximate them. PO-box-only "
        "ZIPs have no ZCTA and return no Census data.",
    }


@_tool
@integrity_errors
def search_tables(
    query: str, limit: int = 25, year: Optional[int] = None, dataset: Optional[str] = None
) -> Union[List[Dict[str, str]], Dict[str, Any]]:
    """Search ACS 5-year tables (detailed, data profile, subject, comparison profile)
    by code or keyword.

    Args:
        query: Table code (e.g. 'B01001', 'DP03', 'S1701') or keyword (e.g. 'poverty').
        limit: Maximum number of matching tables to return (default: 25).
        year: Release to search (default: latest archived release).
        dataset: Search one dataset only, e.g. 'dec/dhc' or 'dec/pl' (2020 Census).
    """
    all_tables: Dict[str, str] = {}
    for ds in (dataset,) if dataset else ("acs5", "profile", "subject", "cprofile"):
        catalog = load_table_catalog(ds, year) or DATASET_TABLES.get(ds, {})
        all_tables.update(catalog)
    q = query.strip().lower()
    matches: List[Dict[str, str]] = []
    for code, desc in sorted(all_tables.items()):
        if q in code.lower() or q in desc.lower():
            matches.append({"table_code": code, "description": desc, "dataset": dataset or infer_dataset(code)})
            if len(matches) >= limit:
                break
    return matches


@_tool
@integrity_errors
def list_variables(
    table_code: str, year: Optional[int] = None, limit: int = 50, dataset: Optional[str] = None
) -> Dict[str, Any]:
    """List a table's variables and labels for one release.

    Args:
        table_code: ACS table code (e.g. 'B01001', 'DP02'), or a 2020 Census table
            with dataset='dec/dhc' / 'dec/pl' (e.g. 'P12').
        year: Release year (default: latest archived). Labels and codes differ
            between releases.
        limit: Maximum variables returned (default 50).
        dataset: Override the inferred endpoint (e.g. 'dec/dhc').
    """
    dataset = dataset or infer_dataset(table_code)
    year = year or _default_year(dataset)
    variables, source = table_variables(table_code, dataset, year, _client())
    items = sorted(variables.items())
    return {
        "table_code": table_code,
        "dataset": dataset,
        "year": year,
        "metadata_source": source,
        "universe": table_universe(table_code, dataset, year),
        "total_variables": len(items),
        "variables": [{"code": c, "label": m["label"]} for c, m in items[:limit]],
        "has_more": len(items) > limit,
    }


@_tool
@integrity_errors
def describe_variable(code: str, year: Optional[int] = None, dataset: Optional[str] = None) -> Dict[str, Any]:
    """Label, concept, table, and universe for one variable code in one release.

    Use this to confirm what a code means in each year before pooling years.

    Args:
        code: Variable code (e.g. 'DP02_0016PE', 'B19013_001E', or a 2020 Census
            count such as 'P12_002N').
        year: Release year (default: latest archived).
        dataset: Override the inferred endpoint ('dec/dhc' or 'dec/pl' for the 2020
            Census; '<code>N' codes default to 'dec/dhc').
    """
    return _describe_variable(code, year, dataset=dataset, client=_client())


# ---------------------------------------------------------------------------
# Data tools
# ---------------------------------------------------------------------------


@_tool
@integrity_errors
def fetch_table_data(
    year: int,
    state_code: Optional[str],
    table_code: str,
    geo_level: str = "place",
    place_code: Optional[str] = None,
    county_code: Optional[str] = None,
    tract_code: Optional[str] = None,
    zcta_code: Optional[str] = None,
    msa_code: Optional[str] = None,
    dataset: Optional[str] = None,
    compute_reliability: bool = False,
    clean_sentinels: bool = True,
    use_cache: bool = True,
    max_rows: int = 500,
) -> Dict[str, Any]:
    """Fetch one release of a table for one geography, with that release's labels.

    Single-year, so no concordance checks apply. To compare years, use
    plan_extraction and batch_download.

    Args:
        year: ACS 5-year end-year (e.g. 2022).
        state_code: 2-digit state FIPS code (e.g. '36'); not needed for 'us'/'msa'.
        table_code: Detailed ('B01001'), data profile ('DP03'), subject ('S1701')
            or comparison profile ('CP03') table code.
        geo_level: 'us', 'state', 'county', 'tract', 'place', 'zcta', or 'msa' ('block'
            with dataset='dec/pl', one state and county).
        place_code: Required if geo_level is 'place' (e.g. '51000' for New York city).
        county_code: County FIPS for 'county'/'tract' levels (default '*' = all).
        tract_code: Optional 6-digit tract code (default all tracts).
        zcta_code: ZCTA(s) for 'zcta' level, comma-separated (default '*').
        msa_code: CBSA code(s) for 'msa' level (default '*').
        dataset: 'acs5', 'profile', 'subject' or 'cprofile' (inferred if omitted), or the
            2020 Census 'dec/dhc' / 'dec/pl' (counts: no MOE; see `uncertainty`).
        compute_reliability: Add standard error, CV % and reliability columns.
        clean_sentinels: Replace Census jam values (-666666666 etc.) with null.
        use_cache: Read/write the local SQLite query cache.
        max_rows: Maximum rows returned in 'data' (default 500).
    """
    preflight_archives(dataset or infer_dataset(table_code), [year])
    client = _client(use_cache)
    try:
        raw_data = client.fetch(
            year=year,
            state_code=state_code,
            table_code=table_code,
            geo_level=geo_level,
            place_code=place_code,
            county_code=county_code,
            tract_code=tract_code,
            zcta_code=zcta_code,
            msa_code=msa_code,
            dataset=dataset,
        )
    except ValueError as exc:
        return errors.error_result(errors.INVALID_GEO_LEVEL, str(exc), data=[])

    if not raw_data or len(raw_data) < 2:
        code = errors.API_HTTP_ERROR if client.last_error else errors.NO_DATA
        return errors.error_result(
            code,
            f"No data returned for year {year}, table {table_code}, {geo_level} level. "
            f"{client.last_error or ''}".strip(),
            data=[],
        )

    dataset = dataset or infer_dataset(table_code)
    df = pd.DataFrame(raw_data[1:], columns=raw_data[0])
    df = df.loc[:, ~df.columns.duplicated()]  # NAME appears twice in group() calls
    df = add_geoid_column(df, geo_level)
    if clean_sentinels:
        df = clean_census_sentinels(df)
    if compute_reliability:
        df = add_reliability_columns(df)

    metadata = resolve_metadata(table_code, dataset, year, client)
    rename = {
        code: label
        for code, label in describe_columns(df.columns, metadata).items()
        if code not in IDENTIFIER_COLUMNS
    }
    formatted_df = df.rename(columns=rename)
    formatted_df = formatted_df.astype(object).where(pd.notna(formatted_df), None)

    decennial = is_decennial(dataset)
    return {
        "success": True,
        "year": year,
        "state_code": state_code,
        "table_code": table_code,
        "dataset": dataset,
        "geo_level": geo_level,
        "uncertainty": uncertainty_record(geo_level) if decennial else None,
        "advisories": [DISCLOSURE_AVOIDANCE_ADVISORY] if decennial else [],
        "row_count": len(formatted_df),
        "columns": list(formatted_df.columns),
        "data": formatted_df.head(max_rows).to_dict(orient="records"),
        "truncated": len(formatted_df) > max_rows,
    }


@_tool
def query_data_profile(
    profile_code: str,
    year: Optional[int] = None,
    state_code: Optional[str] = None,
    geo_level: str = "state",
    place_code: Optional[str] = None,
    county_code: Optional[str] = None,
    zcta_code: Optional[str] = None,
    msa_code: Optional[str] = None,
    compute_reliability: bool = False,
    max_rows: int = 500,
) -> Dict[str, Any]:
    """Query an ACS 5-year Data Profile with pre-computed rates and percentages.

    DP02 social, DP03 economic, DP04 housing, DP05 demographic. Percent values
    are the *PE columns, their MOEs the *PM columns.

    Args:
        profile_code: 'DP02', 'DP03', 'DP04' or 'DP05'.
        year: ACS 5-year end-year (default: latest archived).
        state_code: 2-digit state FIPS (required except for 'us' / 'msa' / 'zcta').
        geo_level: 'us', 'state', 'county', 'tract', 'place', 'zcta', or 'msa'.
        place_code / county_code / zcta_code / msa_code: Entity filters.
        compute_reliability: Add SE / CV / reliability columns.
        max_rows: Maximum rows returned.
    """
    code = profile_code.strip().upper()
    if code not in DATASET_TABLES["profile"]:
        return errors.error_result(
            errors.INVALID_INPUT,
            f"Unknown data profile '{profile_code}'. Choose from {sorted(DATASET_TABLES['profile'])}.",
        )
    result = fetch_table_data(
        year=year or _default_year("profile"),
        state_code=state_code,
        table_code=code,
        geo_level=geo_level,
        place_code=place_code,
        county_code=county_code,
        zcta_code=zcta_code,
        msa_code=msa_code,
        dataset="profile",
        compute_reliability=compute_reliability,
        max_rows=max_rows,
    )
    result["profile_title"] = DATASET_TABLES["profile"][code]
    return result


@_tool
def plan_extraction(
    state_code: Optional[str],
    table_code: str,
    start_year: int,
    end_year: int,
    geo_level: str = "state",
    variables: Optional[List[str]] = None,
    place_codes: Optional[List[str]] = None,
    county_codes: Optional[List[str]] = None,
    zcta_codes: Optional[List[str]] = None,
    msa_codes: Optional[List[str]] = None,
    output_format: str = "panel",
    dataset: Optional[str] = None,
    concordance_mode: str = "fail",
    continuity_check: bool = True,
    inflation_base_year: Optional[int] = None,
    price_index: str = "r-cpi-u-rs",
    include_pr: bool = False,
    allow_provisional_index: bool = False,
    harmonize_tracts_to: Optional[int] = None,
    product: str = "5-year",
    allow_experimental_2020: bool = False,
) -> Dict[str, Any]:
    """Dry run of batch_download: call counts, concordance issues, and whether it
    would block. Downloads no data (at most one cached national call per year for
    the continuity check). Arguments match batch_download.

    Read `selection` to confirm each variable resolved to the intended measure,
    and `issues` (blocking first) before downloading.
    """
    if start_year > end_year:
        return errors.error_result(errors.INVALID_INPUT, "start_year must be <= end_year.")
    try:
        entities = _entities_for(
            geo_level, state_code, place_codes, county_codes, zcta_codes, msa_codes, include_pr
        )
    except ValueError as exc:
        return errors.error_result(errors.INVALID_GEO_LEVEL, str(exc))
    plan = _plan_extraction(
        table_code,
        entities,
        list(range(start_year, end_year + 1)),
        output_format,
        _options(
            concordance_mode=concordance_mode,
            continuity_check=continuity_check,
            inflation_base_year=inflation_base_year,
            price_index=price_index,
            allow_provisional_index=allow_provisional_index,
            harmonize_tracts_to=harmonize_tracts_to,
            product=product,
            allow_experimental_2020=allow_experimental_2020,
        ),
        dataset,
        variables,
        _client(),
    )
    return public_plan(plan)


@_tool
def batch_download(
    state_code: Optional[str],
    table_code: str,
    start_year: int,
    end_year: int,
    geo_level: str = "place",
    variables: Optional[List[str]] = None,
    place_codes: Optional[List[str]] = None,
    output_format: str = "both",
    output_dir: Optional[str] = None,
    county_codes: Optional[List[str]] = None,
    zcta_codes: Optional[List[str]] = None,
    msa_codes: Optional[List[str]] = None,
    dataset: Optional[str] = None,
    concordance_mode: str = "fail",
    continuity_check: bool = True,
    allow_unverified_concordance: bool = False,
    clean_sentinels: bool = True,
    compute_reliability: bool = False,
    inflation_base_year: Optional[int] = None,
    price_index: str = "r-cpi-u-rs",
    include_codebook: bool = False,
    use_cache: bool = True,
    slug_style: str = "label",
    include_pr: bool = False,
    allow_provisional_index: bool = False,
    harmonize_tracts_to: Optional[int] = None,
    product: str = "5-year",
    allow_experimental_2020: bool = False,
) -> Dict[str, Any]:
    """Batch-download a table across years and geographies to research-ready files.

    Multi-year runs build columns by concept (not raw code) and, in the default
    'fail' mode, stop with CONCORDANCE_REVIEW_REQUIRED when selected variables have
    unresolved cross-release issues. Run plan_extraction first.

    Args:
        state_code: 2-digit state FIPS (e.g. '36'), or 'all' for every state + DC
            (county/place: one request per year; tract: one per state per year;
            omit codes). Optional for 'us', 'msa', 'zcta'.
        table_code: Table code ('B01001', 'DP03', 'S1701', 'CP03').
        start_year: Starting ACS 5-year end-year (e.g. 2015).
        end_year: Ending year (e.g. 2022).
        geo_level: 'us', 'state', 'county', 'tract', 'place', 'zcta', or 'msa'; the 2020
            Census also offers 'block group' and 'block' (block: dec/pl, or dec/dhc H1).
        variables: Codes the analysis uses ('B19013_001', '2018:DP02_0002', or concept
            IDs). Omitted = whole table, so any drift in the table can block.
        place_codes: Place FIPS codes (required for 'place').
        output_format: 'both', 'wide_only', 'melted_only', 'excel', 'panel' (tidy
            GEOID x Year CSV) or 'parquet'.
        output_dir: Destination folder (default 'downloads' in workspace root).
        county_codes: Counties for 'county' or 'tract' (omitted = all in state).
        zcta_codes: ZCTAs for 'zcta' (omitted = all ZIPs in state via zip2fips.json).
        msa_codes: CBSA codes for 'msa' (omitted = all metro/micro areas).
        dataset: 'acs5', 'profile', 'subject', 'cprofile' (inferred if omitted), or the
            2020 Census 'dec/dhc' (DHC) / 'dec/pl' (P.L. 94-171); years 2020 only.
        concordance_mode: 'fail' (default), 'strict' (exploration), or 'code' (legacy).
        continuity_check: Check national continuity of multi-year concepts.
        allow_unverified_concordance: Required for multi-year 'code' mode.
        clean_sentinels: Replace Census jam values (-666666666 etc.) with null.
        compute_reliability: Add SE, CV % and reliability columns per estimate.
        inflation_base_year: Convert dollar variables to constant dollars of this year.
        price_index: 'r-cpi-u-rs' (Census Bureau standard for ACS, default),
            'cpi-u', or 'c-cpi-u' (matches CPS ASEC income reports).
        include_codebook: Write <table>_codebook.csv alongside the data.
        use_cache: Use the local SQLite query cache (.cache/census_cache.db).
        slug_style: Panel column names: 'label' (readable) or 'code' (Stata-safe).
        include_pr: With state_code='all', also include Puerto Rico (72).
        allow_provisional_index: Allow index years built from fewer than 12
            published months (2025: October never published); adds an advisory.
        harmonize_tracts_to: 2010 or 2020: apportion a tract panel spanning the
            2010/2020 tract change to one tract vintage (panel/parquet only).
        product: "5-year" (default) or "1-year" (areas of 65,000+ people only;
            timelier, non-overlapping releases; never mix with 5-year in one comparison),
            or "decennial" (2020 Census DHC unless dataset='dec/pl'; counts are not
            sample-based: no MOE/SE/CV columns, a disclosure-avoidance advisory and an
            `uncertainty` record in the metadata).
        allow_experimental_2020: 1-year only: Census published no standard 2020
            1-year estimates; opt in to acknowledge the gap (2020 is skipped with an advisory).
    """
    if start_year > end_year:
        return errors.error_result(errors.INVALID_INPUT, "start_year must be <= end_year.")
    base_dir = output_dir or os.path.join(ROOT, "downloads")
    try:
        entities = _entities_for(
            geo_level, state_code, place_codes, county_codes, zcta_codes, msa_codes, include_pr
        )
    except ValueError as exc:
        return errors.error_result(errors.INVALID_GEO_LEVEL, str(exc))
    options = _options(
        allow_provisional_index=allow_provisional_index,
        harmonize_tracts_to=harmonize_tracts_to,
            product=product,
            allow_experimental_2020=allow_experimental_2020,
        clean_sentinels=clean_sentinels,
        compute_reliability=compute_reliability,
        inflation_base_year=inflation_base_year,
        price_index=price_index,
        include_codebook=include_codebook,
        use_cache=use_cache,
        slug_style=slug_style,
        concordance_mode=concordance_mode,
        continuity_check=continuity_check,
        allow_unverified_concordance=allow_unverified_concordance,
    )
    return run_batch(
        table_code=table_code,
        entities=entities,
        years=list(range(start_year, end_year + 1)),
        output_dir=base_dir,
        output_format=output_format,
        options=options,
        dataset=dataset,
        variables=variables,
    )


# ---------------------------------------------------------------------------
# Concordance review tools
# ---------------------------------------------------------------------------


@_tool
@integrity_errors
def check_variable_concordance(
    table_code: str,
    start_year: int,
    end_year: int,
    variables: Optional[List[str]] = None,
    dataset: Optional[str] = None,
    include_nonblocking: bool = False,
    limit: int = 100,
) -> Dict[str, Any]:
    """Report how a table's variables line up across releases, with evidence.

    Offline (uses the metadata archive); no continuity check (plan_extraction
    adds that). Use this to draft override decisions: each issue lists the
    concept IDs, codes, labels per year, and label similarity.

    Args:
        table_code: e.g. 'DP02', 'S1701', 'B27001'.
        start_year, end_year: Release range.
        variables: Limit to these codes / YEAR:CODE / concept IDs (default: all).
        dataset: Override the inferred endpoint.
        include_nonblocking: Also list informational issues (redefined, etc.).
        limit: Maximum issues and concepts returned.
    """
    dataset = dataset or infer_dataset(table_code)
    conc = build_concordance(table_code, dataset, list(range(start_year, end_year + 1)), _client())
    override_report = apply_overrides(conc)
    selected, unknown, resolution = conc.explain_selection(variables)
    if unknown:
        return errors.error_result(
            errors.INVALID_VARIABLES, f"Not found: {unknown}", unknown_variables=unknown
        )
    issues = [
        i.to_dict()
        for i in conc.issues_for(selected)
        if include_nonblocking or i.kind in BLOCKING_KINDS
    ]
    reps = conc.representative_bases()
    concepts = [
        {
            "concept_id": cid,
            "panel_base": reps[cid],
            "label": conc.concepts[cid].canonical,
            "codes_by_year": {str(y): conc.concepts[cid].codes[y] for y in conc.concepts[cid].years},
            "statuses": conc.concepts[cid].statuses,
        }
        for cid in sorted(selected, key=lambda k: reps.get(k, k))
    ]
    return {
        "success": True,
        "summary": conc.summary(),
        "selection": resolution,
        "issues": issues[:limit],
        "issue_count": len(issues),
        "concepts": concepts[:limit],
        "concept_count": len(concepts),
        "overrides": override_report,
    }


@_tool
def draft_crosswalk_override(
    table_code: str,
    entries: List[str],
    decision: str,
    drafted_by: str,
    rationale: str,
    source_url: str = "",
    target_concept_id: str = "",
    dataset: Optional[str] = None,
) -> Dict[str, Any]:
    """Draft an override decision with machine-generated evidence (step 1 of 2).

    Saves evidence to crosswalks/evidence/ and returns draft rows with an empty
    reviewed_by. A DIFFERENT reviewer must then call record_crosswalk_review.

    Args:
        table_code: e.g. 'B27001'.
        entries: The (year, code) cells covered, as 'YEAR:CODE' strings.
        decision: 'merge', 'split', or 'exclude'. Prefer 'split' when unsure.
        drafted_by: Your identity, 'agent:<model>/<session>' or 'human:<name>'.
        rationale: Why, citing what the source says.
        source_url: census.gov primary source (required for merge).
        target_concept_id: For merge: the concept to merge into (from
            check_variable_concordance).
        dataset: Override the inferred endpoint.
    """
    dataset = dataset or infer_dataset(table_code)
    parsed = []
    for entry in entries:
        try:
            year, code = entry.split(":", 1)
            parsed.append((int(year), code.strip()))
        except ValueError:
            return errors.error_result(errors.INVALID_INPUT, f"Entry '{entry}' must be 'YEAR:CODE'.")
    try:
        draft = draft_override(
            table_code, dataset, parsed, decision, drafted_by, rationale,
            source_url, target_concept_id, client=_client(),
        )
    except ValueError as exc:
        return errors.error_result(errors.INVALID_INPUT, str(exc))
    return {"success": True, **draft}


@_tool
def record_crosswalk_review(
    row: Dict[str, str],
    reviewed_by: str,
    table_code: str,
    dataset: Optional[str] = None,
) -> Dict[str, Any]:
    """Approve a drafted override row as an independent reviewer (step 2 of 2).

    Only call this after re-checking the evidence and the census.gov source
    yourself. reviewed_by must differ from the row's drafted_by. The row is
    validated against all review requirements before it is written.

    Args:
        row: One draft row returned by draft_crosswalk_override.
        reviewed_by: Your identity, 'agent:<model>/<session>' or 'human:<name>'.
        table_code: The table the row belongs to.
        dataset: Override the inferred endpoint.
    """
    dataset = dataset or infer_dataset(table_code)
    return record_override(row, reviewed_by, dataset, table_code, client=_client())


@_tool
def validate_crosswalks() -> Dict[str, Any]:
    """Validate every committed override file against the review requirements."""
    return validate_all_crosswalks(_client())


# ---------------------------------------------------------------------------
# Research statistics tools
# ---------------------------------------------------------------------------


from census import mcp_helpers as _mcp_helpers  # noqa: E402

calculate_cv = _tool(_mcp_helpers.calculate_cv)
calculate_significance = _tool(_mcp_helpers.calculate_significance)
adjust_inflation = _tool(_mcp_helpers.adjust_inflation)


@mcp.tool()
@integrity_errors
def generate_codebook(
    table_code: str,
    year: Optional[int] = None,
    dataset: Optional[str] = None,
    include_moe: bool = True,
    include_reliability: bool = False,
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Emit a machine-readable data dictionary for one release of a table.

    Columns: Variable_Code, Variable_Slug, Measurement_Type, Full_Description,
    Concept, Universe, Unit. For multi-year panels, use batch_download with
    include_codebook=True, which adds concordance columns.

    Args:
        table_code: e.g. 'B19013', 'DP03', 'S1701'.
        year: Release year (default: latest archived).
        dataset: Override endpoint ('acs5', 'profile', 'subject', 'cprofile', or the 2020
            Census 'dec/dhc' / 'dec/pl': counts only, with an Uncertainty column).
        include_moe: Include margin-of-error variables.
        include_reliability: Include derived SE / CV / reliability columns.
        output_path: Optional CSV path to also write the codebook to.
    """
    dataset = dataset or infer_dataset(table_code)
    year = year or _default_year(dataset)
    metadata = resolve_metadata(table_code, dataset, year, _client())
    if not metadata:
        return errors.error_result(
            errors.METADATA_UNAVAILABLE, f"No variable metadata for {table_code} in {year}."
        )

    columns: List[str] = []
    for code in sorted(metadata):
        if is_decennial(dataset) and code.endswith("N"):
            columns.append(code)  # 2020 Census count: no MOE or reliability columns exist
            continue
        if code.endswith("PE"):
            base, moe, pct = code[:-2], f"{code[:-2]}PM", True
        elif code.endswith("E") and not code.endswith("EA"):
            base, moe, pct = code[:-1], f"{code[:-1]}M", False
        else:
            continue
        columns.append(code)
        if include_moe:
            columns.append(moe)
        if include_reliability:
            key = f"{base}P" if pct else base
            columns += [f"{key}_SE", f"{key}_CV", f"{key}_RELIABILITY"]

    codebook = _generate_codebook(
        columns, metadata, universe=table_universe(table_code, dataset, year),
        decennial=is_decennial(dataset),
    )
    if output_path:
        codebook.to_csv(output_path, index=False, encoding="utf-8")
    return {
        "success": True,
        "table_code": table_code,
        "dataset": dataset,
        "year": year,
        "variable_count": len(codebook),
        "output_path": output_path,
        "codebook": codebook.to_dict(orient="records"),
    }



# ---------------------------------------------------------------------------
# Round 7: derived statistics, replicate variance, medians, testing, geography
# (implemented in census.workflows, shared with the CLI)
# ---------------------------------------------------------------------------

for _fn in (
    workflows_verification.verify_proposition,
    workflows.derive_estimate,
    workflows.check_replicate_availability,
    workflows.aggregate_geographies,
    workflows.median_from_distribution,
    workflows.batch_significance,
    workflows.apportion_tracts,
    workflows.replay_extraction,
    workflows.draft_rule_override,
    workflows.record_rule_review,
    workflows.run_validation,
    workflows.download_table,
    workflows.cache_import,
    workflows_inference.build_analysis_frame,
    workflows_inference.fit_model,
    workflows_inference.compare_groups,
    workflows_inference.rank_areas,
    workflows_inference.build_index,
    workflows_inference.check_agreement,
    workflows_inference.combine_estimates,
    workflows_inference.estimate_effect,
    workflows_inference.small_area_estimates,
    workflows_inference.correlation_matrix,
    workflows_inference.minimum_detectable_difference,
    workflows_inference.reliability_profile,
    workflows_inference.trend_test,
    workflows_inference.interrupted_series,
    workflows_inference.designation_accuracy,
    workflows_inference.bias_analysis,
    workflows_inference.spatial_scan,
    workflows_inference.disparity_measures,
    workflows_inference.joinpoint,
    workflows_inference.demography_analysis,
    workflows_microdata.decompose_gap,
    workflows_microdata.stratified_analysis,
    workflows_inference.make_figure,
    workflows_inference.make_table,
    workflows_inference.make_results_bundle,
    workflows_inference.confounding_screen,
    workflows_inference.verify_bundle,
    workflows_inference.list_manifest_methods,
    workflows_inference.mcp_capabilities,
    recipes.get_recipe,
    workflows_inference.create_manifest,
    workflows_inference.list_health_sources,
    workflows_inference.run_variant,
    workflows_inference.run_manifest,
    workflows_geo.get_boundaries,
    workflows_geo.make_map,
    workflows_geo.spatial_autocorrelation,
    workflows_geo.spatial_regression,
    workflows_geo.spatial_small_area_estimates,
    workflows_geo.spatial_model,
    workflows_geo.custom_area_mapping,
    workflows_microdata.pums_tabulate,
    workflows_microdata.test_association,
    workflows_microdata.pums_regression,
    workflows_microdata.multilevel_model,
    workflows_microdata.difference_in_differences,
    workflows_microdata.regression_discontinuity,
    workflows_microdata.adjust_for_place,
    workflows_microdata.place_adjust_frame,
    workflows_microdata.make_web_map,
    workflows_screens.list_equity_screens,
    workflows_screens.run_equity_screen,
    workflows_screens.spatial_spillover,
    workflows_screens.spatial_accessibility,
    workflows_screens.syndemic_screen,
    workflows_screens.ej_cumulative_burden,
    workflows_screens.poverty_severity_fgt,
    workflows_screens.real_income_gap,
    workflows_screens.stabilize_rates,
    workflows_screens.hotspot_persistence,
    workflows_screens.doubly_robust_did_workflow,
    workflows_screens.aggregate_pums_areas,
    workflows_screens.fgt_pums_exact_workflow,
):
    _tool(_fn)

# Module-level names so tests and callers can use mcp_server.<tool>(...).
derive_estimate = workflows.derive_estimate
check_replicate_availability = workflows.check_replicate_availability
aggregate_geographies = workflows.aggregate_geographies
median_from_distribution = workflows.median_from_distribution
batch_significance = workflows.batch_significance
apportion_tracts = workflows.apportion_tracts
replay_extraction = workflows.replay_extraction
draft_rule_override = workflows.draft_rule_override
record_rule_review = workflows.record_rule_review
run_validation = workflows.run_validation
download_table = workflows.download_table
cache_import = workflows.cache_import
build_analysis_frame = workflows_inference.build_analysis_frame
fit_model = workflows_inference.fit_model
compare_groups = workflows_inference.compare_groups
rank_areas = workflows_inference.rank_areas
build_index = workflows_inference.build_index
check_agreement = workflows_inference.check_agreement
combine_estimates = workflows_inference.combine_estimates
estimate_effect = workflows_inference.estimate_effect
small_area_estimates = workflows_inference.small_area_estimates
correlation_matrix = workflows_inference.correlation_matrix
minimum_detectable_difference = workflows_inference.minimum_detectable_difference
reliability_profile = workflows_inference.reliability_profile
trend_test = workflows_inference.trend_test
interrupted_series = workflows_inference.interrupted_series
designation_accuracy = workflows_inference.designation_accuracy
bias_analysis = workflows_inference.bias_analysis
spatial_scan = workflows_inference.spatial_scan
regression_discontinuity = workflows_microdata.regression_discontinuity
spatial_model = workflows_geo.spatial_model
disparity_measures = workflows_inference.disparity_measures
joinpoint = workflows_inference.joinpoint
demography_analysis = workflows_inference.demography_analysis
decompose_gap = workflows_microdata.decompose_gap
stratified_analysis = workflows_microdata.stratified_analysis
make_figure = workflows_inference.make_figure
make_table = workflows_inference.make_table
make_results_bundle = workflows_inference.make_results_bundle
confounding_screen = workflows_inference.confounding_screen
verify_bundle = workflows_inference.verify_bundle
list_manifest_methods = workflows_inference.list_manifest_methods
mcp_capabilities = workflows_inference.mcp_capabilities
create_manifest = workflows_inference.create_manifest
run_manifest = workflows_inference.run_manifest
list_health_sources = workflows_inference.list_health_sources
run_variant = workflows_inference.run_variant
get_boundaries = workflows_geo.get_boundaries
make_map = workflows_geo.make_map
spatial_autocorrelation = workflows_geo.spatial_autocorrelation
spatial_regression = workflows_geo.spatial_regression
spatial_small_area_estimates = workflows_geo.spatial_small_area_estimates
custom_area_mapping = workflows_geo.custom_area_mapping
pums_tabulate = workflows_microdata.pums_tabulate
test_association = workflows_microdata.test_association
pums_regression = workflows_microdata.pums_regression
multilevel_model = workflows_microdata.multilevel_model
difference_in_differences = workflows_microdata.difference_in_differences
adjust_for_place = workflows_microdata.adjust_for_place
place_adjust_frame = workflows_microdata.place_adjust_frame
make_web_map = workflows_microdata.make_web_map
list_equity_screens = workflows_screens.list_equity_screens
run_equity_screen = workflows_screens.run_equity_screen
spatial_spillover = workflows_screens.spatial_spillover
spatial_accessibility = workflows_screens.spatial_accessibility
syndemic_screen = workflows_screens.syndemic_screen
ej_cumulative_burden = workflows_screens.ej_cumulative_burden
poverty_severity_fgt = workflows_screens.poverty_severity_fgt
real_income_gap = workflows_screens.real_income_gap
stabilize_rates = workflows_screens.stabilize_rates
hotspot_persistence = workflows_screens.hotspot_persistence
doubly_robust_did_workflow = workflows_screens.doubly_robust_did_workflow
aggregate_pums_areas = workflows_screens.aggregate_pums_areas
fgt_pums_exact_workflow = workflows_screens.fgt_pums_exact_workflow
get_recipe = recipes.get_recipe
verify_proposition = workflows_verification.verify_proposition


def server_for_profile(profile: str) -> FastMCP:
    """FastMCP server exposing one tool profile ('core', 'review', 'full');
    see census/mcp_profiles.py."""
    return mcp_profiles.build_profile_server(mcp, profile)


def main(argv: Optional[List[str]] = None) -> None:
    """Run the FastMCP server over standard I/O.

    ``--profile core|review|full`` (or env CENSUS_MCP_PROFILE) selects the tool
    set; default 'full'. Local models should use 'core'.
    """
    import sys

    profile = mcp_profiles.resolve_profile(sys.argv[1:] if argv is None else argv)
    server_for_profile(profile).run()


if __name__ == "__main__":
    main()
