# Roadmap

Mỗi dòng "Issue" ≈ một GitHub Issue. Chỉ **một Issue In Progress** tại một thời điểm; thứ tự theo phụ thuộc. Issue chỉ được tạo/đưa vào Ready khi tới lượt hoặc khi người dùng yêu cầu.

**MVP** = một chapter tiếng Anh từ MangaDex → ảnh tiếng Việt đọc được offline trong web UI (sau P6).

---

## P0 — Foundation

- **Mục tiêu:** tài liệu nền tảng, scaffold, quy trình chất lượng.
- **Issues:** #1 docs: Discovery & foundation documents · chore: project scaffold (uv, Python 3.12, layout `src/`, ruff/mypy/pytest, `.githooks`, kết nối PostgreSQL + Alembic baseline, import-linter contracts) · chore: CI quality gates + reports.
- **Deliverables:** docs/, specs/, CLAUDE.md; `pyproject.toml`; hooks; `ci.yml`, `security.yml`.
- **Phụ thuộc:** —
- **Rủi ro:** wheel của thư viện trên Windows/Python 3.12; cấu hình Postgres local.
- **AC:** `uv run pytest` chạy được (smoke test); hooks chặn push khi test fail; CI chạy trên PR và báo Job Summary.
- **Test:** smoke test, test hook (exit code), test kết nối DB.

## P1 — MangaDex Ingestion

- **Mục tiêu:** từ URL tới ảnh nguồn đã tải và metadata đầy đủ.
- **Issues:** MangaDex client + rate limiter + fixtures · Input resolve (manga URL / chapter URL) · Bảng tổng hợp phát hành · Chapter discovery & xác nhận · Page download + SHA-256 dedup + cache · Chapter version diff.
- **Deliverables:** module `ingestion`, `storage` (blob/cache), schema manga/chapter/group/page/blob, CLI tạm để kiểm tra.
- **Phụ thuộc:** P0.
- **Rủi ro:** thay đổi API, rate limit, truyện rất nhiều chapter (ASM-01, ASM-02).
- **AC:** bảng tổng hợp đúng với fixtures (khoảng chapter, loại `vi`, bản `externalUrl` không chọn được); tải lại không tạo blob trùng; resume sau gián đoạn.
- **Test:** unit (parser, gộp khoảng), contract (fixtures), integration (DB + filesystem, HTTP mock).

## P2 — Pipeline Core

- **Mục tiêu:** job engine có resume, retry, rerun, staging/promote, cleanup.
- **Issues:** Job/stage_run engine · Staging/promote + cleanup policy.
- **Phụ thuộc:** P1.
- **Rủi ro:** race condition giữa worker; xóa nhầm dữ liệu.
- **AC:** crash giữa stage → resume đúng; retry không trùng dữ liệu; output cũ an toàn khi lần xử lý mới lỗi.
- **Test:** integration với Postgres (SKIP LOCKED), fault injection.

## P3 — OCR

- **Mục tiêu:** text region EN với bbox, confidence, thứ tự đọc.
- **Issues:** Spike + text detection · OCR EN + region validation · Evaluation dataset OCR.
- **Phụ thuộc:** P2.
- **Rủi ro:** độ chính xác/tốc độ CPU (ASM-03); tải model.
- **AC:** chạy được trên ảnh mẫu; metrics CER/recall báo cáo được; region confidence thấp được đánh dấu.
- **Test:** unit (sắp xếp thứ tự đọc), eval set (Warning gate).

## P4 — Translation (MVP)

- **Mục tiêu:** dịch Case B với context cơ bản.
- **Issues:** Provider interface + Manual + Fake + validator · Spike + OllamaProvider (đo tốc độ/chất lượng, chọn model mặc định) · Context KB v1 (nhập/xác nhận thủ công: nhân vật, alias, xưng hô, thuật ngữ, phong cách; retrieval; scope theo manga) · Spike: ChatGPT browser feasibility · ChatGPT browser provider (chỉ khi spike đạt).
- **Phụ thuộc:** P3.
- **Rủi ro:** Ollama chậm trên CPU (ASM-04); ChatGPT DOM/ToS (ASM-05).
- **AC:** batch dịch trả JSON đủ region; validator bắt thiếu/thừa; trạng thái `unknown` không gửi lại; context pack chỉ chứa mục liên quan.
- **Test:** unit validator, contract provider với FakeProvider/respx, trang HTML giả lập cho browser.

## P5 — Imaging

- **Mục tiêu:** xóa chữ và typeset tiếng Việt.
- **Issues:** Mask + clean/inpaint · Typesetting VI · Output validation.
- **Phụ thuộc:** P3 (song song logic với P4 nhưng vẫn tuần tự theo quy tắc 1 Issue).
- **Rủi ro:** LaMa chậm (ASM-06); bubble phức tạp; font có dấu tiếng Việt.
- **AC:** text không tràn bubble trên bộ mẫu; SSIM với golden trong ngưỡng; ca khó được đánh dấu.
- **Test:** golden images, unit text fitting.

## P6 — Web UI (đạt MVP)

- **Mục tiêu:** dùng được end-to-end qua trình duyệt local.
- **Issues:** Ingest wizard + bảng tổng hợp · Job monitor · Review editor (region, bản dịch) · Reader offline + export.
- **Phụ thuộc:** P2–P5.
- **AC:** một chapter EN → VI từ URL tới reader offline; export chapter.
- **Test:** e2e với FakeProvider; Playwright smoke test UI.

## P7 — Reference (link-only)

- **Mục tiêu:** dùng bản dịch tiếng Việt của cùng bộ truyện qua link.
- **Issues:** Website adapter framework + contract tests + hướng dẫn viết adapter · Reference OCR (ảnh VI) · Reference mapping (Case A) · Context candidate extraction có bằng chứng.
- **Phụ thuộc:** P4.
- **Rủi ro:** mapping thấp (ASM-07); website thay đổi; code adapter do người dùng viết.
- **AC:** adapter sai contract bị từ chối với lỗi rõ ràng; Case A không gọi AI; candidate không ghi đè mục đã xác nhận.
- **Test:** contract test chung, adapter mẫu với HTML tĩnh.

## P8 — Hardening

- Perf baselines và tối ưu, hỗ trợ JP/KR, quản lý cache nâng cao, dashboard xu hướng CI.

## Ngoài roadmap hiện tại

Long-strip/webtoon, truyện có sẵn `vi` trên MangaDex, nguồn TXT, deployment.
