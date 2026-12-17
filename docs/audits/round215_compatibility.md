# Round 215 Compatibility & Governance Audit — Doubly-Robust Clustered DiD & Unified PUMS SDR Aggregator

- **Scope:** Closed the two primary methodological and workflow gaps identified across 178 empirical replications:
  1. **`census.did.doubly_robust_did` (+ MCP tool `doubly_robust_did_workflow`):** Sant'Anna & Zhao (2020) Doubly-Robust 2-period DiD combining L2-regularized logistic IPW propensity balancing with control-group outcome regression and optional CR1 cluster-robust SEs (`t(G - 1)`), reporting pre/post covariate SMD balance and exact compositional shift vs. unadjusted DiD (`REP-163`).
  2. **`census.pums_aggregate` (`aggregate_pums_to_areas` & `fgt_pums_exact`):** Vectorized `np.bincount` 80-replicate ACS SDR aggregator supporting `wide_screener`, `replicate_dict`, and `long` output contracts with built-in small-cell privacy suppression (`min_unweighted_count = 10`), plus exact continuous-`POVPIP` FGT `P0/P1/P2` eliminating the `-20%` `P2` bracket-midpoint bias calibrated in `REP-162`.
- **Backward Compatibility:** Purely additive; existing `difference_in_differences` and `fgt_poverty_severity` APIs unchanged.
- **Verification:** `tests/test_round215.py` passes 100% under `-W error::RuntimeWarning`.
