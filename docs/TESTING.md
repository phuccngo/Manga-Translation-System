# Testing Strategy

> Testing là một phần của phát triển. Công cụ dưới đây là đề xuất; sẽ được cài đặt trong Issue scaffold (P0).

## 1. Công cụ

| Mục đích | Công cụ |
|---|---|
| Test runner | pytest (+ pytest-xdist khi cần) |
| Coverage | pytest-cov (line + branch), diff-cover cho code mới |
| Mock HTTP | respx (httpx) — MangaDex, Ollama |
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
- Integration test dùng PostgreSQL thật: local là database `manga_translation_test`; CI dùng `services: postgres:18`.
- Chạy `alembic upgrade head` trước suite; mỗi test trong transaction và rollback.

## 4. Yêu cầu đặc thù

| Thành phần | Cách kiểm |
|---|---|
| MangaDex | Fixture JSON ghi lại từ API thật (không chứa dữ liệu cá nhân); contract test schema; test rate limiter, phân trang, `externalUrl`, chapter null/thập phân, nhiều group |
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
- Không tuyên bố pass khi chưa chạy; ghi lệnh và kết quả vào HANDOFF.

## 6. Coverage

Hard gate: ≥ 70% tổng (line + branch), không giảm > 1% so với `main`, ≥ 80% cho code mới (diff-cover). Xem [CI-CD.md](CI-CD.md).
