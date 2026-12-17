# Round 218 Compatibility & Hardening Audit

**Summary:** Eliminated silent input-scaling and shape footguns discovered during empirical replication ticks `REP-198`–`REP-246`, added weighted `median`/`quantile` 80-replicate SDR aggregation and Person+Housing schema-normalizing PUMS loader, added population-weighted `table_one` statistics and CHR legacy-CT cleaning, enabled multi-group `by` in `pums_inequality`, and normalized `np.float64` return scalars to pure Python `float` across `rdd`, `positivity`, `causal`, and `evidence`.

## Changes
- `census/pums_aggregate.py`: strict spec-key validation (`_VALID_SPEC_KEYS`), `'kind': 'median'` / `'quantile'` with 80-rep SDR, and `load_pums_person_housing()` (normalizing 2022→2023 `ST -> STATE`, `PUMA20 -> PUMA`, `-9` sentinels, `TYPEHUGQ == 1 & NP >= 1`).
- `census/stratified.py`: shape guard `risks.ndim == 2 and risks.shape[1] == 4` in `additive_interaction`.
- `census/epi_measures.py`: proportion/percentage range guard in `area_marginal_measures`.
- `census/aging_in_place.py`, `census/energy_burden.py`, `census/lead_hazard_screen.py`, `census/evacuation_screen.py`, `census/hard_to_count.py`, `census/utility_vulnerability.py`: `_norm_share` `> 100.5` raw-count guard.
- `census/epi_reporting.py`: optional `weighted_stats: bool = False` in `table_one` (backwards-compatible default).
- `census/schema_validator.py`: added `clean_chr_frame(drop_state_totals=True, drop_legacy_ct=True)`.
- `census/pums_inequality.py`: generalized `by` to `>= 2` groups with `group_summary` table (preserving exact 2-group `gini_difference`).
- `census/rdd.py`, `census/positivity.py`, `census/causal.py`, `census/evidence.py`: pure-Python `_to_py` JSON float normalization.

## Verification
- `tests/test_round218.py` — all unit and regression tests passing under strict `python -W error::RuntimeWarning`.
