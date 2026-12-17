# Rare-Rate Stabilization, Hotspot Persistence & CDC Aberration Surveillance

Use this recipe when stabilizing noisy rare-event small-area rates (infant mortality, maternal mortality, overdose), classifying persistent vs. emerging hotspots across two surveillance windows, or flagging annual rate spikes.

## Steps

1. **Stabilize noisy rare-event rates via Empirical Bayes (`stabilize_rates`):**
   - Call `stabilize_rates(input_path=..., events_col="deaths", denominator_col="births", model="poisson_gamma", rate_multiplier=1000.0, confidence_level=0.90)`.
   - Cross-check `model="beta_binomial"` for proportions (`0 <= events <= denominator`); for rare events like county infant mortality, Poisson–Gamma and Beta–Binomial converge within `< 0.03` per `1,000` (`REP-156`) while cutting rate SD by `~31%` with `7.4×` stronger shrinkage in small-volume counties.
2. **Classify two-window hotspot trajectories (`hotspot_persistence`):**
   - Supply baseline (`t0`) and follow-up (`t1`) exceedance probabilities `P(risk > threshold)` to `hotspot_persistence(path_t0=..., path_t1=..., prob_cutoff=0.80)`.
   - **Always run both absolute and relative thresholds (`REP-165`):** An absolute floor (e.g., `LE < 73.0 yr`) captures national secular shifts (flagging `638` emerging counties during the 2015–2025 longevity drop), whereas a relative period-`P20` floor isolates structurally trapped persistent hotspots (`270` counties, `64.1%` persistence).
3. **Flag annual surveillance spikes with validated CDC aberration algorithms (`census.surveillance.aberration`):**
   - Run both `method="historical_limits"` (`baseline_years=5`, `validated=True`) and `method="ears_c2"` (`validated=True`).
   - Check the trend first with `joinpoint`: during a post-surge high plateau (e.g., 2022 US overdose mortality), `historical_limits` absorbs elevated recent years into its 5-year baseline while `ears_c2` remains flagged (`EXP-156-1`).
