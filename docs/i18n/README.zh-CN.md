# Census Research Engine (简体中文)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <strong>简体中文</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Census Research Engine v0.210 系统架构图\">
  </picture>
</p>

> 本页为简体中文概览。完整技术文档、术语悬停提示词表与全部工具说明请参见英文版 [README.md](../../README.md)。

## 项目简介

**Census Research Engine** 是面向美国人口普查与公共卫生数据的科研级分析引擎：支持跨地区与跨年份的可比指标提取、严格的统计不确定性量化，并一键生成出版级表格、无障碍地图与可复现结果包。

系统整合了 **ACS**（美国社区调查）区域估计、**PUMS** 微观样本、2020 年人口普查数据及外部公共卫生数据（CDC WONDER、PLACES、County Health Rankings、BEA RPP）。当前 **`v0.210.1`** 版本包含：

- **85 个 Layer A MCP 工具**（经模拟验证的统计推断、数据提取、空间建模与诊断）+ **31 个完全隔离的 Layer B MCP 工具**（文献混合 RAG 检索与实证复现账本，与 `census/` 零耦合）。
- **28 个预注册清单方法**与 **40 个离线测试的智能体路由契约**。
- **51+ 个社会公益小区域筛查工具**（`census/screen_catalog.py`）：覆盖公共卫生、贫富不平等（Erreygers、Gini、Atkinson、FGT、Theil）、环境正义（热浪脆弱性、PM2.5、铅暴露、SVI）、医疗可达性（2SFCA、孕产与药房荒漠）、宽带与住房压力。
- **全美 50 州 + 华盛顿特区（`3,138` 县）多连通分量与时空 BYM2 疾病制图**，含空间分块交叉验证。
- **实证复现与校准流水线**：内置 SQLite + FTS5 复现账本，已校准 **14 项公开发表研究**、完成 **26 项差异诊断敏感性实验**，并自动预警**辛普森悖论（Simpson's Paradox）**符号反转。
- **隐私保护与无障碍输出**：自动隐藏 `1–9` 小样本并执行二级隐私保护、计算 **Manski `[0, 9]`** 严格上下界、生成 **SHA-256** 校验包与离线可用的 **WCAG** 无障碍 HTML 地图。

## 双层架构

1. **Layer B（探索与文献层，31 个 MCP 工具）：** FTS5 关键词 + BM25 + BGE 稠密向量 + 全文段落 `psg:*` 混合检索，经 RRF 融合与 BGE 重排生成可追溯假设种子。
2. **人工预注册闸门（Pre-Reg Gate）：** 锁定分析清单与 SHA-256 哈希，检查跨年份变量一致性与循环推理防护。
3. **Layer A（验证统计引擎，85 个 MCP 工具）：** 传播 80 组复制权重 **SDR** 标准误、标记高噪声区域（`CV > 30%`）、开展差异校准并封装可复现研究结果包（`y*`）。

## 安装与快速开始

需要 Python 3.11+ 与 SciPy 1.16+。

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

## 核心术语通俗词表

| 术语 | 通俗解释 |
| :--- | :--- |
| **ACS / PUMS** | 美国社区调查区域统计表，以及去标识化的个人/家庭微观抽样记录。 |
| **BYM2** | 贝叶斯空间统计模型，通过借鉴邻近县信息来平滑人口稀少县的剧烈波动率。 |
| **SDR（80 组复制权重）** | 人口普查局官方标准误计算法：用 80 组复制权重重复拟合以精确反映抽样误差。 |
| **CV > 30%** | 变异系数超过 30%，意味着标准误相对估计值过大，小区域数据不够可靠。 |
| **Manski `[0, 9]` 边界** | 对被隐藏的 `1–9` 死亡数分别代入 `0` 与 `9` 计算出的严格最坏/最好情形区间，不猜测个体数据。 |
| **辛普森悖论** | 未调整的总体趋势在控制年龄、吸烟等关键混杂因素后方向发生反转的现象。 |
| **RAG / FTS5 / RRF** | 结合关键词检索（FTS5）与语义向量检索的本地文献检索增强技术，通过倒数排名融合排序。 |
| **MCP / SHA-256** | 标准化 AI 工具调用协议（Model Context Protocol）以及用于防篡改和复现验证的加密指纹。 |

## 许可协议与完整文档

本项目采用 **GNU AGPL v3.0 或更高版本**许可（[LICENSE](../../LICENSE)）。更多详情请查阅 [README.md](../../README.md)、[STATUS.md](../../STATUS.md) 与 [CHANGELOG.md](../../CHANGELOG.md)。欢迎通过 Pull Request 改进翻译。
