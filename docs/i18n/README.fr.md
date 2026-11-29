# Census Research Engine (Français)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <strong>Français</strong> ·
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
  <a href="https://github.com/cafeTechne/Census-Research-Engine/releases"><img src="https://img.shields.io/badge/release-v0.210.0-06b6d4.svg" alt="Release v0.210.0"></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"></a>
  <a href="../../pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+"></a>
</p>

<p align=\"center\">
  <picture>
    <source media=\"(min-width: 768px)\" srcset=\"../../docs/assets/census_research_engine_architecture.png\">
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Architecture de Census Research Engine v0.210\">
  </picture>
</p>

> Cette page présente un aperçu en français. La documentation technique complète, le glossaire interactif et la liste détaillée des outils se trouvent dans [README.md (English)](../../README.md).

## Présentation

**Census Research Engine** est une boîte à outils de recherche pour les données du recensement américain (US Census) : elle extrait des indicateurs comparables dans l'espace et le temps, quantifie rigoureusement l'incertitude statistique et produit des tableaux, des cartes accessibles et des lots de résultats reproductibles.

Le moteur combine les estimations zonales de l'**ACS**, les microdonnées **PUMS**, le recensement de 2020 et des données de santé publique (CDC WONDER, PLACES, County Health Rankings, BEA RPP). La version **`v0.210.0`** offre :

- **85 outils MCP Couche A** (inférence statistique validée par simulation, extraction, modèles spatiaux) + **31 outils MCP Couche B** strictement isolés (recherche documentaire RAG hybride et registre de réplication).
- **28 méthodes de manifeste pré-enregistrées** et **40 contrats de routage d'agents** testés hors ligne.
- **51+ cribles pro-sociaux sur petites zones** (`census/screen_catalog.py`) : santé publique, inégalités (Erreygers, Gini, Atkinson, FGT, Theil), justice environnementale (chaleur, PM2.5, plomb, SVI), accès aux soins (2SFCA), haut débit et logement.
- **Cartographie spatiale BYM2 sur 50 États + DC (`3 138` comtés)** avec extension spatio-temporelle et validation croisée par blocs spatiaux.
- **Calibration empirique (`14` études publiées, `26` expériences de diagnostic de disparités)** indexées dans un registre local SQLite + FTS5, avec détection automatique du **paradoxe de Simpson**.
- **Confidentialité & accessibilité :** masquage primaire/secondaire des effectifs `1–9`, bornes de **Manski `[0, 9]`**, empreintes **SHA-256** et cartes HTML **WCAG** sans dépendances externes (Zero-CDN CSP).

## Installation rapide

Requiert Python 3.11+ et SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## Glossaire simplifié

| Terme | Définition |
| :--- | :--- |
| **ACS / PUMS** | Enquête continue du Census Bureau (agrégats géographiques) et microdonnées anonymisées d'individus/ménages. |
| **BYM2** | Modèle spatial bayésien stabilisant les taux bruités des petits comtés en empruntant de l'information aux comtés voisins. |
| **SDR (80 répliques)** | Méthode officielle du Census calculant les erreurs standards sur 80 colonnes de poids de réplication. |
| **CV > 30%** | Coefficient de variation supérieur à 30% : l'incertitude est trop élevée pour cibler de manière fiable une petite zone. |
| **Bornes de Manski `[0, 9]`** | Intervalle mathématique garanti (pire/meilleur cas) pour les taux agrégés contenant des cellules masquées `1–9`. |
| **Paradoxe de Simpson** | Inversion du sens d'une association brute une fois contrôlés des facteurs confondants clés (âge, tabagisme). |
| **RAG / FTS5 / RRF** | Recherche documentaire locale combinant mots-clés (FTS5) et vecteurs sémantiques fusionnés par Reciprocal Rank Fusion. |
| **MCP / SHA-256** | Protocole d'outils standardisé pour agents IA et empreinte cryptographique prouvant la reproductibilité des résultats. |

## Licence et documentation complète

Distribué sous licence **GNU AGPL v3.0 ou ultérieure** ([LICENSE](../../LICENSE)). Voir [README.md](../../README.md), [STATUS.md](../../STATUS.md) et [CHANGELOG.md](../../CHANGELOG.md). Les améliorations de traduction sont les bienvenues par Pull Request.
