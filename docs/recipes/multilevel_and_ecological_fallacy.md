# Multilevel Variance Decomposition, Ecological Fallacy & Spatial Model Assessment

Use this workflow when analyzing nested geographic hierarchies (tracts in counties in states, or individuals in PUMAs) and auditing spatial scale, zoning, and out-of-region generalization.

## Steps

1. **Three-Level Variance Decomposition:** Fit `census.multilevel3.fit_three_level("le ~ 1", frame, groups=["state", "county"])` to partition total variance into within-county (tract/neighborhood), between-county, and between-state shares. Add county-level covariates to measure how much between-county vs. within-county variance is explained. (For national runs `n > 20,000`, `share_intervals` is automatically guarded to prevent slow delete-one-state jackknife hangs.)
2. **Ecological Fallacy & Contextual Bias Audit (when PUMS microdata exist):** Run `census.ecologic.ecologic_check(y, x, area, W)` with the 81-column `[PWGTP, PWGTP1..PWGTP80]` matrix to separate `within` (individual-level) slopes from `ecologic` (area-level) slopes, quantify `ecologic_gap`, and obtain the Fuller measurement-error-corrected `ecologic_fuller` estimate.
3. **Modifiable Areal Unit Problem (MAUP):** Run `census.model_assessment.maup_sensitivity(gdf, y, x, edges, weight="population", size=10, zonings=100)` (and compare `size=5` vs. `size=10`) to quantify scale attenuation and zoning spread.
4. **Spatial Block CV vs. Random CV:** Run `census.model_assessment.spatial_cv(gdf, outcome, predictors, folds=5)` to measure random-CV optimism bias (`rmse`, `mae`, `crps`, and `coverage`) when predicting into a held-out geographic region.
5. **Spatial Non-Stationarity Check (optional):** If using `census.spatial_models.gwr_model(..., permutations=99)`, always check `nonstationarity["p_value"]` alongside a global model so local collinearity is not over-interpreted as spatial non-stationarity.
