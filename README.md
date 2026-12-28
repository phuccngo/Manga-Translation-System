# Manga Translation System

Hệ thống chạy local hỗ trợ dịch truyện tranh từ MangaDex sang tiếng Việt: thu thập ảnh, OCR, dịch thuật có ngữ cảnh của chính bộ truyện, xóa chữ và typeset tiếng Việt, lưu ảnh đã dịch để đọc offline.

> **Trạng thái:** Phase P0 — đã có khung dự án (Issue #5). Chưa có code chức năng.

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
- `uv` (cài Python 3.12), Docker Desktop (PostgreSQL 18 chạy trong container), Git, `gitleaks`, GitHub CLI, Ollama (tùy chọn)

## Cài đặt

```bash
uv python install 3.12
uv sync
cp .env.example .env                 # đặt mật khẩu thật cho 3 role PostgreSQL và trong 4 URL (docs/DEVELOPMENT.md §5)
docker compose up -d --wait          # PostgreSQL 18, chỉ lắng nghe trên 127.0.0.1
uv run alembic upgrade head          # chạy bằng role owner (MIGRATION_DATABASE_URL)
git config core.hooksPath .githooks  # bật git hooks của dự án
uv run pytest                        # unit + integration (cần DB đang chạy)
```

Chi tiết (đổi cổng, `psql`, kiểm tra chất lượng): [docs/DEVELOPMENT.md §5](docs/DEVELOPMENT.md#5-môi-trường-local).

## Lưu ý pháp lý

Hệ thống tôn trọng điều khoản sử dụng và rate limit của MangaDex và các website nguồn, không vượt CAPTCHA hoặc cơ chế kiểm soát truy cập. Tự động hóa giao diện ChatGPT có rủi ro vi phạm điều khoản của OpenAI — xem [ADR-0004](specs/DECISIONS/ADR-0004-ai-provider-interface.md).

## License

[MIT](LICENSE)
