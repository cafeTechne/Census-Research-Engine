# Spatial Healthcare Access & Care Desert Screening

Use this recipe when identifying primary-care, dental, behavioral-health, or telehealth-chronic care deserts across counties or tracts using HRSA benchmarks and Luo–Qi Enhanced Two-Step Floating Catchment Area (E2SFCA) spatial accessibility.

## Steps

1. **Discover available screens:**
   Call `list_equity_screens(category="access_infrastructure")` to inspect registered access & workforce screens and their SE modes.
2. **Run container-level HRSA workforce shortage screens:**
   - Primary care (`3,500:1` or `3,000:1` high-need), dental (`5,000:1`), and mental health:
     `run_equity_screen(screen_name="workforce_shortage_screen", input_path=..., params={"geoid_col": "GEOID", "population_col": "pop", "providers_fte_col": "pcp_fte", "discipline": "primary_care"})`
   - Composite desert screens incorporating distress, poverty, uninsurance, and rurality:
     `run_equity_screen(screen_name="behavioral_health_desert_screen", ...)` and `run_equity_screen(screen_name="dental_care_desert_screen", ...)`.
3. **Avoid the provider-taxonomy threshold pitfall (`REP-160`, `REP-167`):**
   - HRSA's `30,000:1` mental-health benchmark applies strictly to **psychiatrists**. When using broad behavioral-health counts (e.g., County Health Rankings `v062_numerator`, which combines psychiatrists, psychologists, LCSWs, and counselors), set `target_pop_per_provider=1000.0` (otherwise `30,000:1` flags only zero-provider frontier counties, under-counting deserts by `6.3×`).
4. **Account for cross-border access via E2SFCA (`spatial_accessibility`):**
   - Call `spatial_accessibility(demand_path=..., population_col="pop", supply_col="pcp_fte", catchment_km=50.0, gaussian_decay=True)`.
   - Zero-supply counties are evaluated strictly against positive-supply neighbor sites (`nearest_provider_km` ignores zero-provider rows).
   - Compare `gaussian_decay=True` (E2SFCA) vs `gaussian_decay=False` (binary 2SFCA) as a distance-friction sensitivity check (`REP-164`).
5. **Screen telehealth × chronic-disease dual gaps:**
   - Call `run_equity_screen(screen_name="telehealth_chronic_dual_gap_screen", ...)` combining chronic burden, no-broadband share, and urban-hub travel distance (`REP-176`).
