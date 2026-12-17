# Round 217 Compatibility & Governance Audit — Diagram Tool Counter, Age-Standardized Excess Mortality & Gravity Hospital Closure

- **Scope:** Implemented the 3 upgrades surfaced by Milestone #180 (`REP-179` & `REP-180`):
  1. **Live Layer A MCP Tool Count & Attribution (`census/references.py`):** Registered all 11 Round 213/215 MCP tools in `TOOL_SOURCES` (bringing `sync_architecture_diagram.py` live count from `85` to `96 Analysis Tools` with automatic bibliographic attribution).
  2. **Indirect Age-Standardized Excess Mortality (`census/excess_mortality.py`):** Added optional `age_group_col` mode to `excess_mortality_counterfactual` computing age-specific reference rates, exact indirect expected deaths, `SMR`, and exact Poisson/delta-method CIs.
  3. **Huff Gravity Reassignment & Road-Circuity Multiplier (`census/hospital_impact.py`):** Added `reassignment="gravity"` (`capacity / max(d, 1)^gravity_beta` multi-hub load splitting) and `circuity_factor` (e.g., `1.25–1.35×` road-vs-straight-line scaling) to `simulate_facility_closure`.
- **Backward Compatibility:** 100% additive; default parameters preserve exact prior behavior.
- **Verification:** `tests/test_round217.py` passes under `-W error::RuntimeWarning`; `scripts/release_hygiene_check.py` -> `ok: true`.
