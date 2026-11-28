# Multi-Component & Island-Aware BYM2 (`B3`) Finite-Sample Validation

- **Design:** 4-component graph (two 4×4 disconnected rook lattices + 2 isolated islands; `n = 34` areas), **`500` Monte Carlo draws per cell** (`2000` total draws).
- **Pre-specified criterion:** Connected 90% CI coverage ∈ `[0.86, 0.94]`, island 90% CI coverage ∈ `[0.86, 0.94]`, `RMSE(BYM2) < RMSE(raw SMR)`, and exceedance precision (`P(RR > 1.2) ≥ 0.80`) ≥ `0.75` in **every** cell.
- **Verdict:** **`PASSED (validated for median E >= 30)`**.

| Median E | σ | φ | Connected 90% Cov | Island 90% Cov | RMSE BYM2 | RMSE Raw SMR | Exc. Prec (≥0.8) | Pass? |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 30 | 0.35 | 0.50 | 0.8957 | 0.8800 | 0.1677 | 0.1901 | 0.9483 | Yes |
| 30 | 0.35 | 0.80 | 0.8941 | 0.9130 | 0.1639 | 0.1908 | 0.9443 | Yes |
| 60 | 0.35 | 0.50 | 0.8962 | 0.8930 | 0.1265 | 0.1351 | 0.9580 | Yes |
| 60 | 0.35 | 0.80 | 0.8926 | 0.9060 | 0.1256 | 0.1366 | 0.9551 | Yes |
