# Multi-State Meta-Analysis, TOST Equivalence, Power/MDE & Federal Designation Accuracy

Use this workflow when synthesizing sub-national estimates across states/regions, testing cross-jurisdiction equivalence, auditing statistical power, or evaluating ACS-based federal eligibility designations.

## Steps

1. **Random-Effects Meta-Analysis & Prediction Intervals:** Run `census.evidence.combine_estimates(estimates, ses, method="hksj", labels=..., leave_one_out=True, small_study_test=True)` to obtain truncated Hartung–Knapp pooled estimates, `Q` / `I²` / Q-profile `tau²` intervals, validated Nagashima–Noma–Furukawa (`nnf`) prediction intervals, and random-effects Egger small-study diagnostics (`k >= 10`).
2. **Meta-Regression for Cross-State Heterogeneity:** When `I²` is high, pass state-level `moderators=[...]` into `combine_estimates` to test competing structural drivers (e.g., state mean income vs. rurality) using truncated Knapp–Hartung permutation p-values and residual `tau²` reduction.
3. **TOST Equivalence & Power / MDE Audit:**
   - Pre-specify a practical equivalence margin and run `census.evidence.equivalence(est1, se1, est2, se2, margin=..., alpha=0.05)` to distinguish true similarity from underpowered non-significance.
   - Run `census.evidence.power(se=..., effect=..., target_power=0.80, alpha=0.10)` to report achieved power and minimum detectable effect (MDE).
4. **Federal High-Need Designation Uncertainty:** Run `census.designation.designation_accuracy(frame, column="poverty_pct", threshold=20.0, se_col="poverty_se", covariates=[...], percent=True)` to compare `point`, conservative `lower`, and Fay–Herriot empirical-Bayes `prob50` / `prob80` rules on PPV vs. sensitivity.
5. **Multiple-Testing State Benchmark Triage:** Run `census.ranking.compare_to_reference(frame, variable, replicates=rep_long, reference="weighted_mean", weights="pop", method="holm")` (and cross-check with `method="simultaneous"` sup-t bands) to account for shared ACS replicate covariance.
