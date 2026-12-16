# Requirements

Nguồn gốc: [source/master-prompt.md](source/master-prompt.md). Khi mâu thuẫn, **mục 1 (Overrides) của tài liệu này được ưu tiên**.

## 1. Overrides to Master Prompt

| ID | Ngày | Nội dung | Thay thế/điều chỉnh |
|---|---|---|---|
| OVR-01 | 2026-12-12 | Nguồn tham chiếu tiếng Việt **chỉ là link** (qua Website Adapter). Không nhận file TXT. | §2.5 (nhắc "File TXT" là thiếu sót khi soạn prompt) |
| OVR-02 | 2026-12-12 | Translation Context chỉ lấy từ bản dịch tiếng Việt **của chính bộ truyện đó**; không dùng ngữ cảnh truyện này để dịch truyện khác. | §2.5 |
| OVR-03 | 2026-12-12 | Truyện đã có bản `vi` trên MangaDex nằm ngoài bài toán (người dùng đọc trực tiếp). Không dùng MangaDex `vi` làm nguồn tham chiếu hoặc ngôn ngữ nguồn. | §2.2, §2.5 |
| OVR-04 | 2026-12-12 | Lưu `version` MangaDex + SHA-256 nội dung ảnh; khi version mới, so sánh checksum để tái sử dụng page không đổi. | §2.2 |
| OVR-05 | 2026-12-12 | **Không tự chọn mặc định** ngôn ngữ/nhóm theo "chapter mới nhất"; thay bằng bảng tổng hợp phát hành để người dùng tự chọn. | §2.2 Phương án 1 "Giá trị mặc định" |
| OVR-06 | 2026-12-12 | Long-strip/webtoon ngoài phạm vi hiện tại. | — |
| OVR-07 | 2026-12-12 | Database: PostgreSQL (đã cài sẵn). | §3 |
| OVR-08 | 2026-12-12 | AI provider: Ollama local + ChatGPT Browser (sau spike); Manual là fallback. Người dùng chấp nhận rủi ro ToS của ChatGPT browser automation. | §2.7 |
| OVR-09 | 2026-12-12 | Bản phát hành chỉ có `externalUrl` hiển thị trong bảng tổng hợp, đánh dấu "không tải được", không cho chọn. | §2.2 |
| OVR-10 | 2026-12-12 | Định danh nguồn phát hành = **tập** scanlation group. | §2.2 |
| OVR-11 | 2026-12-12 | Coverage gate ban đầu: ≥ 70% tổng, ≥ 80% code mới. | §8.3 |
| OVR-12 | 2026-12-13 (xác nhận 2026-12-14) | Nhánh đã push cập nhật bằng merge `main` (không rebase, vì cấm force push); PR merge bằng squash; thêm prefix `spike/`; chỉ đổi tên nhánh khi chưa mở PR. | §5.3.3, §6 |
| OVR-13 | 2026-12-14 | Chỉ mở PR khi Issue đã hoàn tất mọi AC và HANDOFF đã finalize trong commit cuối. Sau khi mở PR chỉ commit để xử lý góp ý khi PR còn OPEN; kiểm tra trạng thái PR trước mỗi `git push`. PR đã merge/đóng hoặc Issue đã đóng → cấm commit/push vào nhánh đó, việc phát sinh đi vào Issue mới. Không viết lại lịch sử; danh sách lệnh git/gh bị cấm ở `docs/DEVELOPMENT.md` §3.6. Issue/PR giữ số GitHub (dãy số chung), luôn ghi kèm loại ("Issue #3", "PR #4"), tiêu đề PR kết thúc bằng `[Issue #N]`. (Nguyên nhân: commit `8a2bfc8` push sau khi PR #2 đã merge nên không vào `main`.) | §5, §6 |
| OVR-14 | 2026-12-15 | Vấn đề phát sinh khi làm Issue: trong phạm vi (thuộc scope, cần để AC/test đạt, hoặc lỗi do chính thay đổi của Issue) → xử lý luôn trong Issue đó; ngoài phạm vi → ghi HANDOFF + tạo Issue Backlog, chỉ xử lý sau khi Issue hiện tại hoàn tất; không chắc → hỏi người dùng; chặn Issue → `blocked`. Chi tiết `docs/DEVELOPMENT.md` §1.7. | §5, §6 |
| OVR-15 | 2026-12-15 | Không skip test dưới mọi hình thức; không tự cho test pass. Kết quả chỉ là `PASS` (đã chạy đúng lệnh/công cụ), `FAIL` hoặc `NOT RUN` kèm lý do; kiểm tra thay thế không tính là `PASS`. Thiếu công cụ/môi trường → báo người dùng, ghi `NOT RUN`, AC liên quan chưa đạt, không mở PR cho tới khi người dùng cung cấp công cụ hoặc chấp nhận rõ ràng. Chi tiết `docs/TESTING.md` §7. | §8 |
| OVR-16 | 2026-12-15 | PostgreSQL 18 chạy qua **Docker Compose** (`compose.yaml`, image `postgres:18`), không dùng bản cài trên Windows. Cổng chỉ bind `127.0.0.1`; credential lấy từ `.env`; dữ liệu trong named volume. Hướng dẫn mặc định không chứa lệnh xóa volume (`docker compose down -v`). Database `manga_translation` + `manga_translation_test` (tạo bằng init script). Điều chỉnh cách chạy của OVR-07; ADR-0002 (chọn PostgreSQL) giữ nguyên. | OVR-07, §3 |

## 2. Quyết định người dùng (Discovery, 2026-12-11)

- CPU-only (máy không có GPU NVIDIA), chấp nhận xử lý chậm.
- Giao diện: local web UI, một process.
- Ngôn ngữ nguồn MVP: English.

## 3. Functional Requirements

### FR-ING — Thu thập MangaDex
- **FR-ING-01** Nhận manga URL, phân tích manga ID, kiểm tra tồn tại.
- **FR-ING-02** Hiển thị bảng tổng hợp phát hành: chapter lớn nhất đã phát hành; theo ngôn ngữ (loại `vi`) và theo nhóm: khoảng chapter đã dịch, chapter lớn nhất, số chapter, cập nhật gần nhất, số bản không tải được (OVR-05, OVR-09).
- **FR-ING-03** Chỉ tính chapter đã phát hành (`readableAt` ≤ hiện tại).
- **FR-ING-04** Người dùng chọn ngôn ngữ + nhóm → danh sách chapter + chapter thiếu → xác nhận trước khi tải.
- **FR-ING-05** Nhận chapter URL: lấy manga, ngôn ngữ, tập group từ metadata, hiển thị để xác nhận; thiếu group/ngôn ngữ/manga → báo rõ, không suy đoán.
- **FR-ING-06** Tìm chapter cùng manga + ngôn ngữ + tập group; nếu không có, vẫn cho phép thu thập riêng chapter đã nhập. Không thay group.
- **FR-ING-07** Mỗi chapter chỉ một bản phát hành của nguồn đã chọn; nhiều bản cùng thỏa → hỏi người dùng.
- **FR-ING-08** Tải ảnh qua at-home, tôn trọng rate limit, retry có giới hạn, resume, trạng thái thành công/lỗi/chưa xử lý.
- **FR-ING-09** Dedup ảnh bằng SHA-256 nội dung; page ID tách khỏi blob ID.
- **FR-ING-10** Chapter version: phát hiện version mới, diff checksum, tái sử dụng page không đổi (OVR-04).

### FR-STO — Lưu trữ
- **FR-STO-01** Lưu lâu dài metadata nguồn (manga, chapter, page, URL, checksum, trạng thái).
- **FR-STO-02** Ảnh nguồn chỉ lưu tạm trong cache; xóa sau khi xử lý thành công (tùy chọn giữ cho debug).
- **FR-STO-03** Ảnh output lưu vĩnh viễn local, có checksum, đọc offline, giữ thứ tự.
- **FR-STO-04** Cleanup chỉ khi output tồn tại, đọc được, metadata đã lưu, output đã promote.
- **FR-STO-05** Xử lý lại: output mới vào staging, validate rồi mới thay output chính thức.
- **FR-STO-06** Ảnh nguồn không còn trong cache → tải lại từ URL; URL hỏng → báo lỗi, không ảnh hưởng output đã có.
- **FR-STO-07** Giới hạn dung lượng cache / TTL.

### FR-OCR — Nhận diện văn bản
- **FR-OCR-01** Phát hiện vùng chữ, trích text, bbox, confidence, thứ tự đọc, loại text (thoại/dẫn/SFX/khác nếu được).
- **FR-OCR-02** Mỗi text region quản lý độc lập với đủ trường (manga, chapter, page, region ID…).
- **FR-OCR-03** Đánh dấu confidence thấp; cho phép người dùng sửa thủ công.

### FR-CTX — Translation Context
- **FR-CTX-01** Nguồn tham chiếu = link + Website Adapter người dùng cung cấp, gắn với một manga (OVR-01, OVR-02).
- **FR-CTX-02** Cơ chế adapter: thư mục, manifest, contract, validate, timeout, retry, logging, contract test chung, hướng dẫn viết adapter.
- **FR-CTX-03** Adapter thiếu/lỗi → dừng, báo nguyên nhân; không fallback, không tạo dữ liệu thay thế.
- **FR-CTX-04** Chuẩn hóa nội dung tham chiếu (nguồn, chapter, đoạn, thứ tự, page/vị trí nếu có, ảnh, provenance); vị trí không đủ bằng chứng → "chưa xác định".
- **FR-CTX-05** Nguồn dạng ảnh → OCR tiếng Việt, giữ confidence.
- **FR-CTX-06** Dữ liệu tham chiếu lưu độc lập với adapter; cập nhật adapter không ghi đè dữ liệu cũ.
- **FR-CTX-07** KB có cấu trúc: thông tin truyện, nhân vật, alias, quan hệ, xưng hô, phong cách, quy tắc, thuật ngữ, câu tham chiếu, quyết định đã xác nhận; lớp global/character/chapter/recent.
- **FR-CTX-08** Mỗi mục có bằng chứng, confidence, trạng thái `candidate/confirmed/rejected`; không tự ghi đè mục đã xác nhận.
- **FR-CTX-09** Không phụ thuộc bắt buộc vào LLM; LLM chỉ tùy chọn, sinh candidate.
- **FR-CTX-10** Retrieval trả về ContextPack gọn, có nguồn gốc; không nạp toàn bộ KB.

### FR-TRN — Dịch thuật
- **FR-TRN-01** Case A: chapter có bản dịch tham chiếu → mapping vào text region, không dịch lại bằng AI; không giả định thứ tự khớp.
- **FR-TRN-02** Mapping lỗi không làm mất kiến thức đã trích xuất.
- **FR-TRN-03** Case B: dịch theo batch (page/nhóm hội thoại) kèm ContextPack; lưu text gốc + dịch theo region.
- **FR-TRN-04** Validate: đủ region, không thêm/bớt thoại, nhất quán tên riêng và xưng hô.

### FR-AI — AI Provider
- **FR-AI-01** AI Provider Interface có thể thay thế: Ollama, ChatGPT Browser, Manual, Fake (OVR-08).
- **FR-AI-02** Lưu request/response; idempotency; không gửi trùng khi trạng thái chưa xác định.
- **FR-AI-03** ChatGPT Browser: phiên do người dùng đăng nhập, phát hiện lỗi giao diện/phản hồi chưa xong, resume, timeout, retry hợp lý; không bypass CAPTCHA/limit; khả năng tạo Project/new chat phải được xác minh bằng spike.
- **FR-AI-04** Hoàn tất phản hồi xác định bằng nhiều tín hiệu, không chỉ "text xuất hiện".

### FR-IMG — Xử lý ảnh
- **FR-IMG-01** Xóa chữ gốc, khôi phục nền.
- **FR-IMG-02** Typeset tiếng Việt: font, cỡ, căn lề, xuống dòng, nằm trong bubble.
- **FR-IMG-03** Đánh giá chất lượng output; trường hợp khó → đánh dấu chỉnh sửa thủ công.

### FR-OUT — Kết quả
- **FR-OUT-01** Reader offline trong ứng dụng.
- **FR-OUT-02** Xuất từng chapter hoặc toàn bộ manga, giữ thứ tự, kích thước, chất lượng.
- **FR-OUT-03** Metadata truy xuất nguồn và trạng thái.

### FR-PIPE — Pipeline
- **FR-PIPE-01** State machine có trạng thái rõ cho từng (page, stage) và (chapter, stage).
- **FR-PIPE-02** Resume sau gián đoạn; rerun một stage mà không chạy lại toàn bộ.
- **FR-PIPE-03** Lỗi một page/chapter không buộc xử lý lại cả manga.

## 4. Non-functional Requirements

- **NFR-01** Chạy local, một người dùng, CPU-only.
- **NFR-02** Retry idempotent, không dữ liệu trùng.
- **NFR-03** Không mất output đã hoàn thành trong mọi trường hợp lỗi.
- **NFR-04** Tôn trọng rate limit/ToS của MangaDex và website nguồn.
- **NFR-05** Test xác định, không phụ thuộc dịch vụ ngoài trong unit test.
- **NFR-06** Không commit/log secret, cookie, session.
- **NFR-07** Module có ranh giới rõ, kiểm bằng import-linter.
- **NFR-08** Dễ debug: structured logging theo job/stage/page.
- **NFR-09** Hiệu năng đo bằng baseline lặp lại được trước khi kết luận.

## 5. Giả định cần kiểm chứng (spike)

| ID | Giả định | Issue dự kiến |
|---|---|---|
| ASM-01 | MangaDex: `offset + limit ≤ 10000`, yêu cầu report at-home, global rate limit | P1 MangaDex client |
| ASM-02 | Thời gian dựng bảng tổng hợp chấp nhận được với truyện nhiều chapter/ngôn ngữ | P1 |
| ASM-03 | comic-text-detector + PaddleOCR EN đủ chính xác trên CPU | P3 |
| ASM-04 | Ollama model 7–8B trên CPU đủ nhanh/đủ chất lượng tiếng Việt | P4 spike |
| ASM-05 | Tự động hóa ChatGPT web khả thi (Project, new chat, phát hiện hoàn tất) | P4 spike |
| ASM-06 | LaMa ONNX trên CPU đủ nhanh | P5 |
| ASM-07 | Mapping tham chiếu ↔ OCR region đạt tỉ lệ khớp chấp nhận được | P7 |

## 6. Ngoài phạm vi

Long-strip/webtoon; truyện đã có `vi` trên MangaDex; file TXT tham chiếu; deployment/release; scraper universal; vượt CAPTCHA/đăng nhập/kiểm soát truy cập.
