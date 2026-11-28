# Layer B Cross-Encoder Second-Stage Reranking Benchmark (N129)

- **Timestamp (UTC):** `2026-11-28T01:21:27.651212+00:00`
- **Status:** `exploratory_hypothesis_seed` (isolated Layer B; zero `census/` imports)
- **Corpus (`index.sqlite`):** `3451` deduplicated papers
- **Stage 1 Retrieval:** 3-way RRF (`FTS5 + BM25 + BAAI/bge-small-en-v1.5`) -> top-`10` candidates
- **Stage 2 Cross-Encoder:** `BAAI/bge-reranker-base` (CPU model load: `43754.67 ms`)
- **Aggregate CPU Latency:** Stage-1 RRF mean `1311.91 ms` | Stage-1+2 Cross-Encoder mean `10686.86 ms` (rerank overhead `9374.95 ms`)
- **Ranking Shift:** Mean top-5 Jaccard(CE vs RRF) = `0.377`; top-1 paper changed on **`4/5`** queries.

## Per-Query CPU Latency & Top-5 Overlap

| Query | Stage-1 RRF (ms) | + BM25 2nd (ms) | + Cross-Encoder (ms) | CE Overhead (ms) | Jaccard(CE, RRF) | Top-1 Changed? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| county mortality spatial autocorrelation small area  | 864.46 | 1197.89 | 11371.97 | 10507.51 | 0.1111 | Yes |
| PUMA ecologic fallacy microdata aggregation bias Ame | 1254.14 | 1555.54 | 11032.44 | 9778.3 | 0.4286 | Yes |
| regional price parity cost of living poverty measure | 1000.71 | 1359.27 | 9817.02 | 8816.31 | 0.6667 | Yes |
| race residential segregation dissimilarity isolation | 2100.51 | 1652.79 | 11531.6 | 9431.09 | 0.25 | Yes |
| opioid overdose suicide despair mortality rural urba | 1339.73 | 288.22 | 9681.27 | 8341.54 | 0.4286 | No |

## Top-3 Papers Before vs. After Cross-Encoder Reranking

### Query: `county mortality spatial autocorrelation small area estimation BYM2`
- **Stage-1 RRF top-3:**
  - Small Area Estimation for Demographic Analysis
  - Multivariate spatial hierarchical Bayesian empirical likelihood methods for small area estimation
  - Small Area Estimation via Multivariate Fay–Herriot Models with Latent Spatial Dependence
- **Stage-2 `BAAI/bge-reranker-base` top-3:**
  - Small Area Risk Mapping of Under-five Mortality: A District-level Analysis using Parametric Approach
  - Improving Disease Risk Estimation in Small Areas by Accounting for Spatio-Temporal Local Discontinuities
  - Small area disease mapping of cancer incidence in British Columbia using Bayesian spatial models and the smallareamapp R Package

### Query: `PUMA ecologic fallacy microdata aggregation bias American Community Survey`
- **Stage-1 RRF top-3:**
  - Ecologic versus individual-level sources of bias in ecologic estimates of contextual health effects
  - Designs for the combination of group- and individual-level data
  - Generating synthetic microdata to estimate small area statistics in the American Community Survey
- **Stage-2 `BAAI/bge-reranker-base` top-3:**
  - The effects of language and geography-defined groups on health insurance choice
  - On Data Thinning for Model Validation in Small Area Estimation
  - Designs for the combination of group- and individual-level data

### Query: `regional price parity cost of living poverty measurement BEA`
- **Stage-1 RRF top-3:**
  - Poverty Indicators at Local Level: Definitions, Comparisons in Real Terms and Small Area Estimation Methods
  - Measurement of Absolute Poverty and Indicators of Poverty among Rural Households in Central Sulawesi, Indonesia
  - Cost of Living Variation, Nonmetropolitan America, and Implications for the Supplemental Poverty Measure
- **Stage-2 `BAAI/bge-reranker-base` top-3:**
  - Measurement of Absolute Poverty and Indicators of Poverty among Rural Households in Central Sulawesi, Indonesia
  - Poverty Indicators at Local Level: Definitions, Comparisons in Real Terms and Small Area Estimation Methods
  - Cost of Living Variation, Nonmetropolitan America, and Implications for the Supplemental Poverty Measure

### Query: `race residential segregation dissimilarity isolation index census tract`
- **Stage-1 RRF top-3:**
  - Segregation, turnover, and neighborhood connections : assessing the role of family structure
  - Racial Segregation, Transportation, and Unemployment Rates in the United States
  - Measuring Residential Segregation With the ACS: How the Margin of Error Affects the Dissimilarity Index
- **Stage-2 `BAAI/bge-reranker-base` top-3:**
  - Race/Ethnicity, Socioeconomic Status, Residential Segregation, and Spatial Variation in Noise Exposure in the Contiguous United States
  - Relationship between Residential Segregation, Later-Life Cognition, and Incident Dementia across Race/Ethnicity
  - Opportunities, challenges, and future directions for simulation modeling the effects of structural racism on cancer mortality in the United States: a scoping review

### Query: `opioid overdose suicide despair mortality rural urban socioeconomic`
- **Stage-1 RRF top-3:**
  - Deaths of Despair Among Cancer Survivors in Rural/Urban Appalachia (2000-2022)
  - Rural–Urban Suicide Mortality Disparities in High-Burden U.S. States: An Intersectional Analysis
  - Spatial Patterns of Opioid Overdose Mortality Risk Across Urban, Transitional, and Rural Communities Using Satellite-Derived and Socioeconomic Indicators
- **Stage-2 `BAAI/bge-reranker-base` top-3:**
  - Deaths of Despair Among Cancer Survivors in Rural/Urban Appalachia (2000-2022)
  - Characterizing opioid-involved overdose risk in local communities: An opioid overdose vulnerability assessment across Indiana, 2017
  - Associations Between County-Level Socioeconomic Status and Opioid Overdose Rates in Northern New England
