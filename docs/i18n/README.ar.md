<div dir="rtl">

# محرك أبحاث التعداد — Census Research Engine (العربية)

<p align="center" dir="ltr">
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
  <strong>العربية</strong> ·
  <a href="README.hi.md">हिन्दी</a> ·
  <a href="README.uk.md">Українська</a>
</p>

<p align="center" dir="ltr">
  <a href="https://doi.org/10.5281/zenodo.23925301"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23925301.svg" alt="DOI"></a>
  <a href="https://github.com/cafeTechne/Census-Research-Engine/releases"><img src="https://img.shields.io/badge/release-v0.210.0-06b6d4.svg" alt="Release v0.210.0"></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="License: AGPL v3"></a>
  <a href="../../pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+"></a>
</p>

<p align=\"center\">
  <picture>
    <source media=\"(min-width: 768px)\" srcset=\"../../docs/assets/census_research_engine_architecture.png\">
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"معمارية Census Research Engine v0.210\">
  </picture>
</p>

> تقدم هذه الصفحة ملخصاً باللغة العربية. للاطلاع على التوثيق التقني الكامل والمعجم التفاعلي وقائمة الأدوات الكاملة، يرجى الرجوع إلى [README.md (English)](../../README.md).

## نظرة عامة

**Census Research Engine** هو حزمة بحثية لبيانات التعداد الأمريكي والصحة العامة: يستخرج مؤشرات قابلة للمقارنة عبر الأماكن والسنوات، ويقيس عدم اليقين الإحصائي بدقة، وينتج جداول وخرائط ميسّرة وحزم نتائج قابلة لإعادة الإنتاج.

يتضمن الإصدار **`v0.210.0`**:
- **85 أداة MCP في الطبقة A** (استدلال إحصائي مُختبر بالمحاكاة، استخراج، ونماذج مكانية) + **31 أداة MCP في الطبقة B** معزولة تماماً (بحث هجين في الأدبيات RAG وسجل تكرار تجريبي).
- **28 منهجية مسجلة مسبقاً** و**40 عقد توجيه للوكلاء** مختبرة دون اتصال.
- **51+ أداة فحص مجتمعي للمناطق الصغيرة** (`census/screen_catalog.py`): الصحة العامة، عدم المساواة (Erreygers، Gini، Atkinson، FGT، Theil)، العدالة البيئية (الحرارة، PM2.5، الرصاص، SVI)، الوصول للرعاية الصحية (2SFCA)، الإنترنت السريع والإسكان.
- **رسم خرائط مكانية BYM2 لـ 50 ولاية + العاصمة (`3,138` مقاطعة)** مع امتداد زمكاني وتحقق متقاطع مكاني.
- **معايرة تجريبية (`14` دراسة منشورة، `26` تجربة لتشخيص الفوارق)** مع تنبيه تلقائي لـ **مفارقة سيمبسون (Simpson's Paradox)**.
- **الخصوصية وإمكانية الوصول:** إخفاء الأعداد الصغيرة `1–9`، حدود **Manski `[0, 9]`**، بصمات **SHA-256** وخرائط HTML متوافقة مع **WCAG** تعمل دون إنترنت (Zero-CDN).

## البدء السريع

يتطلب Python 3.11+ و SciPy 1.16+.

</div>

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

<div dir="rtl">

## معجم المصطلحات الأساسية

| المصطلح | الشرح المبسط |
| :--- | :--- |
| **ACS / PUMS** | المسح المجتمعي الأمريكي (تقديرات المناطق) والبيانات التفصيلية مجهولة الهوية للأفراد والأسر. |
| **BYM2** | نموذج مكاني بايزي يثبّت المعدلات المتقلبة في المقاطعات الصغيرة عبر الاستفادة من المقاطعات المجاورة. |
| **SDR (80 تكراراً)** | الطريقة الرسمية لمكتب التعداد لحساب الأخطاء المعيارية عبر 80 عموداً من الأوزان المتكررة. |
| **CV > 30%** | معامل تباين يتجاوز 30%: يشير إلى أن التقدير الإحصائي غير موثوق بما يكفي في المناطق الصغيرة. |
| **حدود Manski `[0, 9]`** | نطاق رياضي مضمون (أسوأ/أفضل حالة) للأعداد المخفية `1–9` دون تخمين أي خلية مخفية. |
| **مفارقة سيمبسون** | انعكاس اتجاه العلاقة الأولية عند ضبط عوامل مؤثرة أساسية مثل العمر أو التدخين. |
| **RAG / FTS5 / RRF** | بحث محلي في الأدبيات يجمع بين الكلمات المفتاحية والمتجهات الدلالية عبر Reciprocal Rank Fusion. |
| **MCP / SHA-256** | بروتوكول قياسي لاستدعاء الأدوات للوكلاء الذكيين وبصمة تشفير تثبت قابلية إعادة الإنتاج. |

## الترخيص والتوثيق الكامل

مرخّص بموجب **GNU AGPL v3.0 أو أحدث** ([LICENSE](../../LICENSE)). راجع [README.md](../../README.md) و[STATUS.md](../../STATUS.md) و[CHANGELOG.md](../../CHANGELOG.md). نرحب بمساهمات تحسين الترجمة عبر Pull Request.

</div>
