# PUMS Income Inequality, Oaxaca–Blinder & Kitagawa Decomposition, and WHO HEAT Monitoring

Use this workflow for microdata inequality measurement, wage/poverty gap decomposition, and small-area health-equity monitoring with exact 80-replicate ACS SDR standard errors.

## Steps

1. **Load & Normalize PUMS Microdata:** Use `census.pums_aggregate.load_pums_person_housing(...)` to join Person + Housing ZIPs with automatic 2022→2023 schema normalization (`ST -> STATE`, `PUMA20 -> PUMA`, occupied housing filter).
2. **State & Subgroup Income Inequality:** Run `census.pums_inequality.pums_inequality(df, var="hinc_adj", weight="housing", by="state")` (supports 2+ groups with `group_summary`, plus formal 2-group `gini_difference`). Run a sensitivity pass with OECD square-root equivalized income (`hinc_adj / sqrt(NP)`).
3. **Microdata Wage/Outcome Decomposition (Oaxaca–Blinder):** Run `census.decomposition.pums_decomposition(df, outcome="log_wage", group_a="SEX == 1", group_b="SEX == 2", covariates=[...], categorical=[...], weight="person")` to separate composition (`explained`) from coefficient (`unexplained`) components with 80-rep SDR.
4. **Area Rate–Composition Decomposition (Kitagawa):** Aggregate stratum rates/populations via `aggregate_pums_to_areas(..., output_format="long")` and run `census.disparity.kitagawa_decomposition(...)` to uncover canceling rate vs. composition effects masked by crude differences.
5. **Multi-Group Disparity & WHO HEAT Quadrants:**
   - Run `census.disparity.disparity_measures(...)` across racial/ethnic or educational strata (prefer population-weighted `theil`/`bgv`/`mld`, which are reference-group invariant, over unweighted `idisp`).
   - Run `census.inequality_monitoring.monitoring_measures(...)` (`sii`, `par`, `par_pct`) followed by CI-aware `priority_quadrants(...)` so areas whose 90% CIs span the benchmark are explicitly labeled `"uncertain"`.
