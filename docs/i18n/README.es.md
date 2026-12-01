# Census Research Engine (Español)

<p align="center">
  <a href="../../README.md">English</a> ·
  <strong>Español</strong> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.pt.md">Português</a> ·
  <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.vi.md">Tiếng Việt</a> ·
  <a href="README.tl.md">Tagalog</a> ·
  <a href="README.ar.md">العربية</a> ·
  <a href="README.hi.md">हिन्दी</a> ·
  <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <a href="https://doi.org/10.5281/zenodo.23925301"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23925301.svg" alt="DOI"></a>
  <a href="https://github.com/cafeTechne/Census-Research-Engine/releases"><img src="https://img.shields.io/badge/release-v0.210.1-06b6d4.svg" alt="Release v0.210.1"></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"></a>
  <a href="../../pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+"></a>
</p>

<p align=\"center\">
  <picture>
    <source media=\"(min-width: 768px)\" srcset=\"../../docs/assets/census_research_engine_architecture.png\">
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Arquitectura de Census Research Engine v0.210\">
  </picture>
</p>

> Esta página ofrece una guía concisa en español. La referencia técnica completa, el glosario completo con descripciones emergentes y toda la documentación de herramientas se encuentran en [README.md (English)](../../README.md).

## ¿Qué es Census Research Engine?

Un conjunto de herramientas de investigación para datos del Censo de EE. UU.: extrae indicadores comparables entre lugares y años, cuantifica la incertidumbre estadística y lleva un análisis completo hasta tablas, mapas accesibles y paquetes de resultados reproducibles.

El motor combina estimaciones de área de la **ACS** (*American Community Survey*), microdatos **PUMS**, conteos del Censo 2020 y resultados externos de salud pública (CDC WONDER, PLACES, County Health Rankings, BEA RPP). En la versión **`v0.210.1`** incluye:

- **85 herramientas MCP de Capa A** (estadística validada, extracción, inferencia causal, mapeo espacial y diagnósticos) + **31 herramientas MCP de Capa B** (literatura científica híbrida RAG y libro de replicación, estrictamente aisladas de `census/`).
- **28 métodos de manifiesto pre-registrados** y **40 contratos de enrutamiento de agentes** probados sin conexión.
- **51+ cribados pro-sociales de áreas pequeñas** (`census/screen_catalog.py`): salud pública, desigualdad (Erreygers, Gini, Atkinson, FGT, Theil), justicia ambiental (vulnerabilidad al calor, PM2.5, plomo, SVI), acceso a salud (2SFCA, desiertos maternos/farmacéuticos), banda ancha y vivienda.
- **Mapeo espacial BYM2 de 50 estados + DC (`3,138` condados)** con extensión espacio-temporal y validación cruzada por bloques espaciales.
- **Calibración empírica (`14` estudios publicados, `26` experimentos de diagnóstico de disparidades)** indexados en un libro local SQLite + FTS5 (`layer_b_openscholar/replication_ledger.py`), incluyendo detección automática de la **paradoja de Simpson**.
- **Privacidad y accesibilidad integradas:** supresión primaria/secundaria de celdas `1–9`, cotas matemáticas de **Manski `[0, 9]`**, sellado criptográfico **SHA-256** y mapas HTML **WCAG** sin scripts externos (Zero-CDN CSP).

## Arquitectura de Dos Capas

1. **Capa B — Exploración y Literatura (aislada, 31 herramientas MCP):** búsqueda híbrida de 3 vías (FTS5 + BM25 + vectores densos BGE + pasajes de texto completo) con fusión RRF y reordenamiento BGE para generar semillas de hipótesis con citas verificables.
2. **Puerta Humana de Pre-Registro:** congelación explícita del manifiesto, huella SHA-256, auditoría de concordancia de variables y protección contra circularidad.
3. **Capa A — Motor Estadístico Validado (85 herramientas MCP):** inferencia espacial/microdatos con errores estándar **SDR de 80 réplicas**, control de multiplicidad (BH/BY/Holm), diagnóstico de disparidades y paquete sellado final (`y*`).

## Instalación e Inicio Rápido

Requiere Python 3.11+ y SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
```

```bash
python -m census plan    --table DP02 --geo state --state 36 --years 2018-2022 --variables DP02_0016 --json
python -m census extract --table B19013 --geo county --state all --years 2022 --format parquet --out out
python -m census doctor
```

## Glosario en Lenguaje Sencillo

| Término | Significado |
| :--- | :--- |
| **ACS / PUMS** | Encuesta continua del Censo de EE. UU. (promedios por condado/tramo) y registros anonimizados de individuos/hogares. |
| **BYM2** | Modelo espacial bayesiano que estabiliza tasas ruidosas en condados pequeños compartiendo información con condados vecinos. |
| **SDR (80 réplicas)** | Método oficial del Censo para calcular errores estándar reajustando el análisis en 80 columnas de pesos replicados. |
| **CV > 30%** | Coeficiente de variación superior al 30%: indica que el error estándar es demasiado alto para decisiones fiables en áreas pequeñas. |
| **Cotas de Manski `[0, 9]`** | Rango matemático garantizado (peor/mejor caso) para tasas agregadas con conteos suprimidos `1–9`, sin adivinar datos ocultos. |
| **Paradoja de Simpson** | Cuando una tendencia sin ajustar invierte su dirección al controlar un factor clave como edad o tabaquismo. |
| **RAG / FTS5 / RRF** | Búsqueda local en literatura combinando palabras clave (FTS5) y significado semántico (vectores densos) mediante Reciprocal Rank Fusion. |
| **MCP / SHA-256** | Protocolo estándar para que agentes llamen herramientas con esquemas validados, y huella criptográfica que prueba reproducibilidad. |

## Licencia y Documentación Completa

Licenciado bajo **GNU AGPL v3.0 o posterior** ([LICENSE](../../LICENSE)). Consulte [README.md](../../README.md), [STATUS.md](../../STATUS.md) y [CHANGELOG.md](../../CHANGELOG.md) para la documentación completa. Las mejoras de traducción por hablantes nativos son bienvenidas vía Pull Request.
