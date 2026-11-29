# Census Research Engine (한국어)

<p align="center">
  <a href="../../README.md">English</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.pt.md">Português</a> ·
  <a href="README.ja.md">日本語</a> ·
  <strong>한국어</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Census Research Engine v0.210 아키텍처\">
  </picture>
</p>

> 이 문서는 한국어 요약 안내서입니다. 전체 기술 문서, 용어 툴팁 사전 및 모든 도구 레퍼런스는 영문 [README.md](../../README.md)를 참고하세요.

## 소개

**Census Research Engine**은 미국 인구조사(US Census) 및 공중보건 데이터를 위한 연구용 분석 엔진입니다. 지역과 연도 간 비교 가능한 지표를 추출하고 통계적 불확실성을 정량화하며, 표·접근성 지도·재현 가능한 연구 번들까지 한 번에 생성합니다.

**`v0.210.0`** 주요 기능:
- **Layer A MCP 도구 85개**(시뮬레이션 검증 통계 추론·추출·공간 모델) + **완전 격리된 Layer B MCP 도구 31개**(하이브리드 문헌 RAG 및 재현성 원장).
- **28개 사전등록 매니페스트 방법론** 및 오프라인 검증된 **40개 에이전트 라우팅 계약**.
- **51+개 공익 소지역 진단 스크린**(`census/screen_catalog.py`): 보건, 불평등(Erreygers·Gini·Atkinson·FGT·Theil), 환경정의(폭염·PM2.5·납·SVI), 의료 접근성(2SFCA), 광대역 인터넷, 주거.
- **미국 50개 주 + DC(`3,138`개 카운티) BYM2 공간·시공간 질병 매핑** 및 공간 블록 교차검증.
- **실증 재현 및 보정 파이프라인**: 출판 연구 **14편**·차이 진단 실험 **26건**을 SQLite + FTS5 원장에 색인하고 **심슨의 역설(Simpson's Paradox)** 부호 반전을 자동 경고합니다.
- **프라이버시 및 웹 접근성**: `1–9` 소규모 셀 비식별 보호, **Manski `[0, 9]` 구간**, **SHA-256** 무결성 해시, 외부 스크립트 없는 **WCAG** HTML 지도(Zero-CDN).

## 빠른 시작

Python 3.11+ 및 SciPy 1.16+가 필요합니다.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## 핵심 용어 해설

| 용어 | 쉬운 설명 |
| :--- | :--- |
| **ACS / PUMS** | 미국 지역사회조사(지역별 추정치) 및 익명화된 개인·가구 마이크로데이터. |
| **BYM2** | 인접 카운티의 정보를 활용해 인구가 적은 카운티의 변동 큰 비율을 안정화하는 베이지안 공간 모델. |
| **SDR (80개 반복 가중치)** | 80개 반복 가중치 열로 재추정하여 표준오차를 계산하는 미국 인구조사국 공식 방법. |
| **CV > 30%** | 변동계수 30% 초과: 추정치 대비 오차가 커서 소지역 의사결정에 신뢰도가 낮음을 표시. |
| **Manski `[0, 9]` 구간** | 비공개 처리된 `1–9` 건수에 0과 9를 대입해 구하는 수학적으로 보장된 최악/최선 범위. |
| **심슨의 역설** | 연령·흡연 등 핵심 교란변수를 통제하면 기존 추세의 방향이 반대로 뒤집히는 현상. |
| **RAG / FTS5 / RRF** | 키워드 검색(FTS5)과 의미 벡터 검색을 RRF로 결합하는 로컬 문헌 검색 파이프라인. |
| **MCP / SHA-256** | AI 에이전트용 표준 도구 호출 프로토콜(MCP)과 재현성 검증용 암호화 지문(SHA-256). |

## 라이선스 및 전체 문서

**GNU AGPL v3.0 이상**으로 배포됩니다([LICENSE](../../LICENSE)). 자세한 내용은 [README.md](../../README.md), [STATUS.md](../../STATUS.md), [CHANGELOG.md](../../CHANGELOG.md)를 확인하세요. 번역 개선 Pull Request를 환영합니다.
