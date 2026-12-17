# Empirical Replication & Controlled Disparity Calibration Audit

Use this recipe to replicate a published US quantitative finding through Layer A, systematically diagnose any divergence between published and replicated estimates, and record calibrated evidence.

## Steps

1. **Retrieve target study & quantitative claims (Layer B, isolated):**
   - Query the offline SSD literature corpus (`layer_b_openscholar`) to extract the exact study estimand, geographic unit, vintage, sample size, and published point estimate / CI.
2. **Replicate through actual Layer A modules under strict warnings:**
   - Run the matching validated Layer A estimator (`fit_model`, `fit_scpc`, `spatial_scan`, `staggered_did`, `doubly_robust_did_workflow`, `pums_regression`, `check_agreement`, `arcsine_small_area`, `temporal_small_area`, etc.) under `python -W error::RuntimeWarning`.
3. **Diagnose disparities via controlled sensitivity experiments:**
   Test the 6 recurring empirical disparity mechanisms quantified across our 178-study calibration ledger:
   - **Measurement-error attenuation:** Naive OLS vs. `fit_eiv` / `fit_spatial_eiv` / `simex` (`REP-105`, `REP-108`, `REP-131`).
   - **Ecological fallacy inflation:** Aggregate area slope vs. microdata `ecologic_check` (`1.8×–2.4×` inflation in `REP-140`).
   - **Spatial SE deflation:** HC3 OLS vs. `fit_scpc` (`1.9×–2.4×` wider CIs in `REP-158`) or `conley_covariance` (`REP-122`).
   - **Compositional DiD confounding:** Unadjusted DiD (`+0.69 yr`) vs. `doubly_robust_did_workflow` with baseline covariates & state-clustered SEs (`+0.29 yr, p = 0.21` in `REP-163` / Round 215).
   - **Bracket-midpoint Jensen compression:** 2-bracket C17002 FGT vs. continuous-`POVPIP` `fgt_pums_exact` (`-20%` `P2` compression in `REP-162`).
   - **Provider-taxonomy threshold mismatch:** Psychiatrist-only `30,000:1` vs. broad behavioral-health `1,000:1` (`6.3×` under-flagging in `REP-160`, `REP-167`).
4. **Fix any real Layer A bug or warning discovered:**
   - Patch non-frozen `census/` code, add a regression test to `tests/test_stress_zero_se_and_ct_guards.py` or `tests/test_adversarial_layer_a_fuzz.py`, and never emit raw sub-national counts `1–9`.
5. **Record, export & verify:**
   - Log the study, replication run, and disparity experiment in `results/replication_calibration/replication_ledger.sqlite`, run `scripts/export_replication_registry.py`, sync diagrams with `scripts/sync_architecture_diagram.py --update`, and verify `scripts/release_hygiene_check.py`.
