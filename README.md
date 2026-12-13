# Manga Translation System

Hệ thống chạy local hỗ trợ dịch truyện tranh từ MangaDex sang tiếng Việt: thu thập ảnh, OCR, dịch thuật có ngữ cảnh của chính bộ truyện, xóa chữ và typeset tiếng Việt, lưu ảnh đã dịch để đọc offline.

> **Trạng thái:** Discovery & Architecture Planning (Phase P0). Chưa có code chức năng.

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [CLAUDE.md](CLAUDE.md) | Quy tắc làm việc của Claude Code |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc, module, pipeline, dữ liệu |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Quy trình Issue → Branch → HANDOFF → PR, Git |
| [docs/TESTING.md](docs/TESTING.md) | Chiến lược test |
| [docs/CI-CD.md](docs/CI-CD.md) | Git hooks, GitHub Actions, Quality Gates |
| [specs/REQUIREMENTS.md](specs/REQUIREMENTS.md) | Yêu cầu FR/NFR và các override |
| [specs/ROADMAP.md](specs/ROADMAP.md) | Lộ trình theo phase |
| [specs/DECISIONS/](specs/DECISIONS/) | Architecture Decision Records |
| [specs/handoff/](specs/handoff/) | HANDOFF theo từng Issue |

## Tech stack (dự kiến)

Python 3.12 (`uv`) · FastAPI + Jinja/HTMX · PostgreSQL 18 · comic-text-detector + PaddleOCR (CPU) · LaMa ONNX · Pillow · Playwright · Ollama.

## Môi trường yêu cầu

- Windows 11 / Linux, CPU (không bắt buộc GPU), ≥ 16 GB RAM
- Python 3.12, `uv`, PostgreSQL 18, Ollama (tùy chọn), Git, GitHub CLI

Hướng dẫn cài đặt sẽ được bổ sung khi có scaffold dự án (xem [specs/ROADMAP.md](specs/ROADMAP.md), Phase P0).

## Lưu ý pháp lý

Hệ thống tôn trọng điều khoản sử dụng và rate limit của MangaDex và các website nguồn, không vượt CAPTCHA hoặc cơ chế kiểm soát truy cập. Tự động hóa giao diện ChatGPT có rủi ro vi phạm điều khoản của OpenAI — xem [ADR-0004](specs/DECISIONS/ADR-0004-ai-provider-interface.md).

## License

[MIT](LICENSE)
