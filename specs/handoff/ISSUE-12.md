# HANDOFF — ISSUE-12

## Issue information

- **Issue:** Issue #12 `[FEATURE] Async MangaDex API client with rate limiter and contract fixtures` — https://github.com/phuccngo/Manga-Translation-System/issues/12
- **Branch:** `feat/issue-12-mangadex-client` (tạo từ `main` @ `30a1df7`)
- **Labels:** feature, priority:high, size:medium, status:in-progress
- **Trạng thái:** **Plan approved — chờ `START IMPLEMENTATION`**
- **Bắt đầu:** 2026-12-28 (người dùng: "Start the plan" cho plan "MangaDex client async + rate limiter + fixtures")

## Objective

Client MangaDex async làm nền cho các tính năng ingestion (input resolve, bảng tổng hợp phát hành, chapter discovery, tải page), có rate limiter tôn trọng giới hạn MangaDex và fixtures contract ghi từ API thật.

## Scope

- **In scope:** `httpx` + `respx`; `MangaDexClient` async (`get_manga`, `get_chapter`, `iter_chapters`, `get_at_home_server`, `report_at_home`); model Pydantic; exception; rate limiter token-bucket async + retry có giới hạn; Settings/`.env.example`; script ghi fixtures; `tests/fixtures/mangadex/*.json`; xác minh các điểm mở ở ARCHITECTURE §4.1.
- **Out of scope:** input resolve, bảng tổng hợp phát hành, chapter discovery, schema DB, downloader/cache, UI. Tải ảnh thật (thao tác UI ở Issue sau) — chỉ một lần kiểm tra thủ công: tải 1 page data-saver vào thư mục tạm rồi xóa ngay.

## Acceptance Criteria

- [ ] AC-01: Client trả model có kiểu cho manga, chapter (gồm `chapter` null/thập phân, `externalUrl`, nhiều group) và at-home server; contract test trên fixtures ghi từ API thật.
- [ ] AC-02: Rate limiter không vượt tốc độ cấu hình (unit test với clock giả); 429/5xx retry có giới hạn, tôn trọng `Retry-After`; 4xx khác fail ngay với lỗi rõ.
- [ ] AC-03: Phân trang dừng ở `offset + limit ≤ 10000` và raise lỗi rõ, không cắt bớt âm thầm.
- [ ] AC-04: Mọi request gửi User-Agent cấu hình; test không gọi API thật.
- [ ] AC-05: CI xanh; diff coverage ≥ 80 %.

## Quyết định của người dùng (2026-12-28, trước khi tạo Issue)

- **Q1 — Fixtures:** được gọi API thật (read-only) để ghi fixtures và xác minh ARCHITECTURE §4.1.
- **Q2 — Client:** async.
- **Q3 — Tải ảnh/report:** tải ảnh thật là thao tác trên UI (Issue sau). Khi phát triển, nếu cần thử tải ảnh thì xóa ngay sau khi thử.
- **PR #11 (Dependabot):** người dùng tự merge (Claude không merge PR — CLAUDE.md §7) → `main` @ `30a1df7`.

## Technical design (Implementation Plan — đã duyệt 2026-12-29)

### Bước 1 — Dependency & cấu hình
- `httpx` vào `dependencies`; `respx` vào group dev. Test async dùng plugin pytest của `anyio` (đi kèm httpx), đánh dấu `@pytest.mark.anyio`, backend `asyncio`. Không thêm `pytest-asyncio`.
- `Settings`: `mangadex_api_url` (mặc định `https://api.mangadex.org`), `mangadex_report_url` (`https://api.mangadex.network/report`), `mangadex_user_agent` (mặc định chung, vd. `MangaTranslationSystem/0.1 (local, non-commercial)` — không chứa thông tin cá nhân), `mangadex_timeout_seconds`, `mangadex_rate_per_second` (5), `mangadex_at_home_per_minute` (40), `mangadex_max_retries` (3). Cập nhật `.env.example`.
- Giữ `ingestion` không import `config` trực tiếp nếu không cần: client nhận một dataclass `MangaDexClientConfig`; `application` (sau này) dựng từ `Settings`. Ghi quyết định vào Decisions.

### Bước 2 — Rate limiter (`ingestion/mangadex/rate_limit.py`)
- `TokenBucket(rate, capacity, clock, sleep)` async, `asyncio.Lock`; `acquire()` chờ đủ token. Clock/sleep truyền vào để unit test không ngủ thật.
- Hai bucket: API chung (5 req/s) và at-home (40 req/phút). `report_at_home` không qua bucket at-home (khác host).
- Header `X-RateLimit-Remaining`/`X-RateLimit-Retry-After`: khi remaining = 0, bucket chờ tới thời điểm retry-after trước request kế tiếp.

### Bước 3 — HTTP core + retry (`ingestion/mangadex/client.py`)
- `MangaDexClient` là async context manager bọc `httpx.AsyncClient` (base_url, timeout, header `User-Agent`); có thể truyền `transport` để test.
- `_request()`: acquire bucket → gửi → 2xx trả JSON; 404 → `MangaDexNotFoundError`; 429/5xx/timeout/lỗi kết nối → retry tối đa `max_retries` với backoff mũ (cap) hoặc `Retry-After`/`X-RateLimit-Retry-After` nếu có; hết lượt → `MangaDexRateLimitedError`/`MangaDexApiError`; 4xx khác → `MangaDexApiError` ngay (kèm status + `errors[].detail` của MangaDex). Response `result: "error"` → `MangaDexApiError`.
- Log có cấu trúc (`logging`, `extra`): method, path, status, attempt, thời gian chờ. Không log header hay body đầy đủ.

### Bước 4 — Endpoint + model (`ingestion/mangadex/models.py`)
- `get_manga(manga_id)` → `Manga` (id, title theo ngôn ngữ, status, `lastChapter`, `availableTranslatedLanguages`, `latestUploadedChapter`).
- `get_chapter(chapter_id)` → `Chapter` (id, `chapter: str | None`, `volume`, `title`, `translatedLanguage`, `version`, `pages`, `externalUrl`, `publishAt`, `readableAt`, `updatedAt`, `groups: list[ScanlationGroup]`, `uploader: User | None`, `manga_id`). Dùng `includes[]=scanlation_group,user`.
- `iter_chapters(manga_id, languages, ...)` async iterator, `limit=100`, `order[chapter]=desc` + `order[createdAt]`, `includeFuturePublishAt=0`, `includeExternalUrl=1`; trước mỗi trang kiểm `offset + limit ≤ 10000`, vượt → `MangaDexPaginationLimitError` (kèm `total` để Issue sau chia nhỏ truy vấn).
- `get_at_home_server(chapter_id)` → `AtHomeServer` (`baseUrl`, `hash`, `data`, `dataSaver`) + hàm dựng URL page.
- `report_at_home(url, success, cached, bytes, duration_ms)` → POST tới report URL. Chỉ báo cho `baseUrl` không phải `*.mangadex.org` (theo tài liệu MangaDex; xác minh khi ghi fixtures).
- Model Pydantic v2 `extra="ignore"`, frozen; parse relationships thành field rõ ràng. Model là DTO của adapter trong `ingestion`, chưa đưa vào `domain` (Issue bảng tổng hợp sẽ quyết định entity domain).
- ID kiểm UUID (`uuid.UUID`).

### Bước 5 — Ghi fixtures từ API thật (Q1)
- `scripts/record_mangadex_fixtures.py` (dùng chính `MangaDexClient`/httpx, read-only, ≤ 1 req/s, ~10–15 request, User-Agent chung). Chọn manga công khai có: chapter `externalUrl` (licensed), chapter thập phân/null, chapter nhiều group, > 1 trang kết quả.
- Lưu JSON thô vào `tests/fixtures/mangadex/` (manga, chapter list trang 1–2, chapter đơn, chapter externalUrl, at-home, 404). Thay `username` uploader bằng `uploader-redacted`; không lưu ảnh. Ghi ngày ghi và nguồn trong `tests/fixtures/mangadex/README.md`.
- Xác minh và ghi vào ARCHITECTURE §4.1: giới hạn 10000 (gọi `offset=9990&limit=20` → mong đợi 400), header rate limit trên `/chapter` và at-home, yêu cầu User-Agent, report at-home.
- Kiểm thủ công Q3: tải 1 page `dataSaver` vào scratchpad, gửi report, tính SHA-256, **xóa file ngay**; ghi vào HANDOFF (không commit ảnh).

### Bước 6 — Tài liệu
- `docs/ARCHITECTURE.md` §4.1 (kết quả xác minh), §3 (client async); `docs/TESTING.md` (anyio/respx, fixtures); `.env.example`. ADR không cần (ADR-0001 đã chọn httpx/async không bị ràng buộc) — sẽ xác nhận khi đọc ADR-0001.

### Commit dự kiến (`Refs #12`)
1. `docs: add ISSUE-12 handoff with implementation plan` (+ Completion Summary Issue #9)
2. `chore: add httpx and respx`
3. `feat: add async token-bucket rate limiter`
4. `feat: add async MangaDex client with bounded retry`
5. `feat: add MangaDex response models and endpoints`
6. `test: record MangaDex contract fixtures`
7. `docs: document MangaDex client and verified API limits`
8. `docs: finalize ISSUE-12 handoff`

## Test strategy

- TC-01 (unit): token bucket — burst ≤ capacity, tốc độ trung bình ≤ rate, chờ theo `X-RateLimit-Retry-After` (clock giả).
- TC-02 (unit): parse model — `chapter` null/"10.5", `externalUrl`, nhiều group, thiếu uploader.
- TC-03 (contract): parse toàn bộ fixtures ghi từ API thật.
- TC-04 (integration, respx): 429 + `Retry-After` rồi 200 → thành công, đúng số lần, đúng thời gian chờ; 429 liên tục → `MangaDexRateLimitedError` sau `max_retries`.
- TC-05 (integration, respx): 500/timeout → retry; 400/403 → fail ngay; 404 → `MangaDexNotFoundError`; `result: error` → `MangaDexApiError`.
- TC-06 (integration, respx): phân trang nhiều trang đúng thứ tự, dừng đúng ở `total`; `total` > 10000 → `MangaDexPaginationLimitError`.
- TC-07 (integration, respx): User-Agent có trong mọi request; report gửi đúng body; respx `assert_all_mocked` → không request thật.
- TC-08 (manual, live): script ghi fixtures chạy thành công; kiểm tải 1 page + report + xóa file.
- TC-09: ruff, mypy, lint-imports, toàn bộ pytest, CI trên PR (diff-cover ≥ 80 %).

## Decisions

- (điền khi triển khai)

## Progress

- [x] Tạo Issue #12, nhánh, HANDOFF; gỡ `status:in-review` khỏi Issue #9 (đã đóng); ghi Completion Summary Issue #9 (PR #10, `64d11e2`).
- [x] `APPROVE PLAN` (2026-12-29).
- [ ] Chờ `START IMPLEMENTATION`.

## Files changed

- Mới: `specs/handoff/ISSUE-12.md`. Sửa: `specs/handoff/ISSUE-9.md` (Completion Summary, OVR-13).

## Commits

- (điền khi commit)

## Tests & results

- (chưa chạy)

## Open issues

- Không.

## Blockers & risks

- API MangaDex có thể thay đổi so với PoC (ASM-01) → fixtures ghi lại ngày ghi; contract test phát hiện khác biệt.
- Gọi API thật trong lúc ghi fixtures: giới hạn số request và nhịp ≤ 1 req/s (NFR-04).

## Next step

Chờ người dùng gửi `START IMPLEMENTATION`, rồi làm Bước 1 (dependency & cấu hình).
