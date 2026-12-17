# Round 216 Compatibility & Governance Audit — 7 New MCP Recipes & 178-Study Synthesis

- **Scope:** Authored and registered 7 new MCP workflow recipes in `docs/recipes/` and `census/recipes.py` (bringing the registry from 33 to 40 recipes):
  - `spatial_access_and_deserts`
  - `spatial_spillover_and_scpc`
  - `cost_of_living_and_real_poverty`
  - `syndemic_and_ej_cumulative_burden`
  - `surveillance_and_hotspot_trajectories`
  - `pums_to_equity_screens_sdr`
  - `replication_and_disparity_audit`
- **Synthesis Update:** Updated `docs/audits/replication_calibration_synthesis.md` with the complete 178-study / 185-replication / 190-experiment / 15-bug / 6-mechanism calibration synthesis.
- **Hygiene & Packaging:** Updated `scripts/release_hygiene_check.py` to enforce compatibility audit presence through Round 216; archived and removed temporary `PLAN_ROUND_213..216.md` checklists; synced desktop and vertical architecture diagrams.
- **Verification:** `scripts/release_hygiene_check.py` -> `ok: true` (`0` errors) and full regression/governance/fuzz pytest suite passes 100%.
