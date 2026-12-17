# Spatial Spillover (SLX) & Spatial-Correlation-Robust Inference (SCPC / Conley)

Use this recipe when estimating area-level regressions across contiguous counties or tracts where neighboring areas share socioeconomic shocks, policy boundaries, or spatial clustering.

## Steps

1. **Check global & local spatial autocorrelation first:**
   Run `spatial_autocorrelation(input_path=..., column=..., level="county", year=2022, local=True)` to confirm Moran's `I` and LISA clusters.
2. **Decompose own-area direct vs. neighbor spillover effects (`spatial_spillover`):**
   - Call `spatial_spillover(input_path=..., outcome_col="le", exposure_col="pov_pp", covariates=["smoke_pp", "unins_pp"], confidence_level=0.95)`.
   - Omit `edges_path` to auto-build deduplicated Queen contiguity edges from cached TIGER boundaries (isolated islands are centered cleanly at the global exposure mean; empty graphs are rejected).
3. **Test macro-regional clustering vs. local neighbor contagion (`REP-153`):**
   - Re-run `spatial_spillover` stratified by US Census region (Northeast, Midwest, South, West). If national spillover attenuates inside every region, the national lag captures macro-regional or state-policy boundaries (e.g., Medicaid expansion) rather than immediate county-to-county contagion.
4. **Upgrade inference to validated Müller & Watson (2022) SCPC (`fit_scpc`):**
   - Call `spatial_regression` or `census.scpc.fit_scpc(formula, frame, model="ols", rho_bar=0.05)` (and `rho_bar=0.10`, or `model="poisson", rho_bar=0.10` for counts; all `validated=True` at 90% CI on counties).
   - Expect `1.9×–2.4×` wider confidence intervals than HC3 OLS (`REP-158`); spatially smooth behavioral covariates frequently lose significance once spatial correlation is accounted for.
5. **Cross-check with Conley HAC distance cutoffs (`census.spatial_hac.conley_covariance`):**
   - Evaluate sensitivity across `50–500 km` cutoffs (`REP-122`) to characterize the geographic decay scale of residual correlation.
