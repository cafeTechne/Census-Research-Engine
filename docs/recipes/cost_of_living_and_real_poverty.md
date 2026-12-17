# Cost-of-Living (BEA RPP) & Real Poverty Depth / Severity (FGT)

Use this recipe when comparing household incomes across US regions with different price levels or quantifying deep poverty (`< 50% FPL`) beyond simple headcount rates.

## Steps

1. **Compare nominal vs. BEA-RPP real purchasing power (`real_income_gap`):**
   - Call `real_income_gap(input_path=..., income_col="median_income", rpp_col="rpp_all_items", population_col="pop", low_real_income_threshold=60000.0)`.
   - Reports population-weighted nominal vs. real Gini, P90/P10 ratio, and the exact **hidden cost-of-living squeeze** population (above nominal median, below real median; `22.7M` residents nationally under All-Items RPP in `REP-155`).
2. **Run the Moretti (2013) Housing-Only RPP sensitivity check (`EXP-155-1`):**
   - Re-run `real_income_gap` with `rpp_col="rpp_housing"`. Because housing RPP dispersion is much wider than All-Items RPP, housing-only deflation can reverse the sign of the Gini change and triple the hidden squeeze population.
3. **Compute Foster–Greer–Thorbecke (`P0`, `P1`, `P2`) poverty severity (`poverty_severity_fgt`):**
   - From ACS C17002 brackets (`under_050`, `r050_099`, `total`), call `poverty_severity_fgt(input_path=..., total_col="total", under_050_col="u50", r050_099_col="u99")` (auto-detects `*_rep1..*_rep80` for 80-replicate ACS SDR SEs).
4. **Calibrate against exact continuous `POVPIP` microdata (`census.pums_aggregate.fgt_pums_exact`):**
   - When PUMS microdata are available, run `fgt_pums_exact(df, area_col="puma")` (`REP-162`): 2-bracket C17002 midpoints preserve `r > 0.996` area ranking but systematically understate continuous `P1` by `-5.6%` and `P2` by `-20.0%` due to zero-income (`POVPIP = 0`) mass.
