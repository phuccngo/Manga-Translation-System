# HANDOFF — ISSUE-14

## Issue information

- **Issue:** Issue #14 `[FEATURE] Resolve MangaDex manga and chapter URLs` — https://github.com/phuccngo/Manga-Translation-System/issues/14
- **Branch:** `feat/issue-14-input-resolve` (tạo từ `main` @ `683ab30`)
- **Labels:** feature, priority:high, size:medium, status:in-progress
- **Trạng thái:** **Plan approved — chờ `START IMPLEMENTATION`**
- **Bắt đầu:** 2026-12-29 (người dùng: "Hãy triển khai bước tiếp theo cho tôi"; plan do subagent nghiên cứu)

## Objective

Nhận URL MangaDex người dùng nhập: phân biệt manga URL / chapter URL, kiểm tra manga tồn tại (FR-ING-01); với chapter, lấy manga, ngôn ngữ và tập group từ metadata để người dùng xác nhận (FR-ING-05). Thiếu gì báo rõ, không suy đoán.

## Scope

- **In scope:** parser URL (`ingestion/mangadex/urls.py`); domain `ReleaseSource`; use case `resolve_input` trong `application` + factory `MangaDexClientConfig` từ `Settings`; `Chapter.translated_language` cho phép thiếu; fixture chapter không group; CLI tạm `python -m manga_translation.cli resolve <url> [--json]`; tài liệu.
- **Out of scope:** schema DB, bảng tổng hợp phát hành, tìm chapter cùng nguồn (FR-ING-06/07), UI, tải page; UUID trơn và URL `api.mangadex.org` làm input.

## Acceptance Criteria

- [ ] AC-01: Parser chấp nhận/từ chối đúng các dạng URL đã liệt kê, trả loại + UUID; input sai có lý do cụ thể.
- [ ] AC-02: Manga URL → id, tiêu đề, trạng thái, `last_chapter`, ngôn ngữ có sẵn; manga không tồn tại → lỗi "không tìm thấy" rõ.
- [ ] AC-03: Chapter URL → manga, ngôn ngữ, `ReleaseSource` (id + tên group), thông tin chapter; uploader không bao giờ nằm trong tập group (invariant 5).
- [ ] AC-04: Thiếu manga hoặc ngôn ngữ → lỗi nêu đúng trường thiếu; chapter không group → resolve được, cờ `NO_GROUP`, không suy đoán.
- [ ] AC-05: Chapter external/unavailable → không tải được (cờ); `readableAt` tương lai → `NOT_YET_READABLE`; chapter `vi` → lỗi (OVR-03).
- [ ] AC-06: CLI chạy được với exit code đã tài liệu hóa; CI xanh, diff coverage ≥ 80 %, test không gọi API thật.

## Quyết định của người dùng

- **2026-12-29 — `APPROVE PLAN`** cho plan trong sidebar (nội dung bên dưới); Issue và HANDOFF được tạo ngay sau đó với đúng nội dung này.
- **Q1 — CLI tạm:** có, bản tối giản (phương án đề xuất, người dùng không sửa).
- **Q2 — chapter `vi`:** báo lỗi (OVR-03); external / chưa phát hành vẫn trả kết quả kèm cờ (OVR-09).
- **Q3 — input:** chỉ URL web `mangadex.org` / `www.mangadex.org`; không nhận UUID trơn hay `api.mangadex.org` (UUID trơn không cho biết manga hay chapter).

## Technical design (Implementation Plan — đã duyệt 2026-12-29)

### Bước 1 — Parser URL (`ingestion/mangadex/urls.py`, thuần, không I/O)
- `parse_mangadex_url(text) -> MangaDexUrl(kind: "manga" | "chapter", id: UUID)`; lỗi `MangaDexUrlError(reason)` (lớp con `MangaDexError`).
- Chấp nhận: `https://mangadex.org/title/{uuid}`, `/title/{uuid}/{slug}`, `/chapter/{uuid}`, `/chapter/{uuid}/{page}`; `http`, `www.`, thiếu scheme, `/` cuối, query/fragment, chữ hoa (chuẩn hóa), khoảng trắng hai đầu.
- Từ chối (lý do riêng): host khác (`api.`, `canary.`, `mangadex.dev`, `mangadex.org.evil.com`, `notmangadex.org`); scheme khác http(s); userinfo/port; ID legacy dạng số; loại trang khác (`/group/`, `/author/`, `/list/`, `/manga/`); UUID sai; chuỗi rỗng; > 2048 ký tự; UUID trơn.

### Bước 2 — Domain `ReleaseSource` (`domain/release.py`, mypy strict)
- `ReleaseSource(manga_id: UUID, language: str, group_ids: frozenset[UUID])`, frozen; `is_groupless`. Khái niệm "nguồn phát hành = tập group" (OVR-10) dùng lại ở discovery/summary/schema.

### Bước 3 — Ingestion
- `Chapter.translated_language: str | None` (chuỗi rỗng → None) để application báo đúng "thiếu ngôn ngữ". Chưa có code nào dùng trường này.

### Bước 4 — Application (`application/ingest/resolve.py`)
- Protocol `MangaDexReader` (`get_manga`, `get_chapter`) — `MangaDexClient` thỏa sẵn; test dùng fake.
- `async resolve_input(url, reader, *, now) -> ResolvedManga | ResolvedChapter`; DTO thuộc application (web/CLI không phụ thuộc DTO ingestion).
- `ResolvedChapter`: chapter id, number (có thể null), volume, title, version, pages, readable_at, `manga: ResolvedManga`, language, `source: ReleaseSource`, groups (id, tên), `uploader_name` (chỉ hiển thị), `downloadable`, `external_url`, `flags`.
- Cờ: `NO_GROUP`, `EXTERNAL`, `UNAVAILABLE`, `NOT_YET_READABLE` — không làm resolve thất bại.
- Lỗi (`InputResolveError`): `InvalidInputUrl`, `MangaNotFound`, `ChapterNotFound`, `IncompleteChapterMetadata(missing)`, `UnsupportedLanguage`, `MangaMismatch`. Lỗi API/mạng khác truyền nguyên (không nuốt).
- Factory `mangadex_client_config(settings) -> MangaDexClientConfig` (`mangadex_api_base` → `api_url`, …).

### Bước 5 — Fixture chapter không group
- Thêm `GET /chapter/af9a4326-9934-41bb-b666-fd5d8784fe4b` (chapter 1 `en`, không group) vào `scripts/record_mangadex_fixtures.py`, ghi `chapter_no_group.json` (1 request read-only), contract test.

### Bước 6 — CLI tạm (`src/manga_translation/cli.py`)
- `uv run python -m manga_translation.cli resolve <url> [--json]`; argparse + `asyncio.run`, không thêm dependency; chỉ gọi `application`.
- Exit code: 0 thành công (cờ in thành cảnh báo), 1 lỗi API/mạng, 2 URL không hợp lệ, 3 không tìm thấy, 4 metadata thiếu / ngôn ngữ không hỗ trợ.
- Contract import-linter: `manga_translation.cli` chỉ đi qua `application` (không import trực tiếp module nghiệp vụ trừ factory đặt trong application).

### Bước 7 — Tài liệu
- `docs/ARCHITECTURE.md` §3, §4.3; `docs/TESTING.md` nếu cần; README fixtures.

### Commit dự kiến (`Refs #14`)
1. `docs: add ISSUE-14 handoff with implementation plan` (+ Completion Summary Issue #12, ghi `APPROVE PLAN`)
2. `feat: parse MangaDex manga and chapter URLs`
3. `feat: add release source domain type`
4. `feat: resolve manga and chapter input`
5. `test: record groupless chapter fixture`
6. `feat: add temporary CLI to resolve MangaDex input`
7. `docs: document input resolve`
8. `docs: finalize ISSUE-14 handoff`

## Test strategy

- TC-01 (unit): bảng ~25 URL chấp nhận/từ chối, lý do lỗi.
- TC-02 (unit): `ReleaseSource` — bằng nhau không phụ thuộc thứ tự group, groupless.
- TC-03 (unit, reader giả từ fixtures): manga OK / 404; chapter nhiều group; không group (uploader không vào tập group); external; unavailable; `readable_at` tương lai (clock truyền vào); thiếu manga; thiếu ngôn ngữ; `vi`; manga id không khớp; chapter 404; lỗi API truyền nguyên.
- TC-04 (contract): `chapter_no_group.json`.
- TC-05 (integration, respx, client thật): chapter → manga (2 request, User-Agent), 404.
- TC-06 (unit): CLI `main(argv)` — exit code, output text/JSON.
- TC-07 (manual, live): CLI với 1 manga URL và 1 chapter URL thật.
- TC-08: ruff, mypy, lint-imports, pytest --cov, diff-cover ≥ 80 %, gitleaks, bandit, semgrep, pip-audit; CI trên PR.

## Decisions

- (điền khi triển khai)

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #12 (đã đóng); ghi Completion Summary Issue #12 (PR #13, `683ab30`).
- [x] Tạo Issue #14, nhánh, HANDOFF; `APPROVE PLAN` (2026-12-29).
- [ ] Chờ `START IMPLEMENTATION`.

## Files changed

- Mới: `specs/handoff/ISSUE-14.md`. Sửa: `specs/handoff/ISSUE-12.md` (Completion Summary, OVR-13).

## Commits

- (điền khi commit)

## Tests & results

- (chưa chạy)

## Open issues

- Endpoint report MangaDex@Home trả 522 (Issue #12) — không liên quan Issue này; kiểm lại ở Issue tải page.

## Blockers & risks

- Dạng URL web MangaDex có thể đổi → parser khóa bằng test bảng.
- Đổi `translated_language` sang Optional: kiểm toàn bộ nơi dùng.

## Next step

Chờ người dùng gửi `START IMPLEMENTATION`, rồi làm Bước 1 (parser URL).
