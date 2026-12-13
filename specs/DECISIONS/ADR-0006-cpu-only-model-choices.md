# ADR-0006: Lựa chọn model OCR / inpaint cho CPU

- **Trạng thái:** Proposed (chờ spike P3/P5)
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Không có GPU NVIDIA (Intel Iris Xe, 16 GB RAM). Ngôn ngữ nguồn MVP là English. Người dùng chấp nhận xử lý chậm, không dùng OCR cloud.

## Quyết định đề xuất

| Bước | Lựa chọn | Thay thế |
|---|---|---|
| Text detection | comic-text-detector (ONNX) — có mask chữ | PaddleOCR detection |
| OCR EN | PaddleOCR PP-OCR (en) | — |
| OCR VI (ảnh tham chiếu) | PaddleOCR latin | — |
| Inpaint | Fill/OpenCV cho nền phẳng; LaMa ONNX cho nền phức tạp | OpenCV Telea |
| Typeset | Pillow + font có tiếng Việt (OFL) | — |
| JP (sau MVP) | manga-ocr | — |

## Phương án đã cân nhắc

- **Tesseract:** kém với chữ manga cách điệu.
- **OCR cloud (Google Vision…):** tốn phí, gửi ảnh ra ngoài. Loại theo quyết định người dùng.

## Việc cần xác minh

- Độ chính xác/tốc độ detection + OCR trên bộ mẫu (ASM-03); tốc độ LaMa CPU (ASM-06); giấy phép model và font.
