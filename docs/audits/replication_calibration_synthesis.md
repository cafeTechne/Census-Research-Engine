# Empirical Replication & Layer A Stress-Test Calibration Synthesis (178 Studies)

**Ledger Snapshot (`results/replication_calibration/replication_ledger.sqlite`):**
- **178** calibrated US empirical studies (`REP-01` – `REP-178`)
- **185** replication runs executed against real cached US official datasets (County Health Rankings 2025, USALEEP 2010–2015 `65,662` tracts, 2023 5-Year ACS PUMS MI + OH `1.08M+` persons, TIGER 2022 county boundaries, BEA 2008–2024 Regional Price Parities, CDC NCHS 1999–2022 mortality)
- **190** controlled disparity & sensitivity experiments
- **15** real Layer A code bugs & numerical hazards discovered under strict `python -W error::RuntimeWarning`, fixed in non-frozen `census/` modules, and permanently locked down by regression & adversarial fuzz tests

---

## 1. Fifteen Real Layer A Bugs Caught & Fixed Through Empirical Stress-Testing

| # | Module | Defect Discovered on Real US Data | Fix & Regression Test |
|---|---|---|---|
| 1–6 | Core Layer A pre-`v0.210.1` | Zero-SE guards, Connecticut planning-region FIPS, and initial stress-test edge cases | Patched prior to `v0.210.1` (`tests/test_stress_zero_se_and_ct_guards.py`) |
| 7 | `census/disease_mapping.py` | Lowercase `geoid` fallback missing & multi-component geography handling | Case-insensitive `geoid` fallback + `allow_disconnected=True` support |
| 8 | `census/msm.py` | `0` and `inf` in `first_treated` not consistently normalized as never-treated | Normalized `{0: np.nan, np.inf: np.nan}` |
| 9 | `census/digital_divide.py` | Shared proxy column deduplication & additive weight normalization | Deduplicated proxy columns and normalized weights cleanly |
| 10 | `census/demography.py` | `age_quality_pums` triggered `RuntimeWarning: invalid value encountered in divide` on valid adult-only (`AGEP >= 25`) subgroups with empty `0–24` age bins | Guarded positive 5-year age bins before `dc.un_accuracy` (`test_age_quality_pums_adult_subgroup_no_warning`) |
| 11 | `census/food_access_gap.py` | Eager `np.where(elig_pct > 1e-6, snap_pct / elig_pct, np.nan)` emitted zero-division `RuntimeWarning` | Safe denominator `elig_safe` (`test_snap_participation_gap_handles_zero_se_and_zero_baseline`) |
| 12 | **24 non-frozen `census/` modules** | Systemic unguarded eager `np.where(..., num / den, ...)` divisions across `aggregate`, `hotspot_persistence`, `poverty_severity`, `spatial_access`, and 20 equity screeners | Patched all 24 modules with safe denominators (`test_zero_denominator_eager_np_where_guards`) |
| 13 | `census/spatial_spillover.py` | Duplicate undirected edges `(a,b)+(b,a)` silently biased `_row_standardized_lag`; empty edge graphs emitted `SingularMatrixWarning` with rank-deficient estimates | Deduplicated neighbor sets + explicit `ValueError` on empty edge graphs (`test_spatial_spillover_deduplicates_edges_and_rejects_empty_graph`) |
| 14 | `census/syndemic_screen.py` | Constant outcome columns triggered `ConstantInputWarning` in `scipy.stats.spearmanr` and cascaded `NaN`s into `adjust_multiplicity` | Guarded constant columns (`rho=0.0, p=1.0`) (`test_syndemic_screen_handles_constant_outcome_without_warning`) |
| 15 | `census/spatial_access.py` | `nearest_provider_km = np.min(dist, axis=1)` measured distance to `providers == 0` sites, reporting `0.0 km` for all 25 zero-PCP counties in Appalachia | Restricted `nearest_km` strictly to `supply > 0` sites (`np.inf` if none) (`test_two_step_floating_catchment_nearest_provider_ignores_zero_supply`) |

---

## 2. Six Recurring Empirical Disparity Mechanisms Quantified Across US Data

1. **Covariate Measurement-Error Attenuation (`REP-105`, `REP-108`, `REP-131`):** County poverty slopes steepen `29%–37%` under `fit_spatial_eiv` (`-0.349 → -0.478 yr/pp`) and `simex`, while EIV spillover eliminates spurious behavioral slopes.
2. **Ecological Fallacy Inflation (`REP-140`):** Across `524,618` MI + OH adults (`158` PUMAs), aggregate PUMA regressions inflate individual-level associations by **`1.81×`** (non-BA → uninsurance) and **`2.42×`** (low income → disability).
3. **Spatial Correlation SE Deflation (`REP-122`, `REP-153`, `REP-158`):** Validated Müller–Watson SCPC widens 90% CIs **`1.93×–2.41×`** over HC3 OLS (`REP-158`), causing spatially smooth behavioral covariates (e.g., smoking in Poisson overdose models) to lose significance; regional SLX decomposition shows national poverty spillover (`-0.049 yr/pp`) is largely macro-regional clustering and state Medicaid boundaries (`REP-153`).
4. **Compositional Confounding & State Clustering in County DiD (`REP-163`, Round 215):** Unadjusted USALEEP → CHR 2025 county DiD for ACA Medicaid expansion estimates `+0.692 yr` (`se_iid = 0.098`, baseline `SMD_pov = -0.601`). Sant'Anna–Zhao Doubly-Robust DiD (`census.did.doubly_robust_did`) balances `SMD_pov → -0.037`, shifts ATT by `-0.406 yr` to `+0.286 yr`, and widens state-clustered SE `2.29×` (`0.225`, `p = 0.209`).
5. **Bracket-Midpoint Jensen Compression in Poverty Severity (`REP-162`, Round 215):** Two-bracket ACS C17002 FGT preserves `r > 0.996` PUMA ranking across `158` MI + OH PUMAs but understates exact continuous-`POVPIP` `P1` by `-5.6%` and `P2` by `-20.0%` due to zero-income (`POVPIP = 0`) mass; resolved via `census.pums_aggregate.fgt_pums_exact`.
6. **Provider-Taxonomy & Price-Index Threshold Sensitivity (`REP-155`, `REP-160`, `REP-167`):** Applying HRSA's psychiatrist-only `30,000:1` benchmark to broad behavioral-health provider counts under-flags county deserts by `6.3×` (`202` vs `1,271` counties at `1,000:1`); deflating county income by Housing-Only RPP reverses the sign of the All-Items RPP Gini compression (`-0.0161 → +0.0086`) and triples the hidden cost-of-living squeeze population (`22.7M → 68.3M`).

---

## 3. Architectural Hardening Delivered in Rounds 213–216

- **Round 213 (MCP Wiring & Schema Standardization):** Expanded `census/screen_catalog.py` to 65 screens and wired 11 new JSON-safe MCP tools (`workflows_screens.py` → `mcp_server.py`).
- **Round 214 (Adversarial Fuzz Suite):** Added `tests/test_adversarial_layer_a_fuzz.py` covering 24 non-frozen modules across 7 adversarial failure classes under `-W error::RuntimeWarning`.
- **Round 215 (Methodological Upgrades):** Added `census.did.doubly_robust_did` (Sant'Anna–Zhao DR DiD + CR1 clustering) and `census.pums_aggregate` (`aggregate_pums_to_areas` + `fgt_pums_exact`).
- **Round 216 (Recipes & Synthesis):** Added 7 new MCP recipes in `docs/recipes/` (40 total registered in `census/recipes.py`) and updated this synthesis audit.
