# Census Research Engine (Português)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <strong>Português</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Arquitetura do Census Research Engine v0.210\">
  </picture>
</p>

> Esta página oferece um resumo em português. Para a documentação técnica completa, glossário interativo e referência de ferramentas, consulte [README.md (English)](../../README.md).

## Visão Geral

**Census Research Engine** é um conjunto de ferramentas de pesquisa para dados do Censo dos EUA e saúde pública: extrai métricas comparáveis entre locais e anos, quantifica a incerteza estatística e produz tabelas, mapas acessíveis e pacotes de resultados reprodutíveis.

A versão **`v0.210.1`** reúne:
- **85 ferramentas MCP da Camada A** (inferência validada por simulação, extração e modelos espaciais) + **31 ferramentas MCP da Camada B** isoladas (busca híbrida RAG em literatura científica e livro de replicação).
- **28 métodos de manifesto pré-registrados** e **40 contratos de roteamento de agentes** testados offline.
- **51+ triagens pró-sociais de pequenas áreas** (`census/screen_catalog.py`): saúde pública, desigualdade (Erreygers, Gini, Atkinson, FGT, Theil), justiça ambiental (calor, PM2.5, chumbo, SVI), acesso à saúde (2SFCA), banda larga e moradia.
- **Mapeamento espacial BYM2 em 50 estados + DC (`3.138` condados)** com extensão espaço-temporal e validação cruzada espacial.
- **Calibração empírica (`14` estudos publicados, `26` experimentos de diagnóstico de disparidades)** com detecção automática do **paradoxo de Simpson**.
- **Privacidade e acessibilidade:** supressão de células `1–9`, limites de **Manski `[0, 9]`**, selos **SHA-256** e mapas HTML **WCAG** sem scripts externos (Zero-CDN).

## Início Rápido

Requer Python 3.11+ e SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## Glossário Essencial

| Termo | Significado |
| :--- | :--- |
| **ACS / PUMS** | Pesquisa contínua do Censo dos EUA (estimativas por área) e microdados anonimizados de indivíduos/domicílios. |
| **BYM2** | Modelo espacial bayesiano que estabiliza taxas ruidosas de condados pequenos compartilhando força com vizinhos. |
| **SDR (80 réplicas)** | Método oficial do Censo para calcular erros-padrão reajustando o modelo em 80 colunas de pesos replicados. |
| **CV > 30%** | Coeficiente de variação acima de 30%: indica estimativa estatisticamente instável em áreas pequenas. |
| **Limites de Manski `[0, 9]`** | Faixa matemática garantida (pior/melhor caso) para contagens suprimidas `1–9`, sem adivinhar células ocultas. |
| **Paradoxo de Simpson** | Inversão do sinal de uma associação bruta após controlar variáveis-chave como idade e tabagismo. |
| **RAG / FTS5 / RRF** | Busca local em literatura combinando palavras-chave e vetores semânticos via Reciprocal Rank Fusion. |
| **MCP / SHA-256** | Protocolo padrão para agentes chamarem ferramentas e impressão digital criptográfica para reprodutibilidade. |

## Licença e Documentação Completa

Licenciado sob **GNU AGPL v3.0 ou posterior** ([LICENSE](../../LICENSE)). Consulte [README.md](../../README.md), [STATUS.md](../../STATUS.md) e [CHANGELOG.md](../../CHANGELOG.md). Melhorias de tradução via Pull Request são bem-vindas.
