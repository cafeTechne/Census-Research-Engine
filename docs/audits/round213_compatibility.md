# Round 213 Compatibility & Governance Audit — MCP Wiring & Schema Standardization

- **Scope:** Closed the library-to-MCP gap identified across 178 empirical replications by expanding `census/screen_catalog.py` (+15 pro-social equity/access screens, 65 total) and adding 10 JSON-safe, file-based MCP workflow tools in `census/workflows_screens.py`, registered in `mcp_server.py`.
- **New MCP Tools (+10):** `list_equity_screens`, `run_equity_screen`, `spatial_spillover`, `spatial_accessibility`, `syndemic_screen`, `ej_cumulative_burden`, `poverty_severity_fgt`, `real_income_gap`, `stabilize_rates`, `hotspot_persistence`.
- **Schema Standardization:**
  - Case-insensitive `GEOID`/`geoid` resolution across all 10 wrappers.
  - Recursive numpy-to-Python JSON sanitizer (`_sanitize_json`) + pure-Python `float()` fix in `census/rate_stabilizer.py` (`prior_params`).
  - Explicit `"validated": bool` and `"note": str` governance keys on every MCP result; optional `output_path` CSV/Parquet export with bounded preview rows.
- **Backward Compatibility:** Zero breaking changes to existing 85 Layer A MCP tools, frozen `*_core.py` modules, or `layer_b_openscholar/` isolation.
- **Verification:** `tests/test_round213.py` passes under `-W error::RuntimeWarning`.
