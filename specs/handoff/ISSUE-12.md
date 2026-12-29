# HANDOFF — ISSUE-12

## Issue information

- **Issue:** Issue #12 `[FEATURE] Async MangaDex API client with rate limiter and contract fixtures` — https://github.com/phuccngo/Manga-Translation-System/issues/12
- **Branch:** `feat/issue-12-mangadex-client` (tạo từ `main` @ `30a1df7`)
- **Labels:** feature, priority:high, size:medium, status:in-progress (→ `status:in-review` khi mở PR)
- **Trạng thái:** **Done** — PR #13 merged (squash) @ `683ab30` (2026-12-29; Completion Summary ghi trong Issue #14 theo OVR-13)
- **Bắt đầu:** 2026-12-28 (người dùng: "Start the plan" cho plan "MangaDex client async + rate limiter + fixtures")

## Objective

Client MangaDex async làm nền cho các tính năng ingestion (input resolve, bảng tổng hợp phát hành, chapter discovery, tải page), có rate limiter tôn trọng giới hạn MangaDex và fixtures contract ghi từ API thật.

## Scope

- **In scope:** `httpx` + `respx`; `MangaDexClient` async (`get_manga`, `get_chapter`, `iter_chapters`, `get_at_home_server`, `report_at_home`); model Pydantic; exception; rate limiter token-bucket async + retry có giới hạn; Settings/`.env.example`; script ghi fixtures; `tests/fixtures/mangadex/*.json`; xác minh các điểm mở ở ARCHITECTURE §4.1.
- **Out of scope:** input resolve, bảng tổng hợp phát hành, chapter discovery, schema DB, downloader/cache, UI. Tải ảnh thật (thao tác UI ở Issue sau) — chỉ một lần kiểm tra thủ công: tải 1 page data-saver vào thư mục tạm rồi xóa ngay.

## Acceptance Criteria

- [x] AC-01: Client trả model có kiểu cho manga, chapter (gồm `chapter` null/thập phân, `externalUrl`, nhiều group) và at-home server; contract test trên fixtures ghi từ API thật.
- [x] AC-02: Rate limiter không vượt tốc độ cấu hình (unit test với clock giả); 429/5xx retry có giới hạn, tôn trọng `Retry-After`; 4xx khác fail ngay với lỗi rõ.
- [x] AC-03: Phân trang dừng ở `offset + limit ≤ 10000` và raise lỗi rõ, không cắt bớt âm thầm.
- [x] AC-04: Mọi request gửi User-Agent cấu hình; test không gọi API thật.
- [x] AC-05: CI xanh; diff coverage ≥ 80 % (local: mọi gate PASS, diff-cover 99 %; CI kiểm trên PR).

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

- **Client nhận `MangaDexClientConfig`** (dataclass trong `ingestion`), không đọc `Settings`; `Settings` có các trường `mangadex_*` cùng giá trị mặc định (unit test so khớp). Việc dựng config từ `Settings` để cho `application` (Issue sau).
- **Không gửi `includeExternalUrl`** (lệch plan đã duyệt, Bước 4): API thật cho thấy `1` = *chỉ* chapter external, `0` = loại chúng; bỏ tham số = cả hai. Giữ theo plan thì client âm thầm chỉ lấy chapter licensed. Thêm `contentRating[]` đủ 4 mức (mặc định API ẩn `pornographic`).
- **Bucket capacity 1** (không burst) cho cả API chung (5/s) và at-home (40/phút); at-home đi qua **cả hai** bucket (cùng host `api.mangadex.org`). Burst = capacity sẽ cho phép ~80 request at-home trong phút đầu.
- **`TokenBucket.pause()`** không refill trong thời gian dừng; dung sai float `1e-9` (thiếu nó, vòng chờ treo vô hạn — phát hiện khi chạy test).
- **Chờ khi retry:** `X-RateLimit-Retry-After` (UNIX timestamp, ưu tiên) → `Retry-After` (giây) → backoff mũ (1 s, tối đa 60 s). Header không phải số hữu hạn (vd. `inf`, HTTP-date) bị bỏ qua. Lời chờ của server **không** bị cắt trần (invariant 10).
- **Report at-home best-effort:** không retry, lỗi chỉ log và trả `False`; bỏ qua URL thuộc `mangadex.org`. Report không qua bucket API (host khác).
- **Phân trang:** `iter_chapters` raise `MangaDexPaginationLimitError` ngay trang đầu khi `total > 10000` (không trả dữ liệu cắt cụt); trang nằm ngoài cửa sổ bị từ chối trước khi gửi; chapter lặp giữa các trang (danh sách thay đổi giữa hai request) chỉ trả một lần; trang rỗng thì dừng.
- **Model là DTO của `ingestion`** (chưa vào `domain`); raw model dùng alias camelCase + `# type: ignore[pydantic-alias]` (chỉ build bằng `model_validate`).
- **Fixtures:** `scripts/record_mangadex_fixtures.py` (thư mục `scripts/` mới, thêm vào mypy/ruff/bandit). Xóa username **và ID** uploader (ID dẫn tới hồ sơ), bỏ trường liên hệ của group, làm rỗng mô tả manga; `--redact-only` áp lại không cần request.
- **Commit gộp:** plan dự kiến tách "client + retry" và "models + endpoints"; thực tế client cần model nên commit thành "models + fixtures" rồi "client".
- **Async test:** plugin `anyio` (backend `asyncio`, `tests/conftest.py`); không thêm `pytest-asyncio`. ADR-0001 không ràng buộc sync/async → không cần ADR mới.

## Progress

- [x] Tạo Issue #12, nhánh, HANDOFF; gỡ `status:in-review` khỏi Issue #9 (đã đóng); ghi Completion Summary Issue #9 (PR #10, `64d11e2`).
- [x] `APPROVE PLAN` (2026-12-29), `START IMPLEMENTATION` (2026-12-29).
- [x] Bước 1–6 (dependency, rate limiter, client, model, fixtures từ API thật, tài liệu).
- [x] Kiểm thủ công Q3: tải 1 page, report, SHA-256, xóa file.
- [x] Self-review toàn diff so với `main`; HANDOFF finalize.

## Files changed

- Mới: `src/manga_translation/ingestion/mangadex/{__init__,client,config,errors,models,rate_limit}.py`; `scripts/record_mangadex_fixtures.py`; `tests/fixtures/mangadex/*.json` (10) + `README.md`; `tests/conftest.py`; `tests/mangadex_fixtures.py`; `tests/contract/{__init__,test_mangadex_fixtures}.py`; `tests/unit/test_mangadex_{rate_limit,models}.py`; `tests/integration/test_mangadex_client.py`.
- Sửa: `pyproject.toml`, `uv.lock` (httpx, respx; mypy/ruff thêm `scripts`); `.github/workflows/security.yml` (bandit thêm `scripts`); `src/manga_translation/config.py`; `.env.example`; `tests/unit/test_config.py`; `docs/ARCHITECTURE.md` (§3, §4.1); `docs/TESTING.md`; `docs/CI-CD.md`; `specs/handoff/ISSUE-9.md` (Completion Summary).

## Commits

| Commit | Nội dung |
|---|---|
| `566e077` | docs: add ISSUE-12 handoff with implementation plan (+ Completion Summary Issue #9) |
| `616ea97` | docs: record ISSUE-12 plan approval |
| `f8e4012` | chore: add httpx and respx |
| `d67a495` | feat: add async token-bucket rate limiter |
| `db40ae4` | feat: add MangaDex response models and contract fixtures |
| `65f84ad` | feat: add async MangaDex client with bounded retry |
| `c0d7859` | docs: document MangaDex client and verified API limits |
| `1bfd3a5` | fix: ignore non-finite rate limit header values |
| (commit này) | docs: finalize ISSUE-12 handoff |

## Tests & results

| TC | Lệnh / cách chạy | Kết quả |
|---|---|---|
| TC-01 | `pytest tests/unit/test_mangadex_rate_limit.py` (clock giả) | PASS (9) |
| TC-02 | `pytest tests/unit/test_mangadex_models.py` | PASS |
| TC-03 | `pytest -m contract` (10 fixture ghi từ API thật) | PASS (9) |
| TC-04..07 | `pytest tests/integration/test_mangadex_client.py` (respx, thời gian ảo) | PASS (35) |
| TC-08 | Live: `scripts/record_mangadex_fixtures.py` (10 request, 1 req/s) | PASS — 10 response (200 ×8, 404, 400) |
| TC-08 | Live: tải 1 page data-saver chapter 152.5 vào scratchpad → SHA-256 → xóa | PASS — HTTP 200, 154 983 byte, SHA-256 khớp gợi ý tên file, file đã xóa (thư mục rỗng); không commit ảnh |
| TC-08 | Live: report at-home | Endpoint MangaDex trả **HTTP 522** (Cloudflare, 2 lần, 2026-12-29); client trả `False` + log cảnh báo như thiết kế. Logic report kiểm bằng respx (PASS). |
| TC-09 | `ruff format --check`, `ruff check`, `mypy` (43 file), `lint-imports` (4 contract) | PASS |
| TC-09 | `pytest -m "not perf and not e2e" --cov` | PASS — 162 test (103 unit, 9 contract, 50 integration), coverage 99.28 % |
| TC-09 | `diff-cover --compare-branch=origin/main --fail-under=80` | PASS — 99 % (3 dòng thiếu: assert unreachable, 2 nhánh lỗi phụ) |
| TC-09 | `gitleaks git --log-opts=origin/main..HEAD` | PASS — no leaks (`gitleaks dir .` chỉ báo `.env` gitignored và `.venv`) |
| TC-09 | bandit (`src`, `scripts`), semgrep `p/python` (image pin), pip-audit (như CI) | PASS — 0 issue / 0 finding / 0 vulnerability |
| TC-09 | CI trên PR | Kiểm sau khi mở PR |

Không có `NOT RUN`.

## Self-review

- **Medium (đã sửa):** header rate limit `inf` làm client dừng vĩnh viễn → bỏ qua giá trị không hữu hạn (`1bfd3a5`).
- **Medium (đã sửa, trong lúc làm):** vòng chờ token treo vì sai số float → dung sai `1e-9`.
- **Medium (đã sửa, lệch plan):** `includeExternalUrl=1` lọc mất mọi chapter không external → bỏ tham số (xác minh bằng API thật).
- **Low (chấp nhận):** lời chờ rất dài của server (`Retry-After` lớn) được tôn trọng nguyên vẹn → job có thể chờ lâu; đúng invariant 10. Issue job engine có thể thêm hủy/timeout.
- **Low (chấp nhận):** `iter_chapters` chỉ chống trùng trong một lần duyệt; chapter bị đẩy ra khỏi trang khi danh sách thay đổi giữa hai request có thể bị sót — bảng tổng hợp/version diff ở Issue sau đối chiếu lại.
- **Info:** model chưa vào `domain`; quyết định cùng Issue bảng tổng hợp phát hành.
- Bảo mật: không log header/body; User-Agent chung, không thông tin cá nhân; `follow_redirects=False`; fixtures không có dữ liệu cá nhân, không có ảnh; ảnh tải thử đã xóa.
- Ranh giới module: `ingestion` chỉ import chính nó (+ httpx, pydantic); `lint-imports` 4 contract kept.

## Open issues

- Endpoint report MangaDex@Home trả HTTP 522 ngày 2026-12-29 (phía MangaDex). Kiểm lại khi làm Issue tải page; không cần sửa code.
- Chưa có mẫu chapter `chapter = null` (oneshot) thật trong fixtures; unit test dựng từ bản sao fixture.

## Blockers & risks

- Không có blocker.
- API MangaDex có thể thay đổi (ASM-01) → chạy lại script ghi fixtures; contract test phát hiện khác biệt.

## Remaining work

Không còn (trong phạm vi Issue #12). Người dùng review và merge PR.

## Next step

Người dùng review PR, merge bằng **squash** (OVR-12). Sau merge: ghi PR/merge commit vào Completion Summary ở Issue kế tiếp (OVR-13); đề xuất Issue P1 tiếp theo (Input resolve: manga URL / chapter URL).

## Definition of Done

Theo Issue #12: mọi AC đạt; test đã chạy (bảng trên, không `NOT RUN`); CI chạy xanh trên PR (kiểm sau khi mở PR); self-review xong; tài liệu + HANDOFF cập nhật; PR `Closes #12`. Merge do người dùng.

## Completion Summary

- **Pull Request:** PR #13 (`Closes #12`), mọi check xanh (162 test, diff-cover 99 %).
- **Merge commit:** `683ab30` (squash, 2026-12-29) — ghi trong Issue #14 theo OVR-13.
- **Test results:** TC-01…TC-09 PASS; 162 test, coverage 99.28 %, diff-cover 99 %; report at-home live bị MangaDex trả 522 (đã ghi); không có `NOT RUN`.
- **Acceptance Criteria:** AC-01…AC-05 đạt (AC-05 xác nhận trên CI của PR).
- **Vấn đề còn tồn tại:** endpoint report 522 (phía MangaDex); chưa có fixture oneshot thật.
- **Trạng thái cuối cùng:** Done.
