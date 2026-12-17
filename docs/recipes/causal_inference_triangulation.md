# Causal Inference Triangulation & Quantitative Bias Analysis

Use this workflow when evaluating a policy or socioeconomic exposure across US counties or ACS PUMS microdata and triangulating across multiple identification strategies.

## Steps

1. **Pre-flight & Data Hygiene:** Clean official CHR frames with `census.schema_validator.clean_chr_frame(df, drop_state_totals=True, drop_legacy_ct=True)` and verify `validate_analysis_frame(...)` returns `ok=True`.
2. **Propensity & Overlap Diagnostics:** Run `census.positivity.diagnose(T, Z)` to inspect propensity quantiles, `overlap_coefficient`, `max_weight`, and pre-weighting `smd_before`.
3. **Cross-Estimator ATE / ATO Triangulation:**
   - Run `census.causal.estimate_effect(..., method="aipw")` (doubly-robust ATE).
   - Run `census.positivity.weighted(y, T, Z, weights="overlap")` (exact zero-SMD ATO) and `weights="truncated"` (checking `agreement["flagged"] == False` against G-formula).
   - Cross-check with `census.matching.matching_effect(..., method="nn", estimand="ATT", matches=4)` (Kish `df_eff` intervals).
4. **Natural-Experiment Identification (when applicable):**
   - Sharp/fuzzy cutoff: `census.rdd.regression_discontinuity(..., replicate_prefix="PWGTP", placebo_cutoffs=...)` (verify density test and placebo cutoffs).
   - Policy instrument: `census.causal.iv_slope(...)` + `first_stage_f(...)`; always report the Anderson–Rubin interval (`ar_interval`), especially if `F < 10`.
   - Two-period panel: `doubly_robust_did_workflow` (Sant'Anna & Zhao 2020; never condition on noisy pre-period outcome `y_pre` to avoid Daw–Hatfield regression-to-the-mean bias).
5. **Mediation & Quantitative Bias Analysis:**
   - Test competing pathways with `census.causal.mediation(...)`.
   - Quantify robustness to unmeasured confounding (`census.bias_analysis.e_value(...)`) and survey outcome/exposure misclassification (`census.bias_analysis.misclassification(..., draws=20000)`).
