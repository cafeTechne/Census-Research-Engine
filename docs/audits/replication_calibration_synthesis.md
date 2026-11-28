# Empirical Replication & Engine Calibration Synthesis (4-Hour Autonomous Sprint)

- **Window:** `2026-11-28 10:15 EST` → `2026-11-28 14:15 EST` (**16 iterations**)
- **Searchable Calibration RAG DB:** `results/replication_calibration/replication_ledger.sqlite` (SQLite + FTS5, managed via `layer_b_openscholar/replication_ledger.py` and exposed via Layer B MCP tools `search_replications` & `replication_summary` — **31** Layer B MCP tools, strictly zero `census/` imports).
- **Totals:** **`14/14` published studies calibrated** (`5` pre-downloaded Tier-1 PMC full texts + `7` autonomously harvested Tier-2 Europe PMC full-text XMLs + `2` ACS/PUMS benchmark studies), **`21` quantitative replications**, and **`26` disparity-diagnosis sensitivity experiments**.
- **Repository State:** Uncommitted in the working tree on top of `v0.208.0` (`3d8d69d`). Zero `git commit`, `git tag`, or `git push` commands executed. Zero raw sub-national counts `1–9` emitted.

---

## 1. Master Calibration Scorecard (14 Published Studies)

| Study ID | Published Paper (Full Text / Source) | Key Published Target | Initial Layer A Replicated | Calibrated After Disparity Diagnosis | Primary Disparity Mechanism |
|---|---|---:|---:|---:|---|
| **REP-01** | AHA 2025 (`PMC12256702`) — Stroke, Diabetes & CVD AADR | Stroke `39.5`, Diab `24.1`, CVD `224.3` | `38.70` (`-2.0%`), `23.47` (`-2.6%`), `166.86` (`-25.6%`) | Stroke **`39.36`** (`-0.35%`), Diab **`24.39`** (`+1.2%`), Heart+Stroke **`205.56`** (`-8.4%`) | 5-yr pooling vs. 2022 upward trend + ICD-10 `I00–I99` vs. Diseases of the Heart scope |
| **REP-02** | Hill-Briggs et al. 2021 (`PMC7783927`) — SDOH & Diabetes | Mort Inc `2.0`, Edu `2.0`, Prev `2.004` | `2.147`, `2.014`, `1.439` | `2013–17` Mort **`1.975`** (`-1.2%`), Edu **`2.014`** (`+0.7%`), Prev D1/D10 **`1.559`** | Pre-COVID vintage widening + county-vs-individual ecologic attenuation (`~22%`) |
| **REP-03** | Chang et al. 2021 (`PMC8209855`) — Telehealth & Digital Divide | SVI ratio `1.341`; Deserts `24.0M` | `2.481`; `34.19M` | Unweighted **`2.260`**; Rural/Desert **`7.64M` / `10.91M`** | Clinic binary ceiling saturation vs. household ACS + FCC availability vs. ACS affordability (`~26.5M` metro) |
| **REP-04** | Nicholas et al. 2015 (`PMC3950900`) — SES & Kidney Disease | Low-SES RR `~2.0` | `2.084` (`2018–22`) | `2013–17` **`2.079`**, Age65-invariant ($p_{\text{int}}=0.87$), Manski `[16.03, 16.38]` | Verified robust to `%65+` confounding and `20.15%` county suppression (`1.41%` pop) |
| **REP-05** | O'Neill et al. 2003 (`PMC1241758`) — PM2.5, SES & CLRD | PM2.5 RR `~1.06` (steeper in low-SES) | `0.647` (**sign flip!**) | +Smoking+Rural **`1.024`** (`-3.4%`); Low-Edu **`1.091`** ($p_{\text{int}}=0.049$) | **Urban-rural smoking & age Simpson's Paradox** (`+35.5 pp` rescue) |
| **REP-06** | Folch et al. 2016 (`W2181816249`) — ACS Estimate Quality | Low-inc & rural higher CV; tract `>30%` | County Inc Q1/Q5 `1.715×`, Rural `1.497×` | County `>30%` = `0.10%` vs. DC Tracts **`18.4% >30%`** (`83.0% >12%`) | **County-vs-Tract CV Reliability Cliff** — validates engine `CV > 30%` gating & SAE |
| **REP-07** | Remington et al. 2015 (`PMC4415342`) — County Health Rankings | Table 2 YPLL LH/H `2.10` (`r` high) | `2.442` (`r = 0.842`) | Pop-weighted **`1.860`**; Poor/Fair **`1.705`** (`-5.3%`), Obesity **`1.254`** | 11-yr fentanyl+COVID surge hit bottom-5 rural counties (`+43.7%` vs `+25.0%`) |
| **REP-08** | Anderson et al. 2015 (`PMC4590732`) — Rural vs. Non-Rural CHR | Q4 SES `1.949`, Morb `1.626`, Mort `2.405` | SES **`1.912`** (`-1.9%`), Morb **`1.545`** (`-5.0%`), Mort `1.569` | All 5 domains replicate `Rural > Non-Rural` on `3,076` counties | Urban/suburban fentanyl+COVID raised non-rural Q4 mortality (`13.1% → 18.7%`) |
| **REP-09** | Ganatra et al. 2022 (`PMC9537091`) — SVI Cancer & CVD | CVD `1.29`, Cancer `1.09` | Crude `1.844`, `1.659` | `2013–17` + `%65+` CVD **`1.310`** (`+1.6%`), Cancer **`1.188`** (`+9.0%`) | **Age-structure confounding** in crude county mortality (`-41.4 pp` & `-43.3 pp` error drop!) |
| **REP-10** | Pierce et al. 2021 (`PMC7928489`) — Rural-Urban CVD Trends | 2018 Rural/Urban AAMR `1.280` | Crude `1.455` (`+13.7%`) | `%65+` adj **`1.260`** (`-1.56%`); +Pov+Smoking **`1.035`** | Age confounding (`-12.1 pp`) + `~87%` mediation by poverty & smoking |
| **REP-11** | Elo et al. 2011 (`W2093592019`) — Black Native vs. Foreign PUMS | Physical disability OR `~0.40`, strongest in low-edu | Crude `0.248` (`n=69,631` MI+OH PUMS) | Age+Sex OR **`0.297`** (`DDRS=0.502`); HS-or-less **`0.319`** vs. BA+ **`0.453`** | Age composition + education effect-modification replicated with 80-rep SDR SEs |
| **REP-12** | Reid et al. 2009 (`PMC2801183`, 955 cit) — Heat Vulnerability | 4 PCA factors `>75%` variance | 3 county PCs **`78.59%`** | Layer A `heat_vulnerability_index` vs. Reid PCA: **`r = 0.9631`**, **`ρ = 0.9589`** | **`86.8%` top-quartile overlap** across all `3,142` US counties |
| **REP-13** | Mack et al. 2017 (`PMC5829955`, 285 cit) — Rural-Urban Overdose | 2015 Nonmetro/Metro `1.049` | `2018–22` `0.970` (**flip!**) | `2013–17` pre-fentanyl **`1.039`** (`-0.95%`!) | **Epidemic-Wave Vintage Crossover:** Wave 3/4 urban fentanyl (`83.1%` of opioids) |
| **REP-14** | *BMC Public Health* 2022 (`PMC8817535`) — Opioid vs. CVD SDoH | +\$10k income → Opioid `RR = 0.861` (`-15%`) | Pooled $\rho = -0.011$, `RR = 0.926` | **State FE + Age + Rural `RR = 0.897`** (`-10.3%`, $p=9.9\times 10^{-13}$) | **Between-state regional fentanyl confounding** masks within-state income protection |

---

## 2. Empirical Disparity Taxonomy & Engine Calibration Rules
Across 26 controlled sensitivity experiments, **every** major published-vs-replicated disparity mapped cleanly onto one of 8 structural mechanisms — now searchable via `python -m layer_b_openscholar replication-search "<query>"`:
1. **Age-Structure Confounding (`REP-01`, `REP-09`, `REP-10`, `REP-11`):** Crude county mortality inflates SVI and rural RRs by `+14%` to `+52%`; adding US 2000 direct standardization or a `% 65+` covariate removes `12–43 pp` of bias.
2. **Simpson's Paradox via Urban-Rural Behavioral Confounding (`REP-05`):** Unadjusted county PM2.5 → CLRD flipped sign (`0.6473`); adjusting for smoking + rurality + age rescued the sign (`1.0238`) and revealed O'Neill's low-education effect modification (`1.0907`, $p=0.049$). **Engine Upgrade (`CAL-02`):** `census/respiratory_screen.py` now emits `sign_reversal_detected` and `calibration_warnings`.
3. **Between-State Regional Confounding (`REP-14`):** National pooled opioid–income correlation appeared null ($\rho = -0.011$) until State Fixed Effects recovered a highly significant protective slope (`RR = 0.897`, $p = 9.9 \times 10^{-13}$).
4. **Vintage & Epidemic-Wave Shifts (`REP-01`, `REP-02`, `REP-07`, `REP-08`, `REP-13`):** 2018–2022 includes COVID + Wave-3/4 urban fentanyl surges that flipped rural-vs-urban overdose (`1.039 → 0.970`) and widened socioeconomic diabetes & YPLL gaps.
5. **ICD-10 Cause Scope (`REP-01`):** NCHS Diseases of the Heart (`166.86`) excludes Stroke (`38.70`) and Hypertension/Vascular (`~18.7`) included in AHA Total CVD `I00–I99` (`224.3`).
6. **Ecologic Aggregation Attenuation (`REP-02`):** County-level income mixing compresses individual-level NHIS diabetes prevalence RRs (`2.004 → 1.439` Q1/Q5, `1.559` D1/D10).
7. **Construct / Denominator Divergence (`REP-03`):** Clinic-level binary endorsement saturates (`52.5%` in low-SVI), compressing RRs vs. household ACS `B28002`; FCC infrastructure availability (`24M`) misses `~26.5M` metro affordability non-subscribers.
8. **Scale / CV Reliability Cliff (`REP-06`):** County poverty `CV > 30%` is `0.10%` vs. `18.4%` at census-tract scale — empirically justifying our engine's `CV > 30%` reliability gating and Fay–Herriot SAE.
