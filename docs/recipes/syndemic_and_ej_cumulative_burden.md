# Syndemic Co-Occurrence, EJ Cumulative Burden & Kulldorff Spatial Scan

Use this recipe when screening for co-occurring public-health crises ("deaths of despair"), CalEnviroScreen-style environmental justice cumulative burden, or statistically validated geographic disease clusters.

## Steps

1. **Screen multi-outcome syndemic co-occurrence (`syndemic_screen`):**
   - Call `syndemic_screen(input_path=..., outcome_cols=["overdose", "suicide", "mental_distress", "ypll"], top_percentile=75.0, alpha=0.05)`.
   - Evaluates all pairwise Spearman correlations with Benjamini–Yekutieli (BY) FDR control (constant outcomes are safely guarded without warning) and flags areas in the top quartile across all domains simultaneously (`REP-154`).
   - *Caution (`EXP-154-1`):* Check geographic divergence before bundling outcomes—adding excessive drinking flips correlations negative in US counties due to Upper Midwest vs. Appalachian geographic separation.
2. **Compute multiplicative EJ Cumulative Burden (`ej_cumulative_burden`):**
   - Call `ej_cumulative_burden(input_path=..., exposure_cols=["pm25", "housing_prob"], sensitivity_cols=["child_pov", "unins", "poor_health"], top_percentile_cutoff=75.0)`.
   - Highlights communities facing **both** high environmental exposure and high socioeconomic sensitivity (`-3.42 yr` life expectancy deficit nationally in `REP-154`).
3. **Validate geographic clusters with Kulldorff Poisson spatial scan (`spatial_scan`):**
   - Call `spatial_scan(input_path=..., cases="od_cases", population="od_pop", max_share=0.50, replicates=999, prespecified=True)` with an explicit `exclude` list and `exclude_rule` for CDC-suppressed (`1–9`) counties—never impute suppressed counts.
   - `max_share=0.50` with `>= 999` replicates and exact denominators is the validated confirmatory setting (`validated_p=True`, `REP-159`); also run `max_share=0.15` as an exploratory localized-core sensitivity check.
