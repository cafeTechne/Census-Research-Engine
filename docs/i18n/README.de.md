# Census Research Engine (Deutsch)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <strong>Deutsch</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Architektur der Census Research Engine v0.210\">
  </picture>
</p>

> Diese Seite bietet eine kompakte deutsche Übersicht. Die vollständige technische Dokumentation, das interaktive Glossar und alle Werkzeugreferenzen finden Sie in [README.md (English)](../../README.md).

## Überblick

**Census Research Engine** ist ein Forschungs-Toolkit für US-Zensus- und Public-Health-Daten: Es extrahiert räumlich und zeitlich vergleichbare Kennzahlen, quantifiziert statistische Unsicherheit und erzeugt reproduzierbare Tabellen, barrierefreie Karten und kryptografisch versiegelte Ergebnisbündel.

Das System kombiniert **ACS**-Gebietsschätzungen, **PUMS**-Mikrodaten, Daten des US-Zensus 2020 sowie externe Gesundheitsdaten (CDC WONDER, PLACES, County Health Rankings, BEA RPP). Version **`v0.210.0`** bietet:

- **85 Layer-A-MCP-Tools** (simulationsvalidierte Inferenz, Datenextraktion, Raummodelle) + **31 strikt isolierte Layer-B-MCP-Tools** (hybride Literatur-RAG-Suche & Replikationsregister).
- **28 präregistrierte Manifest-Methoden** und **40 offline geprüfte Agenten-Routing-Verträge**.
- **51+ gemeinwohlorientierte Kleinraum-Screens** (`census/screen_catalog.py`): Gesundheit, Ungleichheit (Erreygers, Gini, Atkinson, FGT, Theil), Umweltgerechtigkeit (Hitze, PM2.5, Blei, SVI), Gesundheitsversorgung (2SFCA), Breitband und Wohnen.
- **50-Staaten + DC (`3.138` Countys) BYM2-Krankheitskartierung** inkl. raum-zeitlicher Erweiterung und räumlicher Block-Kreuzvalidierung.
- **Empirische Kalibrierung (`14` publizierte Studien, `26` Disparitäts-Diagnoseexperimente)** in einer lokalen SQLite+FTS5-Datenbank, inklusive automatischer **Simpson-Paradoxon**-Warnung.
- **Datenschutz & Barrierefreiheit:** Primär-/Sekundärsperrung für Fallzahlen `1–9`, **Manski-`[0, 9]`-Schranken**, **SHA-256**-Prüfsummen und offline-fähige **WCAG**-HTML-Karten (Zero-CDN CSP).

## Schnellstart

Erfordert Python 3.11+ und SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## Kurzglossar

| Begriff | Erklärung |
| :--- | :--- |
| **ACS / PUMS** | Laufende US-Haushaltsbefragung (Gebietswerte) sowie anonymisierte Einzel-/Haushaltsdatensätze. |
| **BYM2** | Bayessches Raummodell, das verrauschte Raten kleiner Countys durch Nachbarschaftsinformation stabilisiert. |
| **SDR (80 Replikate)** | Offizielles Census-Verfahren zur Standardfehlerberechnung über 80 Replikat-Gewichtungsspalten. |
| **CV > 30%** | Variationskoeffizient über 30%: zeigt statistisch unzuverlässige Kleinraumschätzungen an. |
| **Manski-`[0, 9]`-Schranken** | Mathematisch garantierte Worst-/Best-Case-Grenzen bei unterdrückten Fallzahlen `1–9` ohne Raten einzelner Zellen. |
| **Simpson-Paradoxon** | Richtungsumkehr eines rohen Zusammenhangs nach Kontrolle zentraler Störgrößen (z. B. Alter, Rauchen). |
| **RAG / FTS5 / RRF** | Lokale Literatursuche, die Stichwortsuche (FTS5) und semantische Vektoren per Reciprocal Rank Fusion vereint. |
| **MCP / SHA-256** | Standardisiertes KI-Tool-Protokoll sowie kryptografischer Fingerabdruck für Reproduzierbarkeit. |

## Lizenz & vollständige Dokumentation

Lizenziert unter **GNU AGPL v3.0 oder neuer** ([LICENSE](../../LICENSE)). Siehe [README.md](../../README.md), [STATUS.md](../../STATUS.md) und [CHANGELOG.md](../../CHANGELOG.md). Übersetzungsverbesserungen via Pull Request sind willkommen.
