# Census Research Engine (Tagalog / Filipino)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.pt.md">Português</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.vi.md">Tiếng Việt</a> ·
  <strong>Tagalog</strong> ·
  <a href="README.ar.md">العربية</a> ·
  <a href="README.hi.md">हिन्दी</a> ·
  <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <a href="https://doi.org/10.5281/zenodo.23925301"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23925301.svg" alt="DOI"></a>
  <a href="https://github.com/cafeTechne/Census-Research-Engine/releases"><img src="https://img.shields.io/badge/release-v0.210.0-06b6d4.svg" alt="Release v0.210.0"></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"></a>
  <a href="../../pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+"></a>
</p>

<p align=\"center\">
  <picture>
    <source media=\"(min-width: 768px)\" srcset=\"../../docs/assets/census_research_engine_architecture.png\">
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Arkitektura ng Census Research Engine v0.210\">
  </picture>
</p>

> Maikling gabay ito sa Tagalog/Filipino. Ang kumpletong teknikal na dokumentasyon at glossary ay nasa [README.md (English)](../../README.md).

## Pangkalahatang-ideya

Ang **Census Research Engine** ay isang toolkit para sa pananaliksik gamit ang datos ng US Census at pampublikong kalusugan: kumukuha ng maikukumparang sukatan sa iba't ibang lugar at taon, sumusukat ng statistical uncertainty, at gumagawa ng mga talahanayan, accessible na mapa, at reproducible na resulta.

Kabilang sa bersyon **`v0.210.0`**:
- **85 Layer A MCP tools** (validated na istatistika, extraction, spatial modeling) + **31 nakahiwalay na Layer B MCP tools** (hybrid literature RAG at replication ledger).
- **28 pre-registered manifest methods** at **40 offline-tested agent routing contracts**.
- **51+ pro-social small-area screens** (`census/screen_catalog.py`): kalusugan, hindi pagkakapantay-pantay (Erreygers, Gini, Atkinson, FGT, Theil), hustisyang pangkalikasan (init, PM2.5, tingga, SVI), akses sa ospital/klinika (2SFCA), broadband, at pabahay.
- **50-estado + DC (`3,138` county) BYM2 spatial at spatio-temporal mapping** na may spatial block cross-validation.
- **Empirical calibration (`14` nailathalang pag-aaral, `26` disparity experiments)** na may awtomatikong babala laban sa **Simpson's Paradox**.
- **Privacy at accessibility:** pagtatago ng maliliit na bilang na `1–9`, **Manski `[0, 9]` bounds**, **SHA-256** verification, at **WCAG** HTML maps na gumagana kahit offline (Zero-CDN).

## Mabilisang Simula

Kailangan ng Python 3.11+ at SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## Mga Pangunahing Termino

| Termino | Simpleng Kahulugan |
| :--- | :--- |
| **ACS / PUMS** | Patuloy na sarbey ng US Census (buod kada lugar) at anonymized na datos ng indibidwal at sambahayan. |
| **BYM2** | Bayesian spatial model na nagpapatatag ng maingay na datos ng maliliit na county gamit ang katabing county. |
| **SDR (80 replicates)** | Opisyal na paraan ng Census upang sukatin ang standard error gamit ang 80 replicate weight columns. |
| **CV > 30%** | Babala na masyadong malaki ang error kumpara sa estimate para sa mapagkakatiwalaang desisyon sa maliit na lugar. |
| **Manski `[0, 9]` Bounds** | Garantiyang pinakamababa at pinakamataas na saklaw para sa mga nakatagong bilang na `1–9` nang hindi nanghuhula. |
| **Simpson's Paradox** | Pagbaligtad ng direksyon ng ugnayan kapag kinontrol na ang mahahalagang salik tulad ng edad o paninigarilyo. |
| **RAG / FTS5 / RRF** | Lokal na paghahanap ng literatura na pinagsasama ang keyword search at semantic vectors. |
| **MCP / SHA-256** | Pamantayang interface para sa AI tools at cryptographic hash na nagpapatunay ng reproducibility. |

## Lisensya at Kumpletong Dokumentasyon

Lisensyado sa ilalim ng **GNU AGPL v3.0 o mas bago** ([LICENSE](../../LICENSE)). Tingnan ang [README.md](../../README.md), [STATUS.md](../../STATUS.md), at [CHANGELOG.md](../../CHANGELOG.md). Bukas kami sa mga Pull Request para mas mapabuti pa ang salin.
