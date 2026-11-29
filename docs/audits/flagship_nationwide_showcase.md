# Flagship Nationwide Multi-Domain Health, Environment & Equity Showcase (`v0.209.1`)

- **Geographic Scope:** All 50 US states + Washington, D.C. (`3,152` county-equivalents; `3,068` with valid life expectancy)
- **Data Sources:** County Health Rankings 2025 (US Census ACS + CDC NCHS + BRFSS + EPA PM2.5)
- **Sealed Local Bundle:** `results/flagship_nationwide_showcase/bundle_manifest.json` (SHA-256 verified)

## Key Empirical Findings
1. **Compounding Multi-Domain Gap:** Counties in the highest combined burden quartile (child poverty, PM2.5 air pollution, lack of broadband access, uninsured rate) face a **6.08-year lower life expectancy** and **1.84x higher premature mortality (YPLL)** than counties in the lowest-burden quartile.
2. **Within-State Inequality Dominates:** **64.3%** of US county life expectancy variance lies *within* states vs. **35.7%** *between* states — demonstrating why small-area county screening is indispensable beyond state-level averages.
3. **Confounding-Adjusted Persistence:** After controlling for `% 65+`, rurality, adult smoking, and 50 State Fixed Effects ($R^2 = 0.657$), each +1 SD increase in multi-domain community burden remains associated with **-1.26 years** of life expectancy (compared to `-3.47` years unadjusted), illustrating how Layer A's confounding & calibration discipline separates structural burden from age/smoking/regional confounding.
