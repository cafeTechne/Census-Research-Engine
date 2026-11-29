# Census Research Engine (日本語)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.pt.md">Português</a> ·
  <strong>日本語</strong> ·
  <a href="README.ko.md">한국어</a> ·
  <a href="README.vi.md">Tiếng Việt</a> ·
  <a href="README.tl.md">Tagalog</a> ·
  <a href="README.ar.md">العربية</a> ·
  <a href="README.hi.md">हिन्दी</a> ·
  <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <a href="https://doi.org/10.5281/zenodo.23925301"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23925301.svg" alt="DOI"></a>
  <a href="https://github.com/cafeTechne/Census-Research-Engine/releases"><img src="https://img.shields.io/badge/release-v0.209.1-06b6d4.svg" alt="Release v0.209.1"></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"></a>
  <a href="../../pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+"></a>
</p>

<p align=\"center\">
  <picture>
    <source media=\"(min-width: 768px)\" srcset=\"../../docs/assets/census_research_engine_architecture.png\">
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Census Research Engine v0.209 アーキテクチャ\">
  </picture>
</p>

> 本ページは日本語の概要ガイドです。詳細な技術仕様、ツール一覧、ホバー用語解説付きフルドキュメントは英語版 [README.md](../../README.md) をご覧ください。

## 概要

**Census Research Engine** は米国国勢調査（US Census）および公衆衛生データ向けの研究ツールキットです。地域・年次間で比較可能な指標の抽出、厳密な統計的不確実性の定量化、表・アクセシブル地図・再現可能な結果バンドルの生成までを一貫して行います。

最新バージョン **`v0.209.1`** の主な構成：
- **Layer A MCP ツール 85 種**（シミュレーション検証済みの統計推論・抽出・空間モデリング）＋ **完全分離された Layer B MCP ツール 31 種**（ハイブリッド文献 RAG 検索および再現性台帳）。
- **事前登録マニフェスト手法 28 種**およびオフライン検証済みの**エージェント・ルーティング契約 40 件**。
- **社会貢献型小地域スクリーニング 51+ 種**（`census/screen_catalog.py`）：公衆衛生、格差指標（Erreygers・Gini・Atkinson・FGT・Theil）、環境正義（熱中症・PM2.5・鉛・SVI）、医療アクセス（2SFCA）、ブロードバンド、住宅。
- **全米 50 州＋DC（`3,138` 郡）対応 BYM2 空間・時空間疾患マッピング**および空間ブロック交差検証。
- **実証的再現・較正パイプライン**：公表研究 **14 件**・差異診断実験 **26 件**を SQLite + FTS5 台帳に収録し、**シンプソンのパラドックス**による符号反転を自動警告。
- **プライバシーとアクセシビリティ**：`1–9` 件セルの秘匿保護、**Manski `[0, 9]` 境界**、**SHA-256** 検証、外部依存なしの **WCAG** 準拠 HTML 地図（Zero-CDN CSP）。

## クイックスタート

Python 3.11+ および SciPy 1.16+ が必要です。

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## 基本用語集

| 用語 | わかりやすい説明 |
| :--- | :--- |
| **ACS / PUMS** | 米国コミュニティ調査（地域別集計値）および匿名化された個人・世帯ミクロデータ。 |
| **BYM2** | 隣接郡の情報を借りて人口の少ない郡の不安定な率を平滑化するベイズ空間モデル。 |
| **SDR（80 反復ウェイト）** | 80 列の反復ウェイトで再推定して標準誤差を算出する米国国勢調査局の公式手法。 |
| **CV > 30%** | 変動係数が 30% 超：推定値に対する誤差が大きく、小地域での信頼性が低いことを示す警告。 |
| **Manski `[0, 9]` 境界** | 秘匿された `1–9` 件に 0 と 9 を代入して得る厳密な最悪・最良区間（個別値を推測しない）。 |
| **シンプソンのパラドックス** | 年齢や喫煙などの交絡因子を調整すると、未調整の傾向と逆の符号になる現象。 |
| **RAG / FTS5 / RRF** | キーワード検索（FTS5）と意味ベクトル検索を RRF で統合するローカル文献検索基盤。 |
| **MCP / SHA-256** | AI エージェント向け標準ツール呼び出し規約（MCP）と、再現性・改ざん検知用の暗号ハッシュ。 |

## ライセンスと詳細ドキュメント

**GNU AGPL v3.0 以降**のもとで公開されています（[LICENSE](../../LICENSE)）。詳細は [README.md](../../README.md)、[STATUS.md](../../STATUS.md)、[CHANGELOG.md](../../CHANGELOG.md) を参照してください。翻訳改善の Pull Request を歓迎します。
