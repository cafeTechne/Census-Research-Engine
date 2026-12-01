# Census Research Engine (हिन्दी)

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
  <a href="README.tl.md">Tagalog</a> ·
  <a href="README.ar.md">العربية</a> ·
  <strong>हिन्दी</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Census Research Engine v0.210 वास्तुकला\">
  </picture>
</p>

> यह पृष्ठ हिन्दी में संक्षिप्त परिचय प्रदान करता है। पूर्ण तकनीकी दस्तावेज़, इंटरैक्टिव शब्दावली और सभी टूल्स का विवरण अंग्रेज़ी [README.md](../../README.md) में उपलब्ध है।

## परिचय

**Census Research Engine** अमेरिकी जनगणना (US Census) और सार्वजनिक स्वास्थ्य डेटा के लिए एक शोध टूलकिट है: यह विभिन्न स्थानों और वर्षों के बीच तुलनात्मक संकेतक निकालता है, सांख्यिकीय अनिश्चितता मापता है, और तालिकाएँ, सुलभ मानचित्र तथा पुनरुत्पादनीय परिणाम बंडल तैयार करता है।

संस्करण **`v0.210.1`** की प्रमुख विशेषताएँ:
- **85 Layer A MCP टूल्स** (सिमुलेशन-सत्यापित सांख्यिकी, डेटा निष्कर्षण, स्थानिक मॉडलिंग) + **31 पृथक Layer B MCP टूल्स** (हाइब्रिड साहित्य RAG खोज और प्रतिकृति खाता-बही)।
- **28 पूर्व-पंजीकृत मैनिफेस्ट विधियाँ** और **40 ऑफ़लाइन-परीक्षित एजेंट रूटिंग अनुबंध**।
- **51+ जनहित लघु-क्षेत्र जांच उपकरण** (`census/screen_catalog.py`): स्वास्थ्य, असमानता (Erreygers, Gini, Atkinson, FGT, Theil), पर्यावरणीय न्याय (गर्मी, PM2.5, सीसा, SVI), स्वास्थ्य सेवा पहुँच (2SFCA), ब्रॉडबैंड और आवास।
- **50 राज्य + DC (`3,138` काउंटी) BYM2 स्थानिक और स्थान-कालिक मैपिंग** तथा स्थानिक ब्लॉक क्रॉस-वैलिडेशन।
- **अनुभवजन्य अंशांकन (`14` प्रकाशित अध्ययन, `26` असमानता निदान प्रयोग)** और **सिम्पसन पैराडॉक्स (Simpson's Paradox)** की स्वचालित चेतावनी।
- **गोपनीयता और सुगम्यता:** `1–9` छोटी संख्याओं का संरक्षण, **Manski `[0, 9]` सीमाएँ**, **SHA-256** सत्यापन और ऑफ़लाइन **WCAG** HTML मानचित्र (Zero-CDN)।

## त्वरित शुरुआत

Python 3.11+ और SciPy 1.16+ आवश्यक हैं।

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## प्रमुख शब्दावली

| शब्द | सरल अर्थ |
| :--- | :--- |
| **ACS / PUMS** | अमेरिकी समुदाय सर्वेक्षण (क्षेत्रीय अनुमान) तथा अनाम व्यक्तिगत/पारिवारिक सूक्ष्म डेटा। |
| **BYM2** | बेयसियन स्थानिक मॉडल जो पड़ोसी काउंटियों की जानकारी लेकर छोटी काउंटियों की अस्थिर दरों को स्थिर करता है। |
| **SDR (80 प्रतिकृतियाँ)** | 80 प्रतिकृति भार स्तंभों के माध्यम से मानक त्रुटि निकालने की जनगणना ब्यूरो की आधिकारिक विधि। |
| **CV > 30%** | विचरण गुणांक 30% से अधिक: संकेत देता है कि छोटे क्षेत्र का अनुमान पर्याप्त विश्वसनीय नहीं है। |
| **Manski `[0, 9]` सीमाएँ** | छिपाई गई `1–9` संख्याओं के लिए 0 और 9 रखकर निकाली गई गणितीय रूप से सुनिश्चित न्यूनतम/अधिकतम सीमा। |
| **सिम्पसन पैराडॉक्स** | आयु या धूम्रपान जैसे प्रमुख कारकों को नियंत्रित करने पर प्रारंभिक प्रवृत्ति की दिशा उलट जाना। |
| **RAG / FTS5 / RRF** | कीवर्ड खोज (FTS5) और अर्थपूर्ण वेक्टर खोज को जोड़ने वाली स्थानीय साहित्य खोज प्रणाली। |
| **MCP / SHA-256** | AI टूल्स के लिए मानक प्रोटोकॉल और परिणामों की प्रमाणिकता हेतु क्रिप्टोग्राफ़िक हैश। |

## लाइसेंस और पूर्ण दस्तावेज़

**GNU AGPL v3.0 या उसके बाद के संस्करण** के अंतर्गत लाइसेंस प्राप्त ([LICENSE](../../LICENSE))। अधिक जानकारी के लिए [README.md](../../README.md), [STATUS.md](../../STATUS.md) और [CHANGELOG.md](../../CHANGELOG.md) देखें। अनुवाद सुधार हेतु Pull Request का स्वागत है।
