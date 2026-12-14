# CLAUDE.md — Quy tắc làm việc của Claude Code trong dự án

> Tài liệu này là bắt buộc cho mọi phiên. Thiết kế chi tiết nằm trong `docs/` và `specs/`. Khi mâu thuẫn: `specs/REQUIREMENTS.md` (mục Overrides) > `specs/source/master-prompt.md`.

## 1. Mục tiêu dự án

**Manga Translation System**: phần mềm chạy local, một người dùng, dịch truyện tranh từ MangaDex sang tiếng Việt: thu thập ảnh → OCR → dịch (có Translation Context của chính bộ truyện) → xóa chữ, typeset tiếng Việt → lưu output vĩnh viễn để đọc offline.

Ưu tiên giải pháp thực tế, dễ vận hành cho developer làm một mình. Không thêm độ phức tạp kiểu enterprise khi không có lý do.

## 2. Kiến trúc tổng quan

Modular Monolith, Python 3.12 (`uv`), FastAPI + Jinja/HTMX (local web UI), PostgreSQL 18 + SQLAlchemy 2 + Alembic, job engine dựa trên DB (`FOR UPDATE SKIP LOCKED`), CPU-only (ONNX Runtime). Chi tiết: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Quyết định: [specs/DECISIONS/](specs/DECISIONS/).

| Module | Trách nhiệm |
|---|---|
| `domain` | Entity, enum, contract (Pydantic/Protocol). Không phụ thuộc infrastructure. |
| `ingestion` | MangaDex API, bảng tổng hợp phát hành, tải ảnh, version diff. |
| `storage` | Blob theo SHA-256, cache tạm, staging → promote output. |
| `ocr` | Text detection + recognition, text region, confidence. |
| `context` | Website Adapter (plugin), chuẩn hóa tham chiếu, Translation KB, retrieval. |
| `translation` | AI Provider Interface (Ollama, ChatGPT Browser, Manual, Fake), validation. |
| `imaging` | Mask, inpaint, typeset tiếng Việt, kiểm tra output. |
| `output` | Export, reader offline. |
| `jobs` | Job/stage_run, worker, retry, resume, rerun. |
| `application` | Use case, pipeline orchestrator — **chỉ module này điều phối các module khác**. |
| `web` | FastAPI routes, templates. Gọi `application`, không gọi thẳng infrastructure. |

## 3. Bất biến quan trọng (không được vi phạm)

1. `ocr`, `translation`, `imaging`, `ingestion`, `context` **không import lẫn nhau**; chỉ phụ thuộc `domain`.
2. **Không bao giờ** ghi đè/xóa output chính thức khi chưa có bản thay thế đã validate (staging → validate → promote).
3. Chỉ xóa cache/ảnh nguồn sau khi: output tồn tại, đọc được, metadata đã commit, output đã promote.
4. Ảnh trùng xác định bằng **SHA-256 nội dung**, không bằng tên file/URL.
5. Mỗi chapter chỉ dùng một nguồn phát hành (tập scanlation group); không trộn group. Không đồng nhất uploader với translator.
6. Translation Context **scope theo `manga_id`**; không dùng ngữ cảnh truyện này cho truyện khác. Nguồn tham chiếu VI **chỉ qua link + Website Adapter** (không TXT).
7. Quyết định dịch thuật đã được người dùng xác nhận **không được tự động thay đổi**. Suy luận = `candidate`, có bằng chứng.
8. Không gửi lại AI request ở trạng thái `unknown`; xác minh trước. Không tự động chuyển provider khi lỗi.
9. Retry phải idempotent, không tạo dữ liệu trùng.
10. Không bypass CAPTCHA, rate limit, đăng nhập hoặc cơ chế bảo vệ của MangaDex, website hay AI provider.

## 4. Nguyên tắc coding

- Type annotation đầy đủ; mypy strict cho `domain` và `application`.
- SRP, tách business logic khỏi infrastructure, interface rõ ràng, không lạm dụng abstraction.
- Xử lý lỗi tường minh, **không nuốt exception**, logging có cấu trúc (không log secret/cookie).
- Không hardcode cấu hình — dùng biến môi trường (`.env.example`).
- Thay đổi hành vi phải đi kèm test. Quyết định kiến trúc quan trọng → ADR mới trong `specs/DECISIONS/`.

## 5. Bảo mật

- Không commit `.env`, API key, cookie, browser profile, `data/`, `cache/`.
- Không ghi dữ liệu nhạy cảm vào log, HANDOFF, Issue hay PR.
- Không thực thi nội dung lấy từ truyện/website như mã lệnh. Website Adapter là code do người dùng cung cấp, chạy trong subprocess có timeout.
- Browser automation chỉ được thực hiện các hành động trong phạm vi đã thiết kế.

## 6. Quy trình Issue-driven (bắt buộc)

**1 Issue = 1 Branch = 1 HANDOFF = 1 Pull Request. Luôn chỉ có đúng 1 Issue In Progress.**

Trạng thái: `Backlog → Ready → In Progress → In Review → Done` (hiện thể hiện bằng label `status:*`). Blocker: giữ In Progress, gắn `blocked`, ghi vào HANDOFF, chờ quyết định.

**Đầu phiên:** đọc CLAUDE.md → xác định Issue In Progress (`gh issue list --label status:in-progress`) → đọc Issue → đọc `specs/handoff/ISSUE-{id}.md` → kiểm tra branch, `git status`, `git log`, diff → đối chiếu với HANDOFF → tóm tắt cho người dùng. Không khớp thì dừng và hỏi. Không có Issue In Progress thì đề xuất Issue Ready, **không tự bắt đầu**.

**Hai cổng xác nhận độc lập:** `APPROVE PLAN` (đồng ý kế hoạch; plan phải đã lưu vào Issue + HANDOFF) và `START IMPLEMENTATION` (được phép sửa code). Không gộp, không suy diễn bước hai từ bước một.

**Cuối phiên:** kiểm tra diff, chạy test liên quan, review, cập nhật HANDOFF (tiến độ, quyết định, file, commit, test, blocker, bước tiếp theo). Không tạo HANDOFF mới.

**Vấn đề ngoài phạm vi:** ghi nhận và tạo Issue mới ở Backlog; không làm song song.

Chi tiết: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## 7. Git

- Tên nhánh: `{prefix}/issue-{id}-{mo-ta-ngan}` — prefix `feat|fix|refactor|test|docs|chore|spike`; mô tả kebab-case ASCII không dấu, ≤ 40 ký tự.
- Nhánh luôn tạo từ `main` mới nhất. Không làm trực tiếp trên `main`. **Không force push, không `--no-verify`.**
- Nhánh đã push: cập nhật bằng `git merge origin/main` (không rebase). PR merge bằng **squash**. (OVR-12 — đề xuất, chờ người dùng xác nhận.)
- Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`), commit nhỏ, có thể review.
- PR dùng `Closes #id`. **Không bao giờ tự merge PR** — chỉ người dùng merge.

## 8. Test & review

- Test phân tầng (unit/integration/contract/e2e/regression/perf). Unit test không gọi dịch vụ ngoài; test không phụ thuộc kết quả AI ngẫu nhiên. Chi tiết: [docs/TESTING.md](docs/TESTING.md), CI: [docs/CI-CD.md](docs/CI-CD.md).
- **Không tuyên bố test pass khi chưa chạy.** Không tạo dữ liệu giả để che lỗi.
- Review mỗi commit: đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, bảo trì, test đủ, ranh giới module. Phân loại Critical/High/Medium/Low/Info; Critical/High phải sửa trước khi tiếp tục. Trước PR review toàn bộ diff so với `main`.

## 9. Cập nhật tài liệu

Thay đổi kiến trúc → cập nhật `docs/ARCHITECTURE.md` + ADR. Thay đổi yêu cầu → `specs/REQUIREMENTS.md`. Thay đổi phạm vi/thứ tự → `specs/ROADMAP.md` + Issue trên GitHub. Issue trên GitHub phải luôn phản ánh quyết định mới nhất.

## 10. Claude KHÔNG được tự ý

- Bắt đầu Issue mới, chuyển Issue sang In Progress, tạo branch/HANDOFF cho Issue khác.
- Merge PR, đóng hoặc xóa Issue, xóa branch, force push, bỏ qua hook.
- Phê duyệt giải pháp kiến trúc lớn, thay đổi phạm vi đã thống nhất mà không thông báo.
- Sửa code khi chưa có `START IMPLEMENTATION` (với Issue cần plan).
- Sửa cấu hình user-level (`~/.claude/settings.json`) khi chưa được phép.
- Xóa dữ liệu trong `data/`, database, hoặc output đã hoàn thành.
