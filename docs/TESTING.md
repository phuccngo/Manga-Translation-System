# Testing Strategy

> Testing là một phần của phát triển. pytest (marker ở §2), mypy, ruff, import-linter đã cài từ Issue #5 (scaffold); các công cụ còn lại trong bảng dưới được thêm khi Issue tương ứng cần.

## 1. Công cụ

| Mục đích | Công cụ |
|---|---|
| Test runner | pytest (+ pytest-xdist khi cần) |
| Coverage | pytest-cov (line + branch), diff-cover cho code mới |
| Mock HTTP | respx (httpx) — MangaDex, Ollama |
| Test async | plugin pytest của `anyio` (đi kèm httpx): `@pytest.mark.anyio`, backend `asyncio` (`tests/conftest.py`) |
| Property-based | hypothesis (cho parser chapter number, khoảng chapter, checksum diff) |
| Ảnh | so sánh SSIM với golden image theo ngưỡng |
| Browser | Playwright với trang HTML tĩnh giả lập (không gọi chatgpt.com trong test) |
| Benchmark | pytest-benchmark |

## 2. Phân tầng

| Tầng | Marker | Phạm vi | Chạy ở |
|---|---|---|---|
| Unit | `unit` | Logic thuần, không I/O ngoài, không DB | pre-push, CI |
| Integration | `integration` | PostgreSQL thật, filesystem, pipeline nhiều stage | pre-push (trọng yếu), CI |
| Contract | `contract` | MangaDex fixtures, Website Adapter contract, Provider contract | pre-push, CI |
| E2E | `e2e` | 1 chapter mẫu chạy hết pipeline với FakeProvider | CI (PR), không mỗi commit local |
| Regression | `regression` | Bug đã sửa, golden output | CI |
| Performance | `perf` | Throughput OCR, inpaint, DB, download (mock) | CI nightly/manual |
| Security | — | bandit, semgrep, pip-audit, gitleaks | CI |

Marker `slow` cho test > 5 s; không chạy trong pre-commit.

## 3. Database trong test

- Unit test **không** chạm DB (dùng repository fake).
- Integration test dùng PostgreSQL thật: local là database `manga_translation_test` trong container Docker Compose (OVR-16); CI dựng đúng container đó bằng `docker compose up -d --wait` với `.env` sinh ngẫu nhiên (cùng init script và role của Issue #6 — [CI-CD.md §2](CI-CD.md#2-github-actions)).
- Khởi động DB trước khi chạy integration (và trước `git push`, vì pre-push chạy integration):

  ```bash
  docker compose up -d --wait        # PostgreSQL healthy trên 127.0.0.1:${POSTGRES_PORT}
  uv run pytest -m integration
  ```

- Test đọc `TEST_DATABASE_URL` (role ứng dụng `mts_runtime`) và `TEST_MIGRATION_DATABASE_URL` (role owner `mts_owner`, chạy `alembic upgrade head`) từ `.env`; cả hai trỏ tới `manga_translation_test`, khác database của `DATABASE_URL`, và dùng hai role khác nhau. Test kiểm role ứng dụng quyền tối thiểu (không superuser/`CREATEDB`/`CREATEROLE`, không `CREATE TABLE`, có DML trên bảng do owner tạo) — xem [DEVELOPMENT.md §5](DEVELOPMENT.md#5-môi-trường-local).
- DB không chạy, thiếu URL hoặc role sai quyền → test **FAIL** kèm hướng dẫn (chạy `02-roles.sh`), không skip (OVR-15).
- Chạy `alembic upgrade head` trước suite; mỗi test trong transaction và rollback.

## 4. Yêu cầu đặc thù

| Thành phần | Cách kiểm |
|---|---|
| MangaDex | Fixture JSON ghi lại từ API thật bằng `scripts/record_mangadex_fixtures.py` (`tests/fixtures/mangadex/`, xem README ở đó; đã xóa username/ID uploader và thông tin liên hệ của group, không có ảnh); contract test schema; test rate limiter (clock giả), phân trang, `externalUrl`, chapter null/thập phân, nhiều group. Client test dùng respx — request không mock sẽ fail, không gọi API thật |
| Bảng tổng hợp | Gộp khoảng chapter, loại `vi`, đánh dấu bản không tải được |
| Version diff | Checksum trùng/khác/thiếu → tái sử dụng/xử lý lại/superseded |
| Storage | Dedup SHA-256, promote atomic, cleanup không xóa khi chưa promote, output cũ an toàn khi lỗi |
| Pipeline | Resume sau crash giữa stage, retry không tạo bản ghi trùng, rerun đánh dấu stale đúng |
| OCR | Evaluation set nhỏ có nhãn: CER/WER, recall vùng chữ (IoU); ngưỡng là Warning tới khi ổn định |
| Translation | Validator cấu trúc (đủ `region_id`, không thừa/thiếu), glossary/xưng hô; **không assert nguyên văn câu dịch AI** |
| AI eval | Dataset đánh giá riêng (bản dịch tham chiếu + tiêu chí: đầy đủ, tên riêng, xưng hô); chạy thủ công/nightly, không chặn PR |
| ChatGPT browser | Trang giả lập: phản hồi đang stream, chưa xong, lỗi, rate limit, mất đăng nhập; trạng thái `unknown` không gửi lại |
| Website Adapter | Contract test chung cho mọi adapter + adapter mẫu; adapter lỗi/timeout/output sai schema bị từ chối |
| Imaging | Bộ ảnh mẫu tự tạo hoặc có giấy phép; text nằm trong bubble, không tràn; SSIM với golden |

## 5. Nguyên tắc

- Test xác định: seed cố định, không phụ thuộc mạng, không phụ thuộc AI ngẫu nhiên.
- Không viết test vô nghĩa để tăng coverage; ưu tiên logic nghiệp vụ, nhánh lỗi, bất biến.
- Ảnh/dữ liệu truyện có bản quyền **không** được commit vào fixtures.
- Không tuyên bố pass khi chưa chạy; ghi lệnh và kết quả vào HANDOFF. Không skip test — xem §7.

## 6. Coverage

Hard gate: ≥ 70% tổng (line + branch), không giảm > 1% so với `main`, ≥ 80% cho code mới (diff-cover). Xem [CI-CD.md](CI-CD.md).

## 7. Chạy test và báo cáo kết quả (OVR-15)

### 7.1 Trạng thái kết quả

Dùng trong HANDOFF, PR và báo cáo cho người dùng:

| Trạng thái | Ý nghĩa |
|---|---|
| `PASS` | Đã chạy **đúng** lệnh/công cụ của test case, có output chứng minh |
| `FAIL` | Đã chạy, kết quả sai |
| `NOT RUN` | Chưa chạy được — **bắt buộc** ghi lý do (vd. "thiếu gitleaks", "chưa có PostgreSQL test DB") |

Chạy lệnh khác thay cho test gốc (vd. `grep` thay `gitleaks`) → ghi riêng là **kiểm tra thay thế** kèm kết quả. Test gốc vẫn là `NOT RUN`, không được tính là `PASS`.

### 7.2 Cấm

- Skip test dưới mọi hình thức: `pytest.mark.skip`/`skipif`/`xfail` để né lỗi, `--deselect`, `-k` để loại test, comment/xóa test, `|| true`, `continue-on-error`, `--no-verify`.
- Sửa expected result cho khớp output sai.
- Mock hoặc giả dữ liệu để test pass; hạ ngưỡng coverage hoặc gate.
- Ghi `PASS` khi chưa chạy, chỉ chạy một phần, hoặc chỉ chạy kiểm tra thay thế.

### 7.3 Thiếu công cụ hoặc môi trường

1. Dừng và báo người dùng ngay: test nào, thiếu gì, cách cài hoặc cách lấy.
2. Ghi `NOT RUN` vào HANDOFF (Tests & results và Blockers & risks).
3. AC phụ thuộc test đó **chưa đạt** → không được mở PR.
4. Chỉ đi tiếp khi:
   - người dùng cài/cung cấp công cụ, rồi chạy lại test; hoặc
   - người dùng quyết định rõ ràng chấp nhận `NOT RUN` — quyết định được ghi vào HANDOFF và PR. Claude không tự quyết.
5. Không tự cài công cụ ở cấp hệ thống khi chưa được người dùng cho phép.

### 7.4 Ngoại lệ skip theo thiết kế

`skipif` hợp lệ theo thiết kế được giữ (vd. test chỉ chạy trên một hệ điều hành; test cần dịch vụ ngoài được tách khỏi bộ mặc định theo §2). Các test này vẫn phải xuất hiện trong báo cáo với số lượng skip và lý do. Mọi skip **mới** phải được người dùng đồng ý.
