# Census Research Engine (Tiếng Việt)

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
  <strong>Tiếng Việt</strong> ·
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
    <img src=\"../../docs/assets/census_research_engine_architecture_vertical.png\" alt=\"Kiến trúc Census Research Engine v0.210\">
  </picture>
</p>

> Đây là bản tóm tắt bằng tiếng Việt. Tài liệu kỹ thuật đầy đủ, bảng thuật ngữ tương tác và danh mục công cụ chi tiết nằm tại [README.md (English)](../../README.md).

## Tổng quan

**Census Research Engine** là bộ công cụ nghiên cứu dữ liệu Điều tra Dân số Hoa Kỳ (US Census) và y tế công cộng: trích xuất chỉ số so sánh được qua nhiều địa phương và nhiều năm, lượng hóa độ bất định thống kê, và tạo bảng biểu, bản đồ dễ tiếp cận cùng gói kết quả có thể tái lập.

Phiên bản **`v0.210.0`** bao gồm:
- **85 công cụ MCP Lớp A** (suy luận thống kê đã kiểm chứng qua mô phỏng, trích xuất, mô hình không gian) + **31 công cụ MCP Lớp B** tách biệt hoàn toàn (tìm kiếm tài liệu RAG lai và sổ cái tái lập).
- **28 phương pháp bản kê khai đăng ký trước** và **40 hợp đồng định tuyến tác tử** được kiểm thử ngoại tuyến.
- **51+ bộ sàng lọc cộng đồng cấp khu vực nhỏ** (`census/screen_catalog.py`): y tế, bất bình đẳng (Erreygers, Gini, Atkinson, FGT, Theil), công bằng môi trường (nắng nóng, PM2.5, chì, SVI), tiếp cận y tế (2SFCA), băng thông rộng và nhà ở.
- **Bản đồ không gian BYM2 toàn 50 bang + DC (`3.138` quận)** kèm mở rộng không-thời gian và kiểm định chéo theo khối không gian.
- **Hiệu chỉnh thực nghiệm (`14` nghiên cứu đã công bố, `26` thí nghiệm chẩn đoán sai lệch)** với cảnh báo tự động **Nghịch lý Simpson**.
- **Bảo mật & khả năng tiếp cận:** ẩn ô nhỏ `1–9`, cận **Manski `[0, 9]`**, mã băm **SHA-256** và bản đồ HTML chuẩn **WCAG** không cần CDN ngoài.

## Bắt đầu nhanh

Yêu cầu Python 3.11+ và SciPy 1.16+.

```bash
git clone https://github.com/cafeTechne/Census-Research-Engine
cd Census-Research-Engine
pip install -r requirements.txt
python -m census doctor
```

## Thuật ngữ cơ bản

| Thuật ngữ | Giải thích ngắn gọn |
| :--- | :--- |
| **ACS / PUMS** | Khảo sát Cộng đồng Hoa Kỳ (ước lượng theo khu vực) và dữ liệu vi mô cá nhân/hộ gia đình đã ẩn danh. |
| **BYM2** | Mô hình không gian Bayes giúp ổn định tỷ lệ nhiễu ở các quận nhỏ bằng cách mượn thông tin từ quận lân cận. |
| **SDR (80 trọng số lặp)** | Phương pháp chính thức của Cục Điều tra Dân số để tính sai số chuẩn qua 80 cột trọng số lặp lại. |
| **CV > 30%** | Hệ số biến thiên trên 30%: cảnh báo ước lượng khu vực nhỏ có sai số quá lớn. |
| **Cận Manski `[0, 9]`** | Khoảng toán học chắc chắn (tốt nhất/xấu nhất) cho số liệu bị ẩn `1–9` mà không phỏng đoán từng ô. |
| **Nghịch lý Simpson** | Xu hướng thô đảo ngược chiều khi kiểm soát yếu tố gây nhiễu chính như tuổi tác hay hút thuốc. |
| **RAG / FTS5 / RRF** | Tìm kiếm tài liệu cục bộ kết hợp từ khóa (FTS5) và vector ngữ nghĩa bằng Reciprocal Rank Fusion. |
| **MCP / SHA-256** | Giao thức chuẩn cho tác tử AI gọi công cụ và dấu vân tay mật mã chứng minh khả năng tái lập. |

## Giấy phép & Tài liệu đầy đủ

Phát hành theo giấy phép **GNU AGPL v3.0 trở lên** ([LICENSE](../../LICENSE)). Xem [README.md](../../README.md), [STATUS.md](../../STATUS.md) và [CHANGELOG.md](../../CHANGELOG.md). Hoan nghênh Pull Request cải thiện bản dịch.
