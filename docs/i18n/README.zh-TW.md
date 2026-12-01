# Census Research Engine (繁體中文)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <strong>繁體中文</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Census Research Engine v0.210 系統架構圖\">
  </picture>
</p>

> 本頁為繁體中文概覽。完整技術文件、術語懸停提示詞表與全部工具說明請參閱英文版 [README.md](../../README.md)。

## 專案簡介

**Census Research Engine** 是專為美國人口普查與公共衛生資料設計的研究工具組：可跨地區與跨年份擷取可比較指標、量化統計不確定性，並輸出可供發表之表格、無障礙地圖與可重現研究封裝包。

系統結合 **ACS** 區域估計、**PUMS** 微觀樣本、2020 年人口普查計數與外部公衛資料（CDC WONDER、PLACES、County Health Rankings、BEA RPP）。最新 **`v0.210.1`** 版本包含：

- **85 個 Layer A MCP 工具**（經模擬驗證之統計推論、資料擷取與空間模型）+ **31 個嚴格隔離之 Layer B MCP 工具**（混合文獻 RAG 檢索與實證重現帳本）。
- **28 種預先註冊清單方法**與 **40 項離線測試代理路由契約**。
- **51+ 項公益小區域篩檢診斷工具**（`census/screen_catalog.py`）：涵蓋公衛監測、不平等指標（Erreygers、Gini、Atkinson、FGT、Theil）、環境正義（熱浪、PM2.5、鉛危害、SVI）、醫療可近性（2SFCA）、寬頻與住宅壓力。
- **全美 50 州 + DC（`3,138` 郡）多連通分量與時空 BYM2 空間疾病製圖**及空間分塊交叉驗證。
- **實證重現與校準帳本**：已校準 **14 篇已發表研究**與 **26 項差異診斷實驗**，並自動偵測**辛普森悖論（Simpson's Paradox）**符號反轉。
- **隱私與無障礙保護**：支援 `1–9` 小樣本隱私遮罩、**Manski `[0, 9]`** 數學邊界、**SHA-256** 完整性驗證與無外部相依（Zero-CDN）**WCAG** HTML 地圖。

## 安裝與快速開始

需要 Python 3.11+ 與 SciPy 1.16+。

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## 核心術語白話詞表

| 術語 | 白話說明 |
| :--- | :--- |
| **ACS / PUMS** | 美國社區調查區域估計表，以及去識別化的個人與家戶微觀抽樣資料。 |
| **BYM2** | 貝氏空間模型，藉由借用鄰近郡縣資訊來穩定小郡縣波動劇烈的統計率。 |
| **SDR（80 組複製權重）** | 人口普查局官方標準誤計算法，以 80 組複製權重重覆擬合估計抽樣誤差。 |
| **CV > 30%** | 變異係數超過 30%，代表標準誤過大、小區域估計值不可靠。 |
| **Manski `[0, 9]` 邊界** | 針對被隱藏的 `1–9` 計數代入 `0` 與 `9` 所得的嚴格最壞／最佳區間，不猜測個別隱藏值。 |
| **辛普森悖論** | 未調整的關聯方向在控制年齡、吸菸等關鍵干擾因子後出現反轉。 |
| **RAG / FTS5 / RRF** | 結合關鍵字檢索與語意向量檢索的本地文獻檢索增強架構，以倒數排名融合排序。 |
| **MCP / SHA-256** | 標準化工具呼叫介面（Model Context Protocol）及確保結果不可竄改與可重現的雜湊指紋。 |

## 授權與完整文件

採用 **GNU AGPL v3.0 或更新版本**授權（[LICENSE](../../LICENSE)）。完整說明請見 [README.md](../../README.md)、[STATUS.md](../../STATUS.md) 與 [CHANGELOG.md](../../CHANGELOG.md)。歡迎透過 Pull Request 協助完善翻譯。
