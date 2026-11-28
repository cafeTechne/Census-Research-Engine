# Overnight Pro-Social Engine Sprint Log (2026-11-27 → 2026-11-28)

- **Mode:** Autonomous 15-minute cron (`*/15 * * * *`, max 36 iterations, ~22:25 → ~07:30 EST)
- **Guardrails:** Engine-first, pro-social public-health/open-science focus; **NO `git commit`, NO `git tag`, NO `git push`**; zero AI attribution; zero secrets; zero automated WONDER access; zero raw counts `1–9`; strict Layer B isolation (zero `census/` imports, zero PyTorch in `pyproject.toml`/`requirements.txt`).
- **Verification Gate:** Every implemented round must pass targeted `pytest`, `scripts/release_hygiene_check.py`, and `python -m census doctor --deep --json`.

## Queued Engine Plans (Batch 1: R218–R222)
- [x] **R218:** Spatio-Temporal BYM2 finite-sample calibration (`census/simulation_spatiotemporal_bym2.py`) — measure 90% CI coverage of area-period RRs & global time trend, RMSE vs raw SMR, and suppressed-cell prediction accuracy.
- [x] **R219:** Uncertainty-aware public-health equity targeting (`census/equity_diagnostics.py`) — bounded concentration index (Erreygers/Wagstaff) + ACS replicate-SE reliability-gated priority ranking so resource allocation isn't misled by noisy small-area estimates.
- [x] **R220:** Layer B warm-worker `sync-all` (incremental BGE neural sync for both `papers` and `passages` via `neural_worker` daemon, keeping `vectors.sqlite` 100% synced).
- [x] **R221:** Out-of-sample spatial block cross-validation for BYM2 (`disease_map_cv` in `census/disease_mapping.py`) computing held-out Poisson log-score, RMSE, and 90% predictive coverage.
- [x] **R222:** WCAG accessibility & colorblind-safe palette hardening for `web_choropleth` / `side_by_side_choropleth` (ARIA landmarks, screen-reader summary table, keyboard navigation, zero-CDN CSP preserved).

## Queued Engine Plans (Batch 2: R223–R227)
- [x] **R223:** Grid-integrated hyperparameter uncertainty for `spatiotemporal_bym2` (upgrading EB plug-in to Laplace grid mixture like BYM2 `B2`/`B3` to repair global-trend & area-period 90% CI coverage found in R218).
- [x] **R224:** Public-health data-quality & suppression audit helper (`census/suppression_audit.py`) — quantifies CDC WONDER / ACS small-cell suppression rates by urbanicity/population tier and computes Manski worst-case sensitivity bounds without ever inferring hidden counts 1–9.
- [x] **R225:** Layer B semantic passage retrieval in `rag.py` — fuse dense `psg:*` passage vectors from `vectors.sqlite` with FTS5 passage hits via RRF so full-text JATS XML passages benefit from `BAAI/bge-small-en-v1.5`.
- [x] **R226:** Automated plain-language public-health brief generator (`census/plain_language.py`) — translates validated Layer A results (rate ratios, CIs, exceedance probabilities, CV reliability tiers) into jargon-free, statistically accurate summaries for non-technical community stakeholders.
- [x] **R227:** Reproducible ACS/WONDER schema & codebook validator (`census/schema_validator.py`) — pre-flight validation of county/tract frames for FIPS zero-padding, CT 2022 planning-region vs legacy-county mismatch detection, sentinel codes, and negative-SE/MOE anomalies before modeling.

## Queued Engine Plans (Batch 3: R228–R232)
- [x] **R228:** Small-area bivariate vulnerability & environmental justice screen (`census/ej_screen.py`) — joint exceedance probability $P(X_i > c_X \land Y_i > c_Y)$ with bivariate sampling-error propagation for identifying dual-burden communities (e.g., high poverty + high mortality/PM2.5).
- [x] **R229:** Layer B corpus citation-network hub & seminal-paper detector (`layer_b_openscholar/citation_hubs.py`) — identifies foundational high-citation and high-recency papers per domain topic to guide evidence briefs without manual curation.
- [x] **R230:** Population-weighted vs. area-weighted ecologic sensitivity comparator (`census/weighting_sensitivity.py`) — compares unweighted, population-weighted, and inverse-variance-weighted county regressions side-by-side to flag rural/small-county leverage distortions.
- [x] **R231:** Reproducible audit-bundle cryptographic diff & tamper verifier (`census/bundle_diff.py`) — compares two `results_bundle` directories by SHA-256 manifest, highlighting exact numerical/table/method/citation diffs across engine versions.
- [x] **R232:** Multi-cause false-discovery-rate (Benjamini–Hochberg / Benjamini–Yekutieli) & spatial multiplicity controller (`census/multiplicity.py`) — prevents spurious hotspot/cause-of-death fishing across 10+ outcomes and 3,000+ counties.

## Queued Engine Plans (Batch 4: R233–R237)
- [x] **R233:** Layer B CLI & MCP parity for `citation-hubs` + `sync-all` (exposing `citation_hubs` cleanly in `layer_b_openscholar/__main__.py` and `layer_b_openscholar/mcp_server.py`, strictly zero `census/` imports).
- [x] **R234:** Rural-urban gradient & heterogeneity diagnostic (`census/urban_rural_gradient.py`) — tests monotonic gradient and urban-vs-rural effect-modification interaction (e.g., metro vs. non-metro poverty-mortality slope divergence) with HC3 robust Wald test.
- [x] **R235:** Survey-weighted small-area poverty-gap & Foster–Greer–Thorbecke (FGT) severity indices (`census/poverty_severity.py`) — extends headcount poverty rates with depth ($P_1$) and severity ($P_2$) from ACS income-to-poverty ratio brackets (`C17002`) with replicate-SE propagation.
- [x] **R236:** Excess-mortality baseline & counterfactual averted-deaths estimator (`census/excess_mortality.py`) — computes counterfactual excess deaths and attributable mortality share relative to a benchmark stratum (e.g., lowest-poverty quintile) with Poisson/delta 90% CIs.
- [x] **R237:** Engine-wide Layer B isolation & governance static guard (`tests/test_governance_invariants.py`) — AST-verifies zero `census` imports across all `layer_b_openscholar/*.py`, zero PyTorch/Transformers in `pyproject.toml`/`requirements.txt`, and zero AI attribution strings across tracked modules.

## Queued Engine Plans (Batch 5: R238–R242)
- [x] **R238:** Small-area housing cost-burden & displacement risk index (`census/housing_vulnerability.py`) — combines ACS rent/mortgage cost-burden (`B25070`/`B25091`), overcrowding, and tenure mix with SDR replicate-SE propagation and CV reliability gating.
- [x] **R239:** Spatial spillover & neighbor-exposure decomposition (`census/spatial_spillover.py`) — decomposes total area-level association into own-area direct effect vs. queen-neighbor spatial lag ($WX$) indirect spillover effect with HC3 robust inference.
- [x] **R240:** Layer B automated evidence-contradiction & heterogeneity detector (`layer_b_openscholar/evidence_synthesis.py`) — groups retrieved RAG papers by methodological design (ecological vs. microdata/causal vs. spatial BYM2/SAE) and surfaces methodological tensions across abstracts.
- [x] **R241:** Small-area maternal & infant health surveillance rate stabilizer (`census/rate_stabilizer.py`) — empirical-Bayes Beta-Binomial & Poisson-Gamma shrinkage for rare event rates (e.g., infant/maternal mortality) with exact credible intervals and shrinkage diagnostics.
- [x] **R242:** End-to-end pro-social public-health audit pipeline (`census/public_health_audit.py`) — chains `validate_analysis_frame` → `suppression_audit` → `confounding_adjustment_screen` → `weighting_sensitivity` → `adjust_multiplicity` → `summarize_plain_language` into one reproducible diagnostic report.

## Queued Engine Plans (Batch 6: R243–R247)
- [x] **R243:** Digital-divide & telehealth readiness small-area gap analyzer (`census/digital_divide.py`) — quantifies household broadband/device access gaps (`B28002`) alongside elderly/rural/poverty vulnerability with SDR replicate-SE propagation.
- [x] **R244:** Food-access & SNAP participation gap diagnostic (`census/food_access_gap.py`) — compares SNAP participation rates against poverty/deep-poverty baselines to identify under-enrolled communities with sampling-error-aware gap intervals.
- [x] **R245:** Transit & healthcare spatial accessibility gravity score (`census/spatial_access.py`) — lightweight two-step floating catchment area (2SFCA) accessibility score over county/tract centroids and provider supply counts (zero external routing API needed).
- [x] **R246:** Layer B SSD periodic maintenance & corpus-growth telemetry (`layer_b_openscholar/corpus_report.py`) — generates a concise JSON/Markdown health & growth digest (dedupe status, BGE vector coverage, full-text passage coverage, top rising topics).
- [x] **R247:** Reproducible overnight engine test sweep & `census/references.py` bibliographic coverage audit — verifies all new overnight modules, tests, governance invariants, and clean `doctor --deep` parity.

## Queued Engine Plans (Batch 7: R248–R252)
- [x] **R248:** Environmental heat-vulnerability & energy-burden index (`census/climate_vulnerability.py`) — combines elderly/alone share, poverty, older housing stock (`B25034`), and lack of vehicle access into an extreme-heat emergency-planning priority score with SDR SEs.
- [x] **R249:** Small-area disability & caregiver support gap screen (`census/disability_access.py`) — quantifies ambulatory/cognitive/independent-living disability prevalence alongside poverty and vehicle/broadband barriers for ADA & social-services planning.
- [x] **R250:** Layer B evidence-synthesis CLI & MCP wiring (`evidence_synthesis` tool in `layer_b_openscholar/mcp_server.py` & `synthesize-evidence` CLI in `__main__.py`, strictly zero `census/` imports).
- [x] **R251:** Small-area educational attainment & workforce pipeline disparity diagnostic (`census/education_equity.py`) — computes tract/county educational attainment gaps, Dissimilarity/Theil educational inequality, and SDR-propagated CIs.
- [x] **R252:** Automated morning-ready executive changelog & overnight capability summary (`docs/audits/overnight_engine_morning_summary.md`) — summarizes every new module, test count, SSD corpus growth, and verification gate status for owner review.

## Queued Engine Plans (Batch 8: R253–R257)
- [x] **R253:** Small-area maternal/childcare desert & young-family burden screen (`census/childcare_burden.py`) — combines under-5 population, single-parent household share, poverty, and housing burden with SDR SEs & CV gating.
- [x] **R254:** Multi-period convergence & inequality-change tracker (`census/inequality_trends.py`) — tests whether county/tract socioeconomic or mortality gaps narrowed or widened across two periods (sigma-convergence + beta-convergence regression with HC3 SEs).
- [x] **R255:** Small-area linguistic isolation & public-health translation priority screen (`census/language_access.py`) — identifies communities with elevated limited-English-proficiency (LEP) household shares (`C16002`) for multilingual public-health outreach with CV reliability gating.
- [x] **R256:** Layer B SSD periodic dedupe + warm-worker `sync-all` maintenance pass — keeps `index.sqlite` and `vectors.sqlite` freshly deduplicated and 100% BGE-synced after overnight mining cycles.
- [x] **R257:** Small-area composite resilience & social-capital balance sheet (`census/community_resilience.py`) — integrates protective factors (broadband, health insurance, owner-occupancy, educational attainment) alongside vulnerability scores for asset-based community planning.

## Queued Engine Plans (Batch 9: R258–R262)
- [x] **R258:** Small-area health-insurance coverage & Medicaid/uninsured gap screen (`census/insurance_gap.py`) — analyzes ACS uninsured shares (`B27001`/`S2701`) stratified by poverty/rurality with SDR SEs and outreach priority ranking.
- [x] **R259:** Spatial hotspot persistence & emerging-cluster detector (`census/hotspot_persistence.py`) — compares BYM2 exceedance probabilities across two time windows to classify areas as `persistent_hotspot`, `emerging_hotspot`, `improving`, or `stable_low`.
- [x] **R260:** Layer B corpus-digest CLI & MCP parity (`corpus_digest` tool in `layer_b_openscholar/mcp_server.py` → 25 Layer B tools & `corpus-digest` CLI in `__main__.py`, zero `census/` imports).
- [x] **R261:** Small-area commuting & transit-dependence vulnerability screen (`census/transit_equity.py`) — combines long-commute share (`B08303` >= 60 min), zero-vehicle households, and low-wage worker share with SDR SEs.
- [x] **R262:** Uncertainty-aware small-area league-table rank intervals (`census/rank_intervals.py`) — Monte Carlo / parametric bootstrap 90% rank intervals for county/tract rankings so noisy rank differences are never overstated as real.

## Queued Engine Plans (Batch 10: R263–R267)
- [x] **R263:** Small-area environmental-justice cumulative-burden percentile index (`census/cumulative_burden.py`) — CalEnviroScreen-style multiplicative Exposure × Population-Sensitivity index with uncertainty propagation & CV gating.
- [x] **R264:** Small-area veteran & senior service-need screen (`census/veteran_senior_need.py`) — combines veteran poverty/disability prevalence with senior living-alone and rurality indicators for VA/Area Agency on Aging outreach.
- [x] **R265:** Automated ACS reliability-tier summary & suppression-safe disclosure table (`census/disclosure_table.py`) — formats any small-area frame into a publication-ready disclosure-safe table (redacting counts 1–9, tagging high-CV estimates, emitting Markdown/CSV).
- [x] **R266:** Layer B multi-query research landscape matrix (`layer_b_openscholar/landscape_matrix.py`) — runs a batch of related domain queries across Layer B Hybrid RAG and outputs a structured coverage/evidence-density matrix (zero `census/` imports).
- [x] **R267:** Small-area spatial equity Gini & Atkinson inequality decomposition (`census/atkinson_equity.py`) — computes Atkinson ($A_\varepsilon$, configurable inequality aversion $\varepsilon \in \{0.5, 1.0, 2.0\}$) and weighted Gini across counties/tracts with 80-replicate SDR SEs.

## Queued Engine Plans (Batch 11: R268–R272)
- [x] **R268:** Small-area mental-health & deaths-of-despair syndemic co-occurrence screen (`census/syndemic_screen.py`) — evaluates joint clustering and rank correlation across overdose, suicide, and alcohol-induced mortality with multiplicity-adjusted p-values.
- [x] **R269:** Small-area school-age & youth opportunity index (`census/youth_opportunity.py`) — combines disconnected-youth share, child poverty, broadband access, and household educational attainment with SDR SEs for youth investment targeting.
- [x] **R270:** Spatial boundary-mismatch & vintage-alignment preflight checker (`census/vintage_checker.py`) — inspects two area frames (e.g., ACS 2024 vs. WONDER 2018–2022) and flags missing GEOIDs, CT legacy/planning-region mismatches, and Alaska/South Dakota historical FIPS renames before merging.
- [x] **R271:** Layer B evidence-gap & fresh-literature watch digest (`layer_b_openscholar/landscape_matrix.py` CLI/MCP wiring) — exposes `landscape_matrix` in `layer_b_openscholar/mcp_server.py` (26 Layer B tools) & `__main__.py` (zero `census/` imports).
- [x] **R272:** Small-area rent-to-income & affordable-housing supply deficit estimator (`census/housing_gap.py`) — estimates the gap between low-income renter households and affordable housing units at 30% of area median income thresholds with SDR SEs.

## Queued Engine Plans (Batch 12: R273–R277)
- [x] **R273:** Small-area health-workforce & primary-care shortage ratio screen (`census/workforce_shortage.py`) — compares HRSA-style population-to-provider thresholds (e.g., 3,500:1 primary care, 30,000:1 mental health) and computes exact provider deficits per county.
- [x] **R274:** Cross-area socioeconomic mobility & opportunity-gap decomposition (`census/mobility_gap.py`) — compares income-to-rent, educational attainment, and broadband/employment indicators across urban/suburban/rural tiers with Kruskal–Wallis & pairwise Mann–Whitney BY-adjusted tests.
- [x] **R275:** Layer B offline RAG regression benchmark & determinism test (`tests/test_layer_b_rag_determinism.py`) — verifies SHA-256 determinism of `query_hybrid_rag`, DOI collapsing, semantic passage RRF, and `second_stage_reranker` ordering.
- [x] **R276:** Small-area air-quality & respiratory burden sensitivity screen (`census/respiratory_screen.py`) — pairs particulate/environmental exposure with asthma/CLRD mortality and elderly/child population shares using HC3 Poisson RR + confounding screen.
- [x] **R277:** Comprehensive pre-morning verification sweep across ALL overnight modules (`R213–R276`) + SSD corpus final dedupe/sync check before writing `R252` morning executive summary.

## Queued Engine Plans (Batch 13: R278–R282)
- [x] **R278:** Small-area maternal & prenatal care desert screen (`census/maternal_access.py`) — combines women-of-reproductive-age population, poverty, uninsured share, zero-vehicle share, and OB/GYN/birthing-facility distance into a maternal-care priority score with SDR SEs & CV gating.
- [x] **R279:** Rural hospital closure travel-time & surge-load impact simulator (`census/hospital_impact.py`) — simulates removing one or more facility nodes in a Haversine catchment network to quantify newly created care deserts, added travel distance, and neighbor-hospital surge load.
- [x] **R280:** Regional price-parity (RPP) & real-income purchasing-power gap diagnostic (`census/real_income_gap.py`) — adjusts nominal ACS median household income by BEA-style regional price parities (or housing-cost proxies) to compare real purchasing-power poverty and inequality with SDR SEs.
- [x] **R281:** Layer B MCP schema & docstring parity validator (`tests/test_layer_b_mcp_parity.py`) — statically verifies that every registered Layer B MCP tool in `layer_b_openscholar/mcp_server.py` has valid JSON schema properties, non-empty descriptions, callable dispatch handlers, and zero `census/` imports.
- [x] **R282:** Small-area CDC-SVI-style 4-theme social vulnerability builder (`census/svi_builder.py`) — computes transparent percentile-ranked vulnerability across Socioeconomic, Household Characteristics, Racial/Ethnic Minority & Language, and Housing/Transportation themes with 80-replicate SDR uncertainty bands.

## Queued Engine Plans (Batch 14: R283–R287)
- [x] **R283:** Small-area lead-paint & older-housing environmental hazard screen (`census/lead_hazard_screen.py`) — combines pre-1980 / pre-1960 housing stock (`B25034`), under-6 child population, and poverty share into a childhood lead-exposure priority screen with SDR SEs & CV gating.
- [x] **R284:** Small-area emergency-preparedness & evacuation vulnerability screen (`census/evacuation_screen.py`) — combines zero-vehicle households, mobile-home/multi-unit share, elderly living-alone, disability, and LEP shares for disaster-evacuation resource planning.
- [x] **R285:** Small-area occupational & essential-worker exposure screen (`census/workforce_exposure.py`) — evaluates high-contact/outdoor-labor industry shares alongside uninsured and crowded-housing indicators with SDR SEs & CV gating.
- [x] **R286:** Layer B citation-export formatter (`layer_b_openscholar/bibtex_export.py`) — exports Layer B Hybrid RAG or citation-hub paper sets into clean, deterministic BibTeX and CSL-JSON bibliographies with DOI verification (strictly zero `census/` imports).
- [x] **R287:** Small-area public-library & community-anchor access diagnostic (`census/community_anchor_access.py`) — combines Haversine distance to public libraries/community centers with broadband-desert and low-income shares to prioritize digital-inclusion hubs.

## Queued Engine Plans (Batch 15: R288–R292)
- [x] **R288:** Layer B BibTeX/CSL export CLI & MCP parity (`export_bibtex` tool in `layer_b_openscholar/mcp_server.py` → 27 Layer B tools & `export-bibtex` CLI in `__main__.py`, zero `census/` imports).
- [x] **R289:** Small-area broadband-subsidy & low-income affordability gap screen (`census/broadband_affordability.py`) — identifies high-poverty, high-no-internet communities eligible for lifeline/digital-equity outreach with SDR SEs.
- [x] **R290:** Small-area water/plumbing & utility-infrastructure vulnerability screen (`census/utility_vulnerability.py`) — combines incomplete-plumbing/kitchen (`B25047`/`B25051`) and high energy-cost burden shares with poverty & rurality indicators.
- [x] **R291:** Layer A public-health screen registry & discovery catalog (`census/screen_catalog.py`) — machine-readable registry of all overnight pro-social small-area screens with required ACS inputs, SE propagation mode, and governance tags.
- [x] **R292:** End-to-end Layer A + Layer B reproducible morning benchmark smoke script (`scripts/verify_overnight_engine.py`) — runs a clean offline verification across representative Layer A screens and Layer B RAG/BibTeX tools without mutating repo state.

## Queued Engine Plans (Batch 16: R293–R297 — Morning Continuation 07:30 → 11:30 EST)
- [x] **R293:** Small-area mental-health & behavioral-care desert screen (`census/behavioral_health_access.py`) — combines mental-health provider shortage ratios, deaths-of-despair or distress rates, uninsured share, and rurality with SDR SEs & CV gating.
- [x] **R294:** Small-area energy-burden & winter/summer utility-shutoff risk index (`census/energy_burden.py`) — computes median utility cost-to-income ratio, older-housing inefficiency share, and poverty share for LIHEAP outreach targeting with SDR SEs.
- [x] **R295:** Small-area civic-participation & census-hard-to-count (HTC) response-rate risk screen (`census/hard_to_count.py`) — combines renter share, multi-unit housing, LEP, poverty, and no-broadband shares into a Census/outreach hard-to-count index with SDR SEs.
- [x] **R296:** Layer B topical evidence-brief batch generator (`layer_b_openscholar/topic_briefs.py`) — generates deterministic Markdown evidence briefs with BibTeX appendices for a list of public-health queries from the local SSD corpus (strictly zero `census/` imports).
- [x] **R297:** Small-area spatial disparity decomposition (Theil between-state vs. within-state) (`census/spatial_theil.py`) — decomposes national or multi-state inequality into between-region and within-region Theil $T$ components with 80-replicate SDR 90% CIs.

## Queued Engine Plans (Batch 17: R298–R302)
- [x] **R298:** Small-area prescription-drug & pharmacy desert screen (`census/pharmacy_access.py`) — combines Haversine distance to nearest pharmacy, elderly/chronic-need share, zero-vehicle share, and poverty into a pharmacy-desert outreach priority index with SDR SEs.
- [x] **R299:** Small-area school-meal & child food-insecurity eligibility screen (`census/child_nutrition_gap.py`) — identifies high-child-poverty, low-SNAP-uptake communities eligible for Community Eligibility Provision (CEP) universal school meals with SDR SEs.
- [x] **R300:** Small-area wildfire/flood insurance-gap & coastal/rural hazard exposure screen (`census/disaster_resilience_gap.py`) — pairs hazard exposure percentiles with renter/mobile-home/low-income vulnerability and low-asset cushions for FEMA BRIC grant prioritization.
- [x] **R301:** Layer B topic-briefs CLI & MCP parity (`generate_topic_briefs` in `layer_b_openscholar/mcp_server.py` → 28 Layer B tools & `topic-briefs` CLI in `__main__.py`, strictly zero `census/` imports).
- [x] **R302:** Small-area multi-year ACS demographic turnover & gentrification-displacement pressure index (`census/displacement_pressure.py`) — compares rent growth, college-educated share shift, and low-income renter vulnerability across two ACS vintages with significance testing.

## Queued Engine Plans (Batch 18: R303–R307)
- [x] **R303:** Small-area oral-health & dental-care desert screen (`census/dental_access.py`) — combines HRSA 5,000:1 dental shortage ratios, child/elderly population shares, uninsured share, and poverty with exact FTE deficits & SDR SEs.
- [x] **R304:** Small-area homeownership & generational-wealth equity gap diagnostic (`census/homeownership_gap.py`) — compares subgroup or cross-area homeownership rates, median home values, and mortgage cost-burden gaps with 80-replicate SDR 90% CIs.
- [x] **R305:** Small-area public-transit job-access & commuter-burden equity diagnostic (`census/commuter_burden.py`) — evaluates transit vs. auto commute-time gaps, zero-vehicle worker share, and low-wage earner share with SDR SEs.
- [x] **R306:** Layer B corpus domain-coverage & gap alert checker (`layer_b_openscholar/coverage_alerts.py`) — scans the local SSD SQLite index against required public-health topic domains and flags under-covered or stale domains (`< min_papers` or low recent-year share; strictly zero `census/` imports).
- [x] **R307:** Small-area social-isolation & aging-in-place vulnerability index (`census/aging_in_place.py`) — combines 65+/75+ living-alone, ambulatory disability, pre-1980 housing, no-vehicle, and no-broadband shares with 80-replicate SDR SEs & CV gating.

## Queued Engine Plans (Batch 19: R308–R312)
- [x] **R308:** Layer B coverage-alerts CLI & MCP parity (`coverage_alerts` in `layer_b_openscholar/mcp_server.py` → 29 Layer B tools & `coverage-alerts` CLI in `__main__.py`, strictly zero `census/` imports).
- [x] **R309:** Small-area rural broadband-to-telehealth & chronic-disease dual-gap screen (`census/telehealth_chronic_gap.py`) — pairs chronic-disease prevalence/mortality with broadband deserts and primary-care distance to prioritize mobile clinics & satellite telehealth hubs.
- [x] **R310:** Small-area early-childhood preschool (ages 3–4) enrollment gap screen (`census/preschool_access.py`) — identifies low preschool enrollment (`B14003`), high child-poverty, and working-parent communities for Head Start / Pre-K expansion with SDR SEs.
- [x] **R311:** Small-area opioid/overdose harm-reduction & naloxone distribution priority screen (`census/harm_reduction_priority.py`) — pairs stabilized overdose mortality rates with rurality, uninsured share, and hospital distance (never emitting raw counts 1–9).
- [ ] **R312:** Update `census/screen_catalog.py` with all morning-continuation screens (`R289–R311`) and verify 100% catalog ↔ `census.__init__` export parity.

## Queued Engine Plans (Batch 20: R313–R317)
- [ ] **R313:** Small-area air-conditioning / cooling-center desert & extreme-heat equity screen (`census/cooling_center_access.py`) — combines Haversine distance to cooling centers with elderly-alone, poverty, and pre-1980 housing shares with 80-replicate SDR SEs.
- [ ] **R314:** Small-area community-health-worker (CHW) & mobile-clinic site-selection optimizer (`census/mobile_clinic_optimizer.py`) — greedy maximum-coverage facility-location selector over Haversine catchments weighted by composite vulnerability × population.
- [ ] **R315:** Small-area green-space / park-access & urban-heat equity screen (`census/greenspace_equity.py`) — compares neighborhood tree-canopy/park access against poverty and renter shares using Erreygers/rank-disparity diagnostics & SDR SEs.
- [ ] **R316:** Layer B reproducibility & corpus-snapshot manifest exporter (`layer_b_openscholar/corpus_snapshot.py`) — writes a compact cryptographic snapshot JSON (paper count, passage count, vector counts, schema version, top-topic hashes) for audit trails (strictly zero `census/` imports).
- [ ] **R317:** Final 11:30 AM comprehensive verification sweep across ALL tests (`test_round21*..31*.py` + governance + Layer B determinism/MCP parity), live SSD `dedupe-corpus && sync-all && coverage-alerts`, and refreshed `docs/audits/overnight_engine_morning_summary.md`.

## Completed Rounds Log
- **Iteration 1 (2026-11-27 22:30 EST) — R218 & R219:**
  - `R218`: Built `census/simulation_spatiotemporal_bym2.py`. 20-draw calibration (`n=19, T=4, E=50`): `rmse_st_bym2=0.1047` vs `rmse_raw_smr=0.1467` (29% RMSE reduction), `global_trend_bias=-0.00394`, `coverage_observed_90=0.8576`, `coverage_suppressed_90=0.8625`, `coverage_global_trend_90=0.75` (honest EB under-coverage logged; queued `R223` grid-integration upgrade).
  - `R219`: Built `census/equity_diagnostics.py` (`erreygers_concentration_index` with ACS 80-replicate SDR SEs + `equity_priority_screen` ranking by exceedance probability and flagging CV > 30% areas) and exported in `census/__init__.py`.
  - Verification: `tests/test_round218_219.py` (`3 passed in 1.76s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 2 (2026-11-27 22:47 EST) — R220 & R221:**
  - `R220`: Added `sync_all_vectors()` & `sync-all` CLI in `layer_b_openscholar/vector_store.py` & `__main__.py` (using warm `neural_worker` via `SubprocessNeuralEmbedder`), and fixed `audit_and_compact_corpus()` in `maintenance.py` so `psg:*` passage vectors are never pruned as orphans.
  - `R221`: Added `disease_map_cv()` (BFS spatially contiguous block CV via BYM2 native missing-count prediction, reporting held-out Poisson log-score, RMSE/MAE vs. null, and 90% predictive coverage) in `census/disease_mapping.py` & exported in `census/__init__.py`.
  - Verification: `tests/test_round220_221.py` (`2 passed`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`). Live SSD `sync-all` completed cleanly: `papers_synced=964`, `passages_synced=1,429` → **`5,784`** `BAAI/bge-small-en-v1.5` vectors (`10,139` total rows in `vectors.sqlite`).
- **Iteration 3 (2026-11-27 23:02 EST) — R222 & R223 (replenished Batch 3 R228–R232):**
  - `R222`: Hardened `census/web_maps.py` (`web_choropleth` & `side_by_side_choropleth`) with `<main role="main">`, `aria-live="polite"` status tooltip, `<details>` WCAG screen-reader data summary table (`<th scope="col">`), iframe `title`/`aria-label`, and `COLORBLIND_SAFE_CMAPS` (`viridis` default on side-by-side) while preserving zero-CDN CSP.
  - `R223`: Upgraded `census/spatiotemporal_bym2.py` to default `method="grid"` (Laplace grid mixture via law of total variance). 20-draw calibration improved `coverage_observed_90` `0.8576 → 0.8792`, `coverage_suppressed_90` `0.8625 → 0.9250`, `coverage_global_trend_90` `0.75 → 0.95`, and lowered RMSE `0.1047 → 0.1029` vs raw SMR `0.1467`.
  - Verification: `tests/test_round204/216/218_219/222_223.py` (`7 passed in 1.96s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 4 (2026-11-27 23:16 EST) — R224 & R225:**
  - `R224`: Built `census/suppression_audit.py` (`suppression_audit` quantifying area & population suppression shares overall and by stratum + aggregate Manski `[0, 9]` worst-case rate bounds without inferring individual hidden cells) and exported in `census/__init__.py`.
  - `R225`: Added `item_kind="paper"|"passage"|"all"` partitioning to `layer_b_openscholar/vector_store.py:search()` (keeping `psg:*` rows out of paper hits) and wired RRF fusion of FTS5 + dense `psg:*` passage vectors into `layer_b_openscholar/rag.py`.
  - Verification: `tests/test_round220_221/224_225.py` (`4 passed in 1.63s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 5 (2026-11-27 23:31 EST) — R226 & R227:**
  - `R226`: Built `census/plain_language.py` (`summarize_plain_language` translating confounding screens, BYM2 disease maps, equity priority screens, suppression audits, and spatio-temporal BYM2 trends into jargon-free, uncertainty-honest community briefs) and exported in `census/__init__.py`.
  - `R227`: Built `census/schema_validator.py` (`validate_analysis_frame` catching unpadded FIPS, mixed CT legacy/planning-region codes, uncleaned Census sentinels, negative SE/MOE, duplicate GEOIDs, and non-positive populations) and exported in `census/__init__.py`.
  - Verification: `tests/test_round226_227.py` (`2 passed in 1.45s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 6 (2026-11-27 23:45 EST) — R228 & R229 (replenished Batch 4 R233–R237):**
  - `R228`: Built `census/ej_screen.py` (`bivariate_ej_screen` computing joint exceedance probabilities $P(X_i > c_X \land Y_i > c_Y)$ for independent or correlated errors + CV gating) and exported in `census/__init__.py`.
  - `R229`: Built `layer_b_openscholar/citation_hubs.py` (`detect_citation_hubs` surfacing seminal high-citation hubs, recent high-velocity rising papers, and top papers per miner topic; zero `census/` imports).
  - Verification: `tests/test_round228_229.py` (`2 passed in 1.48s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 7 (2026-11-28 00:01 EST) — R230 & R231:**
  - `R230`: Built `census/weighting_sensitivity.py` (`weighting_sensitivity` comparing unweighted OLS, population-weighted WLS, and optional IVW WLS with HC3 SEs, effective-$n$ concentration ratio, and sign-reversal flagging) and exported in `census/__init__.py`.
  - `R231`: Built `census/bundle_diff.py` (`diff_results_bundles` verifying SHA-256 bundle integrity and computing file-level & numeric JSON diffs across `results_bundle` versions) and exported in `census/__init__.py`.
  - Verification: `tests/test_round230_231.py` (`2 passed in 1.47s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 8 (2026-11-28 00:16 EST) — R232 & R233 (replenished Batch 5 R238–R242):**
  - `R232`: Built `census/multiplicity.py` (`adjust_multiplicity` supporting Benjamini–Yekutieli `by`, Benjamini–Hochberg `bh`, and Holm–Bonferroni `holm` FWER control) and exported in `census/__init__.py`.
  - `R233`: Exposed `citation_hubs` in `layer_b_openscholar/mcp_server.py` (23 Layer B MCP tools) and `citation-hubs` in `layer_b_openscholar/__main__.py` (zero `census/` imports).
  - Verification: `tests/test_round194/232_233.py` (`3 passed in 1.59s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 9 (2026-11-28 00:31 EST) — R234 & R235:**
  - `R234`: Built `census/urban_rural_gradient.py` (`urban_rural_effect_modification` fitting HC3 Poisson GLM with `exposure x rural` interaction, stratum-specific RRs, and ratio-of-RRs heterogeneity test) and exported in `census/__init__.py`.
  - `R235`: Built `census/poverty_severity.py` (`fgt_poverty_severity` computing FGT $P_0$/$P_1$/$P_2$ and deep-poverty share from ACS `C17002` brackets with 80-replicate SDR SEs/CIs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round234_235.py` (`2 passed in 1.49s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 10 (2026-11-28 00:45 EST) — R236 & R237:**
  - `R236`: Built `census/excess_mortality.py` (`excess_mortality_counterfactual` computing counterfactual excess deaths & population-attributable fraction vs. benchmark stratum with exact Poisson delta-method CIs) and exported in `census/__init__.py`.
  - `R237`: Built `tests/test_governance_invariants.py` AST-verifying zero `census` imports across `layer_b_openscholar/`, zero PyTorch/Transformers in `pyproject.toml`/`requirements.txt`, and zero AI attribution strings across both packages.
  - Verification: `tests/test_round236.py` + `tests/test_governance_invariants.py` (`4 passed in 1.57s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 11 (2026-11-28 01:01 EST) — R238 & R239 (replenished Batch 6 R243–R247):**
  - `R238`: Built `census/housing_vulnerability.py` (`housing_vulnerability_index` combining ACS 30%/50% cost burden, renter share, and optional overcrowding with 80-replicate SDR SEs and CV gating) and exported in `census/__init__.py`.
  - `R239`: Built `census/spatial_spillover.py` (`spatial_spillover_decomposition` SLX model decomposing own-area direct vs. neighbor-lag spillover vs. total effect with HC3 SEs & island support) and exported in `census/__init__.py`.
  - Verification: `tests/test_round238_239.py` (`2 passed in 1.43s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 12 (2026-11-28 01:15 EST) — R240 & R241:**
  - `R240`: Built `layer_b_openscholar/evidence_synthesis.py` (`synthesize_evidence_tensions` classifying abstracts by study design and surfacing directional & cross-level ecologic/microdata tensions; strictly zero `census/` imports).
  - `R241`: Built `census/rate_stabilizer.py` (`stabilize_rare_rates` Empirical-Bayes Poisson-Gamma & Beta-Binomial conjugate rate shrinkage with exact credible intervals & shrinkage weights) and exported in `census/__init__.py`.
  - Verification: `tests/test_round240_241.py` + `tests/test_governance_invariants.py` (`5 passed in 1.58s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 13 (2026-11-28 01:31 EST) — R242 & R243 (replenished Batch 7 R248–R252):**
  - `R242`: Built `census/public_health_audit.py` (`run_public_health_audit` chaining schema validation, suppression Manski audit, confounding screen, weighting sensitivity, counterfactual excess mortality, and plain-language summary with SHA-256 hash) and exported in `census/__init__.py`.
  - `R243`: Built `census/digital_divide.py` (`telehealth_readiness_screen` combining broadband, device, elderly, and poverty barriers with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round242_243.py` (`2 passed in 1.48s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 14 (2026-11-28 01:46 EST) — R244 & R245:**
  - `R244`: Built `census/food_access_gap.py` (`snap_participation_gap` comparing SNAP participation against eligible/poverty baselines with SE-propagated gap CIs, probability of under-enrollment, and estimated unreached households) and exported in `census/__init__.py`.
  - `R245`: Built `census/spatial_access.py` (`two_step_floating_catchment` 2SFCA / Gaussian E2SFCA healthcare & transit accessibility per 10,000 residents via Haversine distance, flagging zero-access deserts; zero external routing API) and exported in `census/__init__.py`.
  - Verification: `tests/test_round244_245.py` (`2 passed in 1.46s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 15 (2026-11-28 02:01 EST) — R246 & R247:**
  - `R246`: Built `layer_b_openscholar/corpus_report.py` (`build_corpus_digest` combining corpus health, vector parity, full-text passage counts, and rising citation hubs; zero `census/` imports). Live SSD telemetry: `4,355` papers (`87.7%` DOI, `91.9%` abstract), `1,429` passages across `74` docs, `5,784` `BAAI/bge-small-en-v1.5` vectors, `28` miner cycles.
  - `R247`: Ran full overnight test sweep across all 21 overnight test files (`R213–R246` + `test_governance_invariants.py`): **`44 passed in 2.92s`**, `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 16 (2026-11-28 02:15 EST) — R248 & R249 (replenished Batch 8 R253–R257):**
  - `R248`: Built `census/climate_vulnerability.py` (`heat_vulnerability_index` combining elderly/alone, poverty, pre-1980 housing, and no-vehicle shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R249`: Built `census/disability_access.py` (`disability_support_screen` combining disability prevalence with poverty, no-vehicle, and no-broadband barriers + CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round248_249.py` (`2 passed in 1.46s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 17 (2026-11-28 02:31 EST) — R250 & R251:**
  - `R250`: Exposed `evidence_synthesis` in `layer_b_openscholar/mcp_server.py` (24 Layer B MCP tools) and `synthesize-evidence` CLI in `layer_b_openscholar/__main__.py` (zero `census/` imports).
  - `R251`: Built `census/education_equity.py` (`education_equity_diagnostic` computing population-weighted Theil inequality, P90–P10 bachelor's gap, educational deficit score, and 80-replicate SDR CIs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round250_251.py` + `tests/test_governance_invariants.py` (`5 passed in 1.61s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 18 (2026-11-28 02:46 EST) — R253 & R254 (replenished Batch 9 R258–R262):**
  - `R253`: Built `census/childcare_burden.py` (`childcare_burden_screen` combining under-5 share, single-parent share, child poverty, and housing cost burden with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R254`: Built `census/inequality_trends.py` (`inequality_convergence_test` evaluating sigma-convergence dispersion change + HC3 beta-convergence OLS/WLS across two periods) and exported in `census/__init__.py`.
  - Verification: `tests/test_round253_254.py` (`2 passed in 1.50s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 19 (2026-11-28 03:01 EST) — R255, R256 & R257:**
  - `R255`: Built `census/language_access.py` (`language_access_screen` identifying Title VI LEP safe-harbor areas, primary language group, estimated LEP households, and CV flags) and exported in `census/__init__.py`.
  - `R256`: Ran live SSD `dedupe-corpus` + warm-worker `sync-all` (`4,355` papers, `0` duplicates, `0` orphans, `10,139` vectors including `5,784` `BAAI/bge-small-en-v1.5` dense vectors).
  - `R257`: Built `census/community_resilience.py` (`community_resilience_balance_sheet` pairing protective assets against structural vulnerability into 4 asset-based planning quadrants) and exported in `census/__init__.py`.
  - Verification: `tests/test_round255_257.py` (`2 passed in 1.51s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 20 (2026-11-28 03:16 EST) — R258 & R259 (replenished Batch 10 R263–R267):**
  - `R258`: Built `census/insurance_gap.py` (`uninsured_outreach_screen` ranking small areas by probability of exceeding uninsured benchmark, estimated uninsured residents, and 80-replicate SDR SEs/CV flags) and exported in `census/__init__.py`.
  - `R259`: Built `census/hotspot_persistence.py` (`classify_hotspot_persistence` classifying areas into `persistent_hotspot`, `emerging_hotspot`, `improving`, `stable_low` across two BYM2 windows) and exported in `census/__init__.py`.
  - Verification: `tests/test_round258_259.py` (`2 passed in 1.47s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 21 (2026-11-28 03:31 EST) — R260 & R261:**
  - `R260`: Exposed `corpus_digest` in `layer_b_openscholar/mcp_server.py` (25 Layer B MCP tools) and `corpus-digest` CLI in `layer_b_openscholar/__main__.py` (zero `census/` imports).
  - `R261`: Built `census/transit_equity.py` (`transit_equity_screen` combining long-commute >=60 min, zero-vehicle, and poverty shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round260_261.py` + `tests/test_governance_invariants.py` (`5 passed in 1.58s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 22 (2026-11-28 03:46 EST) — R262 & R263:**
  - `R262`: Built `census/rank_intervals.py` (`league_table_rank_intervals` computing vectorized parametric Monte Carlo 90% rank intervals and $P(\text{rank} \le k)$ for county/tract league tables) and exported in `census/__init__.py`.
  - `R263`: Built `census/cumulative_burden.py` (`ej_cumulative_burden_index` CalEnviroScreen-style multiplicative Exposure × Population-Sensitivity percentile index 0–100 with priority designation) and exported in `census/__init__.py`.
  - Verification: `tests/test_round262_263.py` (`2 passed in 1.47s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 23 (2026-11-28 04:01 EST) — R264 & R265 (replenished Batch 11 R268–R272):**
  - `R264`: Built `census/veteran_senior_need.py` (`veteran_senior_need_screen` combining veteran poverty/disability, senior living-alone, and no-vehicle barriers with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R265`: Built `census/disclosure_table.py` (`format_disclosure_safe_table` redacting small counts 1–9 with complementary secondary suppression, tagging CV > 30% estimates with `*`, and emitting Markdown + CSV) and exported in `census/__init__.py`.
  - Verification: `tests/test_round264_265.py` (`2 passed in 1.47s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 24 (2026-11-28 04:16 EST) — R266 & R267:**
  - `R266`: Built `layer_b_openscholar/landscape_matrix.py` (`build_landscape_matrix` evaluating multi-query Hybrid RAG coverage, DOI density, recency share, and `sparse_gap` flags; strictly zero `census/` imports).
  - `R267`: Built `census/atkinson_equity.py` (`atkinson_gini_equity` computing population-weighted Gini & Atkinson $A_\varepsilon$ for $\varepsilon \in \{0.5, 1.0, 2.0\}$ with 80-replicate SDR 90% CIs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round266_267.py` + `tests/test_governance_invariants.py` (`5 passed in 1.60s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 25 (2026-11-28 04:31 EST) — R268 & R269 (replenished Batch 12 R273–R277):**
  - `R268`: Built `census/syndemic_screen.py` (`syndemic_cooccurrence_screen` evaluating pairwise Spearman rank correlations with BY FDR adjustment and full multi-outcome syndemic overlap counts) and exported in `census/__init__.py`.
  - `R269`: Built `census/youth_opportunity.py` (`youth_opportunity_index` combining child poverty, disconnected-youth share, no-broadband share, and adult educational attainment with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round268_269.py` (`2 passed in 1.49s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 26 (2026-11-28 04:46 EST) — R270 & R271:**
  - `R270`: Built `census/vintage_checker.py` (`check_vintage_alignment` auditing GEOID overlap, CT legacy-county vs. 2022+ planning-region mismatches, and historical SD/AK/VA county FIPS transitions) and exported in `census/__init__.py`.
  - `R271`: Exposed `landscape_matrix` in `layer_b_openscholar/mcp_server.py` (26 Layer B MCP tools) and `landscape-matrix` CLI in `layer_b_openscholar/__main__.py` (strictly zero `census/` imports).
  - Verification: `tests/test_round270_271.py` + `tests/test_governance_invariants.py` (`5 passed in 1.57s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 27 (2026-11-28 05:01 EST) — R272 & R273:**
  - `R272`: Built `census/housing_gap.py` (`affordable_housing_deficit` computing units per 100 low-income renter households, exact unit deficits, and 80-replicate SDR 90% CIs) and exported in `census/__init__.py`.
  - `R273`: Built `census/workforce_shortage.py` (`workforce_shortage_screen` comparing HRSA primary-care/mental-health/dental benchmarks and computing exact FTE provider deficits & zero-provider counts) and exported in `census/__init__.py`.
  - Verification: `tests/test_round272_273.py` (`2 passed in 1.48s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 28 (2026-11-28 05:16 EST) — R274 & R275 (replenished Batch 13 R278–R282):**
  - `R274`: Built `census/mobility_gap.py` (`tier_opportunity_comparison` comparing socioeconomic/opportunity indicators across urban/suburban/rural tiers with Kruskal–Wallis + pairwise Mann–Whitney Benjamini–Yekutieli FDR-adjusted tests) and exported in `census/__init__.py`.
  - `R275`: Built `tests/test_layer_b_rag_determinism.py` verifying SHA-256 determinism of `query_hybrid_rag`, DOI collapsing, `psg:*` passage RRF isolation, and `second_stage_reranker` ordering.
  - Verification: `tests/test_round274.py` + `tests/test_layer_b_rag_determinism.py` + `tests/test_governance_invariants.py` (`5 passed in 1.66s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 29 (2026-11-28 05:31 EST) — R276 & R278:**
  - `R276`: Built `census/respiratory_screen.py` (`respiratory_burden_screen` fitting unadjusted & confounder-adjusted HC3 Poisson RRs with VanderWeele–Ding E-values and dual-burden community flags without emitting raw counts 1–9) and exported in `census/__init__.py`.
  - `R278`: Built `census/maternal_access.py` (`maternal_care_desert_screen` combining WRA population, poverty, uninsured, zero-vehicle, and birthing-facility distance into a 0–100 priority score with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round276_278.py` + `tests/test_governance_invariants.py` (`5 passed in 1.62s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 30 (2026-11-28 05:46 EST) — R279 & R280 (replenished Batch 14 R283–R287):**
  - `R279`: Built `census/hospital_impact.py` (`simulate_facility_closure` modeling Haversine catchment reassignment, newly created care deserts, added travel km, and neighbor-facility surge loads) and exported in `census/__init__.py`.
  - `R280`: Built `census/real_income_gap.py` (`real_purchasing_power_gap` comparing nominal vs. RPP-adjusted real income, weighted Gini/P90-P10, 80-replicate SDR SEs, and hidden cost-of-living squeeze communities) and exported in `census/__init__.py`.
  - Verification: `tests/test_round279_280.py` + `tests/test_governance_invariants.py` (`5 passed in 1.62s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 31 (2026-11-28 06:01 EST) — R281 & R282:**
  - `R281`: Built `tests/test_layer_b_mcp_parity.py` validating all 26 Layer B MCP tool signatures, docstrings, `FastMCP` server instantiation, and zero `census/` imports — immediately caught and fixed a real missing `List` typing import in `layer_b_openscholar/mcp_server.py` that broke `create_server()` under `eval_str=True`.
  - `R282`: Built `census/svi_builder.py` (`build_svi_index` computing CDC-SVI-style multi-theme percentile vulnerability with `reverse_cols` support and 80-replicate SDR 90% CIs) and exported in `census/__init__.py`.
  - Verification: `tests/test_layer_b_mcp_parity.py` + `tests/test_round282.py` + `tests/test_governance_invariants.py` (`6 passed in 1.98s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 32 (2026-11-28 06:16 EST) — R283 & R284:**
  - `R283`: Built `census/lead_hazard_screen.py` (`lead_hazard_priority_screen` combining pre-1980/pre-1960 housing stock, under-6 child population, and poverty share with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R284`: Built `census/evacuation_screen.py` (`evacuation_vulnerability_screen` combining zero-vehicle, mobile-home, elderly-alone, disability, and LEP shares into disaster-evacuation priority tiers with SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round283_284.py` + `tests/test_governance_invariants.py` (`5 passed in 1.58s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 33 (2026-11-28 06:31 EST) — R285 & R286 (replenished Batch 15 R288–R292):**
  - `R285`: Built `census/workforce_exposure.py` (`essential_workforce_exposure_screen` combining high-exposure workforce, uninsured, and crowded-housing shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R286`: Built `layer_b_openscholar/bibtex_export.py` (`export_papers_bibtex` & `export_papers_csl_json` with DOI deduplication, LaTeX escaping, deterministic cite keys, and SHA-256 hashes; strictly zero `census/` imports).
  - Verification: `tests/test_round285_286.py` + `tests/test_governance_invariants.py` (`5 passed in 1.60s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 34 (2026-11-28 06:46 EST) — R287 & R288:**
  - `R287`: Built `census/community_anchor_access.py` (`community_anchor_access_screen` combining Haversine distance to public libraries/community centers with broadband-desert and poverty shares + 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R288`: Exposed `export_bibtex` in `layer_b_openscholar/mcp_server.py` (27 Layer B MCP tools) and `export-bibtex` CLI in `layer_b_openscholar/__main__.py` (strictly zero `census/` imports).
  - Verification: `tests/test_round287_288.py` + `tests/test_layer_b_mcp_parity.py` + `tests/test_governance_invariants.py` (`7 passed in 1.88s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 35 (2026-11-28 07:01 EST) — R291 & R277 (Full Pre-Morning Verification Sweep + Live SSD Sync):**
  - `R291`: Built `census/screen_catalog.py` (`PROSOCIAL_SCREEN_CATALOG`, `list_prosocial_screens`, `get_prosocial_screen`) indexing 51 pro-social Layer A small-area screens/diagnostics with domain category, SE propagation mode, and callable resolution; exported in `census/__init__.py` and tested in `tests/test_round291.py`.
  - `R277`: Executed full pre-morning verification sweep across all `test_round21*..29*.py` + `test_governance_invariants.py` + `test_layer_b_rag_determinism.py` + `test_layer_b_mcp_parity.py` → **`376 passed in 39.56s`**; `release_hygiene_check.py` `ok: true`; `doctor --deep` `ok: true` (`85 == 85`). Live SSD `dedupe-corpus && sync-all && corpus-digest`: `4,355` papers (`87.7%` DOI, `91.9%` abstract, `65.6%` 2020+, `0` dupes, `0` orphans, `fts5_integrity_ok: true`), `1,429` passages across `74` docs, `5,784` `BAAI/bge-small-en-v1.5` vectors (`10,139` total rows), `36` miner cycles completed.
- **Iteration 36 (2026-11-28 07:15 EST — Final Scheduled Tick) — R252:**
  - `R252`: Wrote `docs/audits/overnight_engine_morning_summary.md` summarizing all 36 overnight iterations (`R213–R291`), 51 cataloged Layer A pro-social screens, 27 Layer B MCP tools, `376` passing verification tests, live SSD corpus telemetry (`4,355` papers / `5,784` BGE vectors / `36` miner cycles), and clean uncommitted status ready for morning review.
- **Iteration 37 / Morning Cont. 1 (2026-11-28 07:35 EST) — R289 & R290:**
  - `R289`: Built `census/broadband_affordability.py` (`broadband_affordability_screen` combining no-broadband, poverty, and smartphone-only shares with estimated unsubscribed households & 80-replicate SDR SEs/CV gating) and exported in `census/__init__.py`.
  - `R290`: Built `census/utility_vulnerability.py` (`utility_infrastructure_screen` combining incomplete plumbing, incomplete kitchen, poverty, and utility burden with 80-replicate SDR SEs/CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round289_290.py` + `tests/test_governance_invariants.py` (`5 passed in 1.58s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 38 / Morning Cont. 2 (2026-11-28 07:51 EST) — R292 & R293 (replenished Batch 17 R298–R302):**
  - `R292`: Built `scripts/verify_overnight_engine.py` offline Layer A + Layer B smoke verifier (`ok: true` in `12.7 ms`, zero repo mutations).
  - `R293`: Built `census/behavioral_health_access.py` (`behavioral_health_desert_screen` combining HRSA 30,000:1 provider shortages, distress rates, uninsured share, and rurality with exact FTE deficits & 80-replicate SDR SEs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round292_293.py` + `tests/test_governance_invariants.py` (`5 passed in 1.63s`), `verify_overnight_engine.py` `ok: true`, `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 39 / Morning Cont. 3 (2026-11-28 08:05 EST) — R294 & R295:**
  - `R294`: Built `census/energy_burden.py` (`energy_burden_liheap_screen` computing DOE 6%/10% household energy-burden tiers, pre-1980 housing inefficiency, and poverty with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R295`: Built `census/hard_to_count.py` (`hard_to_count_outreach_screen` combining renter, multi-unit, LEP, poverty, and no-broadband shares into HTC outreach tiers with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round294_295.py` + `tests/test_governance_invariants.py` (`5 passed in 1.64s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 40 / Morning Cont. 4 (2026-11-28 08:20 EST) — R296 & R297:**
  - `R296`: Built `layer_b_openscholar/topic_briefs.py` (`generate_topic_briefs` emitting deterministic Markdown evidence briefs + BibTeX appendices with SHA-256 hashes; strictly zero `census/` imports).
  - `R297`: Built `census/spatial_theil.py` (`spatial_theil_decomposition` exact additive Between-Group + Within-Group Theil-T decomposition with 80-replicate SDR 90% CIs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round296_297.py` + `tests/test_governance_invariants.py` (`5 passed in 1.65s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 41 / Morning Cont. 5 (2026-11-28 08:35 EST) — R298 & R299 (replenished Batch 18 R303–R307):**
  - `R298`: Built `census/pharmacy_access.py` (`pharmacy_desert_screen` combining Haversine pharmacy distance, elderly, zero-vehicle, and poverty shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R299`: Built `census/child_nutrition_gap.py` (`child_nutrition_cep_screen` evaluating USDA 25% CEP universal school-meal eligibility and child SNAP uptake gaps with 80-replicate SDR SEs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round298_299.py` + `tests/test_governance_invariants.py` (`5 passed in 1.59s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 42 / Morning Cont. 6 (2026-11-28 08:50 EST) — R300 & R301:**
  - `R300`: Built `census/disaster_resilience_gap.py` (`disaster_resilience_gap_screen` FEMA-BRIC-style multiplicative hazard × vulnerability screen with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - `R301`: Exposed `generate_topic_briefs` in `layer_b_openscholar/mcp_server.py` (**28** Layer B MCP tools) and `topic-briefs` CLI in `layer_b_openscholar/__main__.py` (strictly zero `census/` imports).
  - Verification: `tests/test_round300_301.py` + `tests/test_layer_b_mcp_parity.py` + `tests/test_governance_invariants.py` (`7 passed in 1.95s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 43 / Morning Cont. 7 (2026-11-28 09:05 EST) — R302 & R303 (replenished Batch 19 R308–R312):**
  - `R302`: Built `census/displacement_pressure.py` (`displacement_pressure_screen` comparing two-period ACS rent growth, BA-share shift, baseline renter/poverty vulnerability, and optional rent-change z-tests) and exported in `census/__init__.py`.
  - `R303`: Built `census/dental_access.py` (`dental_care_desert_screen` HRSA 5,000:1 dental shortage screen with exact FTE dentist deficits, zero-dentist counts, and 80-replicate SDR SEs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round302_303.py` + `tests/test_governance_invariants.py` (`5 passed in 1.64s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 44 / Morning Cont. 8 (2026-11-28 09:20 EST) — R304 & R305:**
  - `R304`: Built `census/homeownership_gap.py` (`homeownership_equity_gap` quantifying homeownership gaps vs. benchmark/reference subgroup and value-to-income affordability with 80-replicate SDR 90% CIs) and exported in `census/__init__.py`.
  - `R305`: Built `census/commuter_burden.py` (`commuter_burden_equity_screen` measuring transit-vs-auto commute penalties, zero-vehicle, and low-wage shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round304_305.py` + `tests/test_governance_invariants.py` (`5 passed in 1.60s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 45 / Morning Cont. 9 (2026-11-28 09:35 EST) — R306 & R307:**
  - `R306`: Built `layer_b_openscholar/coverage_alerts.py` (`check_corpus_coverage_alerts` auditing local FTS5 topic coverage and flagging `under_covered`/`stale`/`missing` domains; strictly zero `census/` imports).
  - `R307`: Built `census/aging_in_place.py` (`aging_in_place_vulnerability_screen` combining 65+ living-alone, disability, pre-1980 housing, no-vehicle, and no-broadband shares with 80-replicate SDR SEs & CV gating) and exported in `census/__init__.py`.
  - Verification: `tests/test_round306_307.py` + `tests/test_governance_invariants.py` (`5 passed in 1.66s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 46 / Morning Cont. 10 (2026-11-28 09:50 EST) — R308 & R309 (replenished Batch 20 R313–R317):**
  - `R308`: Exposed `coverage_alerts` in `layer_b_openscholar/mcp_server.py` (**29** Layer B MCP tools) and `coverage-alerts` CLI in `layer_b_openscholar/__main__.py` (strictly zero `census/` imports).
  - `R309`: Built `census/telehealth_chronic_gap.py` (`telehealth_chronic_dual_gap_screen` pairing chronic-disease burden with broadband deserts and primary-care distance + 80-replicate SDR SEs) and exported in `census/__init__.py`.
  - Verification: `tests/test_round308_309.py` + `tests/test_layer_b_mcp_parity.py` + `tests/test_governance_invariants.py` (`7 passed in 1.89s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
- **Iteration 47 / Morning Cont. 11 (2026-11-28 10:05 EST) — R310 & R311:**
  - `R310`: Built `census/preschool_access.py` (`preschool_enrollment_gap_screen` identifying low 3–4 preschool enrollment, high child poverty, and working-parent Head Start priorities with 80-replicate SDR SEs) and exported in `census/__init__.py`.
  - `R311`: Built `census/harm_reduction_priority.py` (`harm_reduction_priority_screen` pairing overdose mortality rates with rurality, uninsured share, and hospital distance without ever emitting raw counts 1–9) and exported in `census/__init__.py`.
  - Verification: `tests/test_round310_311.py` + `tests/test_governance_invariants.py` (`5 passed in 1.56s`), `release_hygiene_check.py` `ok: true`, `doctor --deep` `ok: true` (`85 == 85`).
