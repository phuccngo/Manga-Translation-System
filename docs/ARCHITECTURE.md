# Architecture

> Trạng thái: **Đề xuất đã được duyệt ở mức Discovery** (Issue #1). Các lựa chọn công nghệ còn đánh dấu "cần spike" sẽ được xác nhận trong Issue tương ứng. Quyết định chi tiết: [specs/DECISIONS/](../specs/DECISIONS/).

## 1. Ràng buộc môi trường (đã kiểm chứng 2026-12-11)

| Hạng mục | Thực tế | Hệ quả |
|---|---|---|
| CPU / RAM | i5-12500H, 16 GB | Model phải nhẹ, xử lý page-by-page |
| GPU | Intel Iris Xe, **không CUDA** | OCR, inpaint, LLM chạy CPU (ONNX Runtime / OpenVINO) |
| Python | Hệ thống 3.14 | Dùng **Python 3.12 qua `uv`** vì wheel ML chưa hỗ trợ 3.14 |
| Database | PostgreSQL 18 chạy qua Docker Compose (OVR-16) | Dùng PostgreSQL ([ADR-0002](../specs/DECISIONS/ADR-0002-postgresql-and-db-backed-jobs.md)); `compose.yaml`, chỉ bind `127.0.0.1` |
| LLM local | Ollama 0.40.17 đã cài | `OllamaProvider` ([ADR-0004](../specs/DECISIONS/ADR-0004-ai-provider-interface.md)) |

## 2. Tổng quan — Modular Monolith

Một process Python duy nhất chạy web UI + worker. Không có microservice. Lý do: [ADR-0001](../specs/DECISIONS/ADR-0001-modular-monolith-python.md).

```
┌──────────── Web UI (FastAPI + Jinja/HTMX + canvas editor nhỏ) ───────────┐
│ Ingest + bảng tổng hợp │ Job monitor │ OCR/Translation review │ Reader │ Export │
└──────────────────────────────┬───────────────────────────────────────────┘
                     application/ (use cases, pipeline orchestrator)
   ┌──────────┬─────────┬──────────┬───────────┬────────────┬─────────┬────────┬────────┐
 ingestion  storage    ocr      context     translation   imaging   output    jobs
 (MangaDex) (blob,    (detect,  (adapters,  (providers:   (mask,    (export,  (stage_run,
            cache,    recog)    KB,         Ollama,       inpaint,  reader)   worker)
            staging)            retrieval)  ChatGPT,      typeset)
                                            Manual, Fake)
   └──────────┴─────────┴──────── domain/ (entities, enums, contracts) ┴──────┘
   infrastructure: PostgreSQL (SQLAlchemy 2, psycopg 3, Alembic) · httpx · Playwright · ONNX Runtime · Ollama HTTP
```

### Quy tắc phụ thuộc (kiểm bằng `import-linter` trong CI)

- `domain` không import gì trong dự án.
- `ingestion`, `storage`, `ocr`, `context`, `translation`, `imaging`, `output`, `jobs` chỉ import `domain` (và infrastructure của riêng mình). **Không import lẫn nhau.**
- `application` là nơi duy nhất kết hợp các module.
- `web` chỉ gọi `application`.
- Website Adapter và AI Provider là plugin triển khai Protocol trong `domain`.

## 3. Module và interface chính

| Module | Interface chính (dự kiến) | Ghi chú |
|---|---|---|
| ingestion | `MangaDexClient` (async, Issue #12), `ReleaseSummaryService`, `ChapterDownloader` | Rate limiter token-bucket, retry có giới hạn (§4.1) |
| application | `resolve_input` (Issue #14, §4.3), pipeline orchestrator | Chỉ module này điều phối các module khác; dựng `MangaDexClientConfig` từ `Settings` |
| storage | `BlobStore.put(bytes) -> sha256`, `Staging.promote(page_id)` | Ghi file tạm rồi `os.replace` (atomic) |
| ocr | `TextDetector.detect(img) -> regions`, `TextRecognizer.recognize(crops)` | comic-text-detector + PaddleOCR EN (cần spike) |
| context | `WebsiteAdapter.fetch_chapter(url, opts) -> ReferenceChapter`, `ContextRetriever.build_pack(chapter) -> ContextPack` | Không phụ thuộc bắt buộc vào LLM |
| translation | `TranslationProvider.translate(batch) -> TranslationResult`, `TranslationValidator` | Output JSON theo `region_id` |
| imaging | `Cleaner.clean(img, mask)`, `Typesetter.render(img, regions)` | LaMa ONNX / OpenCV, Pillow |
| output | `Exporter.export(chapter|manga)`, reader | Đọc offline từ blob store |
| jobs | `JobQueue.claim()`, `StageRunner` | `SELECT … FOR UPDATE SKIP LOCKED` |

## 4. MangaDex integration

### 4.1 Kết quả PoC (read-only, 2026-12-11)

| Câu hỏi | Endpoint | Kết quả |
|---|---|---|
| Manga + ngôn ngữ có sẵn | `GET /manga/{id}` | `availableTranslatedLanguages`, `latestUploadedChapter` ✅ |
| Chapter theo ngôn ngữ + group | `GET /chapter?manga=&translatedLanguage[]=&order[chapter]=desc&includes[]=scanlation_group&includes[]=user` | `chapter`, `version`, `publishAt`, `readableAt`, `pages`, `externalUrl`, group, uploader ✅ |
| Chapter URL → manga/group/lang | `GET /chapter/{id}` | relationships `manga`, `scanlation_group`, `user` ✅ |
| Danh sách chapter | `GET /manga/{id}/aggregate?translatedLanguage[]=` | ✅ (không có group → dùng `/chapter`) |
| URL ảnh | `GET /at-home/server/{chapterId}` | `baseUrl`, `chapter.hash`, `data[]`, `dataSaver[]` ✅ |
| Rate limit | header | `x-ratelimit-limit: 40` (at-home/phút) ✅ |
| Lọc chưa phát hành | `includeFuturePublishAt=0` | ✅ |

**Phát hiện:**
- Chapter licensed (vd. MangaPlus) có `externalUrl`, `pages=0`, at-home trả lỗi → hiển thị trong bảng tổng hợp nhưng **đánh dấu "không tải được", không cho chọn**.
- Tên file at-home chứa SHA-256 → chỉ là gợi ý; checksum thật tính sau tải.
- `chapter` là string, có thể null/thập phân.
- Một chapter có thể có nhiều group → **nguồn phát hành = tập group**.
- Chapter **không có group** tồn tại (upload không qua nhóm dịch): không có relationship `scanlation_group` (12/214 chapter `en` của bộ mẫu).

**Đã xác minh với API thật (Issue #12, 2026-12-29)** — dùng trong `ingestion/mangadex` (client async, httpx):
- **Result window:** `offset + limit > 10000` → HTTP 400 ("Result window is too large"). `limit` tối đa 100. Client từ chối trang vượt cửa sổ trước khi gửi và báo `MangaDexPaginationLimitError` ngay trang đầu khi `total > 10000` (không cắt bớt âm thầm); bên gọi phải chia nhỏ truy vấn (vd. theo ngôn ngữ).
- **`includeExternalUrl`:** `1` = **chỉ** chapter external, `0` = loại chapter external; bỏ tham số = cả hai. Client **không** gửi tham số này. `contentRating[]` mặc định ẩn `pornographic` → client gửi đủ 4 mức (người dùng đã chọn truyện).
- **Rate limit:** tài liệu MangaDex: ~5 request/s mỗi IP cho toàn `api.mangadex.org`; `/at-home/server` 40/phút. Header `x-ratelimit-limit`, `x-ratelimit-remaining`, `x-ratelimit-retry-after` (**UNIX timestamp**), `x-ratelimit-retry-in` chỉ thấy trên `/at-home/server`, không có trên `/manga`, `/chapter`. Client: bucket chung 5/s + bucket at-home 40/phút (capacity 1, không burst); `remaining = 0` → tạm dừng tới thời điểm reset; 429/5xx/timeout retry tối đa 3 lần (chờ theo header, không có thì backoff mũ 1 s → tối đa 60 s); 4xx khác lỗi ngay.
- **User-Agent:** bắt buộc, không được giả mạo; không được có header `Via`. Client gửi `MangaTranslationSystem/0.1 (local; non-commercial)` (cấu hình `MANGADEX_USER_AGENT`, không chứa thông tin cá nhân).
- **Report at-home:** `POST https://api.mangadex.network/report` (JSON `url`, `success`, `cached`, `bytes`, `duration` ms) cho **mỗi ảnh** tải từ `baseUrl` không chứa `mangadex.org`. `baseUrl` thực tế là `*.mangadex.network` → phải report. Client: `report_at_home()` best-effort (lỗi chỉ log, không làm hỏng lần tải). Lần kiểm 2026-12-29: endpoint trả HTTP 522 (Cloudflare) — phía MangaDex.
- **Tên file at-home** chứa SHA-256 của ảnh (đã kiểm: khớp với 1 page data-saver tải thử, rồi xóa) — vẫn chỉ là gợi ý; checksum tính sau khi tải.

### 4.2 Bảng tổng hợp phát hành (thay cho chọn mặc định tự động)

Đầu vào manga URL → hệ thống truy vấn `/chapter` theo từng ngôn ngữ (phân trang, cache) và hiển thị:
- Tên truyện, trạng thái, `lastChapter` (nếu có), chapter lớn nhất đã phát hành ở bất kỳ ngôn ngữ nào (chỉ readable).
- Theo ngôn ngữ (loại `vi`): chapter lớn nhất, số chapter, cập nhật gần nhất.
- Theo nhóm (tập group): các chương đã dịch dạng khoảng gọn (`1–50, 52, 60–120`), chapter lớn nhất, số chapter, upload gần nhất, số bản chỉ có link ngoài.

Người dùng tự chọn ngôn ngữ + nhóm. Hệ thống không tự chọn. Lý do: [ADR-0007](../specs/DECISIONS/ADR-0007-release-summary-instead-of-default-selection.md).

### 4.3 Chapter URL

Lấy manga, ngôn ngữ, group từ metadata; không suy đoán khi thiếu. Không có group → hỏi người dùng. Tìm chapter cùng manga + ngôn ngữ + tập group → người dùng xác nhận.

**Đã triển khai (Issue #14): `application.ingest.resolve.resolve_input(url, reader)`.**
- Input chỉ là URL web `mangadex.org` / `www.mangadex.org`: `/title/{uuid}[/slug]` (manga), `/chapter/{uuid}[/page]` (chapter); cho phép thiếu scheme, query/fragment, chữ hoa. Từ chối có lý do (`ingestion/mangadex/urls.py`): host khác (kể cả `api.mangadex.org`), UUID trơn (không biết manga hay chapter), ID số legacy, loại trang khác, userinfo/port.
- Manga URL → `ResolvedManga` (kiểm tồn tại; `has_vietnamese` khi đã có bản `vi` — OVR-03).
- Chapter URL → `ResolvedChapter`: manga, ngôn ngữ, `ReleaseSource` (domain: manga + ngôn ngữ + **tập** group id, OVR-10), tên group, uploader **chỉ để hiển thị** (không bao giờ vào tập group, invariant 5). Cờ không làm thất bại: `NO_GROUP` (tập group rỗng — người dùng quyết định), `EXTERNAL`, `UNAVAILABLE` (không tải được), `NOT_YET_READABLE`.
- Lỗi rõ: URL không hợp lệ, manga/chapter không tồn tại, thiếu manga hoặc ngôn ngữ (nêu trường thiếu), chapter `vi` (OVR-03). Lỗi API/mạng của MangaDex truyền nguyên (`SourceError`).
- Tìm chapter cùng nguồn (FR-ING-06/07) thuộc Issue "Chapter discovery & xác nhận".
- CLI tạm (ROADMAP P1): `uv run python -m manga_translation.cli resolve <url> [--json]` — chỉ đi qua `application` (contract import-linter riêng). Exit code: 0 OK (cờ in thành cảnh báo), 1 lỗi MangaDex/cấu hình, 2 URL không hợp lệ, 3 không tìm thấy, 4 thiếu metadata / ngôn ngữ không hỗ trợ.

### 4.4 Chapter version

Lưu `version` MangaDex. Khi version mới: tải danh sách ảnh mới, tính SHA-256, so khớp theo nội dung. Page trùng → tái sử dụng OCR/dịch/output; page mới/đổi → xử lý lại; page bị bỏ → `superseded`. Output cũ giữ nguyên tới khi output mới được promote.

## 5. Pipeline

Đơn vị trạng thái = **(page, stage)**; dịch thuật theo **batch chapter** (nhóm page) để giữ ngữ cảnh.

```
RESOLVE_INPUT → RELEASE_SUMMARY / DISCOVER_CHAPTERS → [USER CONFIRM]
per page:    FETCH_SOURCE → DETECT_TEXT → OCR → VALIDATE_REGIONS (low confidence → review flag)
per chapter: REFERENCE_MATCH ─┬─ MATCHED (Case A: dùng bản dịch tham chiếu)
                              └─ CONTEXT_RETRIEVAL → TRANSLATE (batch) → VALIDATE_TRANSLATION
             [REVIEW gate tùy chọn]
per page:    CLEAN (mask + inpaint) → TYPESET → VALIDATE_OUTPUT → PROMOTE (staging → official)
             → CLEANUP (chỉ khi promote + DB commit thành công)
on demand:   EXPORT
```

Mỗi stage:
- **Input contract:** tham chiếu artifact (hash) + cấu hình; **output contract:** artifact mới trong staging + bản ghi DB.
- **Idempotent:** `input_hash` giống → bỏ qua; retry không tạo bản ghi trùng (unique constraint).
- **Retry:** tối đa N lần với backoff; lỗi vĩnh viễn → `failed` + lý do, không chặn page khác.
- **Resume:** worker khởi động lại sẽ claim các `stage_run` dang dở.
- **Rerun:** `rerun(stage, scope)` đánh dấu stage và các stage sau là `stale`.
- **Ảnh nguồn mất khỏi cache:** tải lại từ URL đã lưu và so SHA-256; URL hỏng → `source_unavailable`, không làm hỏng output đã có.

## 6. Dữ liệu

### 6.1 Lưu trữ

- **PostgreSQL**: toàn bộ metadata (database `manga_translation`; ứng dụng dùng role `mts_runtime` chỉ có DML, Alembic dùng role owner `mts_owner`, không role nào là superuser — DEVELOPMENT.md §5; schema bằng Alembic). Ảnh không lưu trong DB.
- **`data/`** (vĩnh viễn): `blobs/sha256/ab/cd/<sha>.<ext>` cho ảnh output; `exports/`.
- **`cache/`** (tạm): `jobs/<job_id>/source|masks|intermediate/`. Có TTL + giới hạn dung lượng (`MTS_CACHE_MAX_GB`). Tùy chọn `MTS_KEEP_SOURCE_IMAGES` cho debug.

Nguyên tắc **Temporary Source + Permanent Output**: [ADR-0003](../specs/DECISIONS/ADR-0003-temporary-source-permanent-output.md).

### 6.2 Entity

| Bảng | Trường chính |
|---|---|
| `manga` | mangadex_id, title, status, last_chapter |
| `scanlation_group` | mangadex_id, name |
| `chapter` | mangadex_id, manga_id, lang, number (text), number_sort, mangadex_version, updated_at, readable_at, external_url, pages |
| `chapter_group` | chapter_id, group_id |
| `page` | chapter_id, index, source_url, source_filename, mangadex_hash, source_sha256, status (active/superseded) |
| `blob` | sha256 (PK), kind, path, size, refcount |
| `text_region` | page_id, bbox, polygon, text, confidence, reading_order, kind (dialogue/narration/sfx/other), status |
| `translation` | region_id, text, origin (reference/ai/manual), status, version |
| `reference_source` | manga_id (**bắt buộc**), url, adapter_id, adapter_version |
| `reference_chapter` / `reference_segment` | text, order, page, position (nullable = chưa xác định), image_url, provenance, confidence |
| `context_entry` | manga_id (**bắt buộc**), type (character/alias/term/address_rule/style/decision), value JSONB, evidence, confidence, status (candidate/confirmed/rejected) |
| `ai_request` | idempotency_key (unique), provider, prompt_hash, status, request_path, response_path |
| `job` / `stage_run` | scope, stage, status, attempts, error, input_hash, output_ref |
| `output_image` | page_id, blob_sha256, version, status (staged/official/superseded) |

### 6.3 Staging và thay thế output an toàn

Output mới → `staged` → validate (mở được, kích thước, checksum) → trong một transaction: bản cũ `superseded`, bản mới `official`. Lỗi ở bất kỳ bước nào → bản `official` cũ giữ nguyên.

## 7. Translation Context

- Nguồn: **chỉ link** tới bản dịch tiếng Việt của **cùng bộ truyện**, đọc qua Website Adapter do người dùng cung cấp ([ADR-0005](../specs/DECISIONS/ADR-0005-website-adapter-plugin-model.md)). Không có TXT. Truyện có `vi` trên MangaDex nằm ngoài phạm vi.
- Lớp context: global (bộ truyện), character, chapter, recent conversation.
- Trích xuất ưu tiên phương pháp xác định (quy tắc, từ điển, thống kê, PostgreSQL full-text + `pg_trgm`). LLM chỉ tùy chọn, chỉ sinh `candidate` kèm bằng chứng.
- Retrieval trả về `ContextPack` gọn: nhân vật/alias xuất hiện, quy tắc xưng hô liên quan, thuật ngữ, quyết định đã xác nhận, phong cách, hội thoại gần nhất. Không nạp toàn bộ KB.
- Mapping tham chiếu ↔ OCR region (Case A) tách khỏi trích xuất kiến thức: mapping lỗi không làm mất kiến thức.

### Website Adapter

- Vị trí: `adapters/websites/<site_id>/adapter.py` + `manifest.toml` (site_id, version, contract_version, domains).
- Nạp bằng importlib, **chạy trong subprocess có timeout**, output validate bằng Pydantic, contract test chung.
- Adapter lỗi/thiếu → dừng thao tác với nguồn đó, báo nguyên nhân. Không có fallback trích xuất.

## 8. AI Provider

```
TranslationProvider.translate(batch: TranslationBatch) -> TranslationResult
  ├─ OllamaProvider          HTTP localhost:11434, /api/chat, structured output
  ├─ ChatGPTBrowserProvider  Playwright, phiên người dùng tự đăng nhập (sau spike)
  ├─ ManualProvider          xuất prompt, người dùng dán kết quả
  └─ FakeProvider            deterministic, dùng cho test
```

- `idempotency_key = hash(batch + context_pack + provider + model)`; trạng thái `pending → sent → awaiting → received → validated | failed | unknown`.
- `unknown` không tự gửi lại. Không tự động đổi provider.
- Validator: đủ `region_id`, không thừa/thiếu, tên riêng & xưng hô theo context.
- Chi tiết và rủi ro: [ADR-0004](../specs/DECISIONS/ADR-0004-ai-provider-interface.md).

## 9. Image processing (CPU)

| Bước | Lựa chọn | Trạng thái |
|---|---|---|
| Text detection | comic-text-detector (ONNX), fallback PaddleOCR det | Cần spike |
| OCR EN | PaddleOCR (PP-OCR en) | Cần spike |
| OCR VI (ảnh tham chiếu) | PaddleOCR latin | Cần spike |
| Inpaint | Bong bóng nền phẳng: fill/OpenCV; nền phức tạp: LaMa ONNX | Cần spike |
| Typeset | Pillow + font có tiếng Việt (giấy phép OFL), tìm cỡ chữ bằng binary search, tự xuống dòng | |

Trường hợp không xử lý tự động được → đánh dấu `needs_review`. Lý do chọn: [ADR-0006](../specs/DECISIONS/ADR-0006-cpu-only-model-choices.md).

## 10. Logging

Structured logging (JSON) theo `job_id`, `stage`, `page_id`. Không log secret, cookie, nội dung prompt đầy đủ ở mức INFO. Request/response AI lưu file riêng trong `data/` (không commit).
