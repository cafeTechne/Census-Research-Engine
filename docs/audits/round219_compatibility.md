# Round 219 Compatibility & MCP Expansion Audit

**Summary:** Added 4 new end-to-end MCP recipes (`40 → 44` total), wired `aggregate_pums_areas` and `fgt_pums_exact_workflow` into `mcp_server.py` and `census/references.py:TOOL_SOURCES` (`96 → 98` Layer A tools), and added a `max_n_share_intervals = 20000` scale guard to `census/multilevel3.py` so national 65k-tract USALEEP calls complete quickly without hanging on delete-one-state jackknife refits.

## Changes
- `docs/recipes/`: authored `causal_inference_triangulation.md`, `multilevel_and_ecological_fallacy.md`, `pums_inequality_and_decomposition.md`, `meta_analysis_and_designation_audit.md`; registered all 4 in `census/recipes.py`.
- `census/workflows_screens.py`, `mcp_server.py`, `census/references.py`: added JSON-safe `aggregate_pums_areas` and `fgt_pums_exact_workflow` MCP tools (`98` Layer A tools in `TOOL_SOURCES`).
- `census/multilevel3.py`: added `max_n_share_intervals: int = 20000` automatic jackknife guard with explanatory `notes`.
- `scripts/release_hygiene_check.py`: extended compatibility audit check through Round 219 (`range(126, 220)`).

## Verification
- `tests/test_round219.py` — all unit tests passing under strict `python -W error::RuntimeWarning`.
