# HANDOFF — ISSUE-14

## Issue information

- **Issue:** Issue #14 `[FEATURE] Resolve MangaDex manga and chapter URLs` — https://github.com/phuccngo/Manga-Translation-System/issues/14
- **Branch:** `feat/issue-14-input-resolve` (tạo từ `main` @ `683ab30`)
- **Labels:** feature, priority:high, size:medium, status:in-progress (→ `status:in-review` khi mở PR)
- **Trạng thái:** **Completed — chờ merge** (HANDOFF finalize trước khi mở PR, OVR-13)
- **Bắt đầu:** 2026-12-29 (người dùng: "Hãy triển khai bước tiếp theo cho tôi"; plan do subagent nghiên cứu)

## Objective

Nhận URL MangaDex người dùng nhập: phân biệt manga URL / chapter URL, kiểm tra manga tồn tại (FR-ING-01); với chapter, lấy manga, ngôn ngữ và tập group từ metadata để người dùng xác nhận (FR-ING-05). Thiếu gì báo rõ, không suy đoán.

## Scope

- **In scope:** parser URL (`ingestion/mangadex/urls.py`); domain `ReleaseSource`; use case `resolve_input` trong `application` + factory `MangaDexClientConfig` từ `Settings`; `Chapter.translated_language` cho phép thiếu; fixture chapter không group; CLI tạm `python -m manga_translation.cli resolve <url> [--json]`; tài liệu.
- **Out of scope:** schema DB, bảng tổng hợp phát hành, tìm chapter cùng nguồn (FR-ING-06/07), UI, tải page; UUID trơn và URL `api.mangadex.org` làm input.

## Acceptance Criteria

- [x] AC-01: Parser chấp nhận/từ chối đúng các dạng URL đã liệt kê, trả loại + UUID; input sai có lý do cụ thể.
- [x] AC-02: Manga URL → id, tiêu đề, trạng thái, `last_chapter`, ngôn ngữ có sẵn; manga không tồn tại → lỗi "không tìm thấy" rõ.
- [x] AC-03: Chapter URL → manga, ngôn ngữ, `ReleaseSource` (id + tên group), thông tin chapter; uploader không bao giờ nằm trong tập group (invariant 5).
- [x] AC-04: Thiếu manga hoặc ngôn ngữ → lỗi nêu đúng trường thiếu; chapter không group → resolve được, cờ `NO_GROUP`, không suy đoán.
- [x] AC-05: Chapter external/unavailable → không tải được (cờ); `readableAt` tương lai → `NOT_YET_READABLE`; chapter `vi` → lỗi (OVR-03).
- [x] AC-06: CLI chạy được với exit code đã tài liệu hóa; CI xanh, diff coverage ≥ 80 %, test không gọi API thật (local: mọi gate PASS, diff-cover 99 %; CI kiểm trên PR).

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

- **`START IMPLEMENTATION`** nhận 2026-12-29.
- **Lỗi MangaDex khác "not found"** truyền nguyên; `application` đặt alias `SourceError = MangaDexError` để CLI bắt mà không import `ingestion`.
- **CLI** nhận `reader_factory` (inject cho test) và tự dựng client từ `Settings` khi không truyền; `Settings` lỗi (thiếu `DATABASE_URL`) → exit 1 "invalid configuration". Dùng `print` ra stdout/stderr (công cụ tạm, không phải log).
- **Contract import-linter mới cho CLI** với `allow_indirect_imports = true`: cấm import trực tiếp module nghiệp vụ, cho phép đi qua `application`. Đã kiểm bằng probe tạm: import trực tiếp `ingestion` từ CLI → BROKEN.
- **`ResolvedManga.has_vietnamese`** (thông tin, không phải lỗi) cho manga đã có bản `vi` (OVR-03); chỉ **chapter** `vi` bị từ chối (Q2).
- **`downloadable`** = `pages > 0` và không `EXTERNAL`/`UNAVAILABLE`; `NOT_YET_READABLE` và `NO_GROUP` không chặn tải (quyết định ở Issue discovery/download).
- **Factory config** đặt ở `application/ingest/mangadex.py` (`mangadex_client_config`, `create_mangadex_client`).
- **Script ghi fixtures** thêm `--only NAME` để ghi một file mà không làm mới các fixture khác (tránh đổi dữ liệu mà test đang dựa vào).
- Tiêu đề chapter rỗng (`""`) → None.

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #12 (đã đóng); ghi Completion Summary Issue #12 (PR #13, `683ab30`).
- [x] Tạo Issue #14, nhánh, HANDOFF; `APPROVE PLAN`, `START IMPLEMENTATION` (2026-12-29).
- [x] Bước 1–7 (parser, domain, ingestion, application, fixture, CLI, tài liệu).
- [x] Kiểm live CLI; self-review toàn diff; HANDOFF finalize.

## Files changed

- Mới: `src/manga_translation/ingestion/mangadex/urls.py`; `src/manga_translation/domain/release.py`; `src/manga_translation/application/ingest/{__init__,mangadex,resolve}.py`; `src/manga_translation/cli.py`; `tests/fixtures/mangadex/chapter_no_group.json`; `tests/unit/test_{mangadex_urls,release_source,resolve_input,cli}.py`; `tests/integration/test_resolve_input_http.py`.
- Sửa: `src/manga_translation/ingestion/mangadex/models.py` (`translated_language` Optional); `scripts/record_mangadex_fixtures.py` (`--only`, chapter không group); `pyproject.toml` (contract CLI); `tests/unit/test_mangadex_models.py`; `tests/contract/test_mangadex_fixtures.py`; `tests/fixtures/mangadex/README.md`; `docs/ARCHITECTURE.md` (§3, §4.3); `specs/handoff/ISSUE-12.md` (Completion Summary).

## Commits

| Commit | Nội dung |
|---|---|
| `888112f` | docs: add ISSUE-14 handoff with implementation plan (+ Completion Summary Issue #12, `APPROVE PLAN`) |
| `8468314` | feat: parse MangaDex manga and chapter URLs |
| `8c61074` | feat: add release source domain type |
| `aa71599` | feat: resolve manga and chapter input |
| `69e50fc` | test: record groupless chapter fixture |
| `4b4dc96` | feat: add temporary CLI to resolve MangaDex input |
| `b8cf485` | docs: document input resolve |
| `52cb54f` | test: cover the client factory and the CLI default reader |
| (commit này) | docs: finalize ISSUE-14 handoff |

## Tests & results

| TC | Lệnh / cách chạy | Kết quả |
|---|---|---|
| TC-01 | `pytest tests/unit/test_mangadex_urls.py` | PASS (42: 15 chấp nhận, 25 từ chối, 2 khác) |
| TC-02 | `pytest tests/unit/test_release_source.py` | PASS (5) |
| TC-03 | `pytest tests/unit/test_resolve_input.py` (reader giả từ fixtures) | PASS (23) |
| TC-04 | `pytest -m contract` | PASS (10) — gồm `chapter_no_group.json` (1 request live read-only, `--only`) |
| TC-05 | `pytest tests/integration/test_resolve_input_http.py` (respx, client thật) | PASS (2) |
| TC-06 | `pytest tests/unit/test_cli.py` | PASS (16) |
| TC-07 | Live: CLI với manga URL, chapter URL 2 group (`fr`), chapter external `--json`, URL ID legacy | PASS — exit 0/0/0/2, nội dung đúng (manga có bản `vi` → ghi chú; external → `downloadable: false`, cờ `external`) |
| TC-08 | `ruff format --check`, `ruff check`, `mypy` (54 file), `lint-imports` (5 contract) | PASS |
| TC-08 | `pytest -m "not perf and not e2e" --cov` | PASS — 254 test (192 unit, 10 contract, 52 integration), coverage 99.36 % |
| TC-08 | `diff-cover --compare-branch=origin/main --fail-under=80` | PASS — 99 % (thiếu dòng `if __name__ == "__main__"` của CLI) |
| TC-08 | `gitleaks git --log-opts=origin/main..HEAD` | PASS — no leaks |
| TC-08 | bandit, semgrep `p/python`, pip-audit (như CI) | PASS — 0 High/Medium (3 Low có sẵn từ Issue #9 ở `branch_policy.py`), 0 finding, 0 vulnerability |
| TC-08 | CI trên PR | Kiểm sau khi mở PR |

Không có `NOT RUN`.

## Self-review

- **Medium (ngoài phạm vi → Issue #15, Backlog):** contract "web only goes through application" là `forbidden` không có `allow_indirect_imports` → khi `web` import `application` (vốn import `ingestion`) contract sẽ BROKEN. Đã chứng minh bằng probe tạm (đã xóa). Không sửa ở đây (OVR-14).
- **Low (chấp nhận):** parser không nhận URL dạng `//mangadex.org/...` (thiếu scheme nhưng có `//`) → lỗi HOST; người dùng dán URL đầy đủ là đủ.
- **Low (chấp nhận):** CLI in tên uploader lấy live ra terminal (thông tin công khai trên MangaDex, chỉ hiển thị local); HANDOFF/fixtures không ghi tên uploader thật.
- **Info:** chapter resolve tốn 2 request (chapter + manga), qua rate limiter của client.
- Bảo mật: parser từ chối userinfo/port/host lạ (không cho dẫn tới host khác); không log secret; không thêm dependency.
- Ranh giới module: `domain` không import gì; `ingestion` chỉ import chính nó; `application` dùng `ingestion` + `domain` + `config`; CLI chỉ đi qua `application` (contract mới). `lint-imports` 5 contract kept.

## Open issues

- Issue #15 (Backlog): cho phép import gián tiếp trong contract của `web` — làm sau khi Issue #14 merge.
- Endpoint report MangaDex@Home trả 522 (Issue #12) — kiểm lại ở Issue tải page.

## Blockers & risks

- Không có blocker.
- Dạng URL web MangaDex có thể đổi → test bảng sẽ báo.

## Remaining work

Không còn (trong phạm vi Issue #14). Người dùng review và merge PR.

## Next step

Người dùng review PR, merge bằng **squash** (OVR-12). Sau merge: ghi PR/merge commit vào Completion Summary ở Issue kế tiếp (OVR-13); đề xuất Issue tiếp theo (Issue #15 Backlog hoặc P1 "Bảng tổng hợp phát hành").

## Definition of Done

Theo Issue #14: mọi AC đạt; test đã chạy (bảng trên, không `NOT RUN`); CI chạy xanh trên PR (kiểm sau khi mở PR); self-review xong; tài liệu + HANDOFF cập nhật; PR `Closes #14`. Merge do người dùng.

## Completion Summary

- **Pull Request:** (mở sau commit này, `Closes #14`).
- **Merge commit:** (điền ở Issue kế tiếp, theo OVR-13)
- **Test results:** TC-01…TC-08 PASS; 254 test, coverage 99.36 %, diff-cover 99 %; không có `NOT RUN`.
- **Acceptance Criteria:** AC-01…AC-06 đạt (AC-06 xác nhận trên CI của PR).
- **Vấn đề còn tồn tại:** Issue #15 (contract web, Backlog); endpoint report 522 (phía MangaDex).
- **Trạng thái cuối cùng:** Completed — chờ người dùng merge.
