# Aggregating ACS PUMS Microdata (80-Replicate SDR) into Area Equity Screens

Use this recipe when computing PUMA- or state-level equity diagnostics (`commuter_burden`, `preschool_access`, `fgt_poverty_severity`, `snap_participation_gap`) directly from ACS PUMS person/household microdata with exact 80-replicate Successive Differences Replication (SDR) standard errors.

## Steps

1. **Vectorized 80-replicate aggregation (`census.pums_aggregate.aggregate_pums_to_areas`):**
   - Define `specs` using `kind="total"`, `"share"`, or `"mean"` with optional `mask`, `den_mask`, and `value_col`.
   - Choose `output_format`:
     - `"wide_screener"` (`{name}` + `{name}_rep1..{name}_rep80`) for `commuter_burden_equity_screen`, `preschool_enrollment_gap_screen`, `real_purchasing_power_gap`, and all `census/workflows_screens.py` MCP tools.
     - `"replicate_dict"` (`(estimates_df, {name: np.ndarray(n, 80)})`) for `fgt_poverty_severity` and `youth_opportunity_index`.
     - `"long"` (`GEOID, variable, estimate, moe, rep_1..rep_80`) for `census.aggregate.aggregate_then_derive`.
2. **Respect small-cell disclosure safety:**
   - Keep `min_unweighted_count=10` (default) so sub-national unweighted counts `1–9` are suppressed to `NaN` automatically before export.
3. **Run exact continuous-`POVPIP` FGT severity (`census.pums_aggregate.fgt_pums_exact`):**
   - Computes exact `P0`, `P1`, `P2`, and `deep_poverty_share` with 80-rep SDR directly from microdata `POVPIP`, eliminating the `-5.6%` `P1` / `-20.0%` `P2` midpoint compression of 2-bracket C17002 tables (`REP-162`).
4. **Pass the saved wide CSV directly to MCP `run_equity_screen`:**
   - Example: `run_equity_screen(screen_name="commuter_burden_equity_screen", input_path="pumas_commute.csv", params={"workers_col": "workers", "transit_commute_min_col": "transit_min", "auto_commute_min_col": "auto_min", "no_vehicle_col": "nonauto_sh", "low_wage_col": "lowinc_sh"})`.
   - Verify `se_method == "acs_80_replicate_sdr"` and inspect `n_cv_unreliable` (`CV > 30%` gating).
