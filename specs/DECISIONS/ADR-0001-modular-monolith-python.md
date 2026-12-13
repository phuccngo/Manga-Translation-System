# ADR-0001: Modular Monolith bằng Python 3.12

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Một developer, chạy local, một người dùng. Cần OCR, xử lý ảnh, LLM local, browser automation, web UI. Phần lớn thư viện OCR/CV/ML chỉ có hệ sinh thái tốt trên Python. Python hệ thống là 3.14, chưa có wheel cho nhiều thư viện ML.

## Quyết định

- Modular Monolith: một process gồm web UI (FastAPI + Jinja/HTMX) và worker.
- Python 3.12, quản lý bằng `uv`.
- Ranh giới module kiểm bằng import-linter (xem `docs/ARCHITECTURE.md` §2).

## Phương án đã cân nhắc

- **Microservices / nhiều service:** quá nặng để vận hành và debug cho một người. Loại.
- **TypeScript/Node:** thiếu model OCR/inpaint native. Loại.
- **Frontend SPA (React):** thêm build chain; chỉ cân nhắc khi editor region quá phức tạp cho HTMX + canvas.
- **Desktop app (Tauri/Electron):** chi phí đóng gói không cần thiết. Loại.

## Hệ quả

- Triển khai và debug đơn giản; có thể tách worker ra process riêng sau này nếu cần.
- Phải giữ kỷ luật ranh giới module bằng công cụ, không chỉ bằng quy ước.

## Việc cần xác minh

- Wheel PaddleOCR / onnxruntime cho Python 3.12 trên Windows (Issue scaffold).
