# ADR-0002: PostgreSQL và job engine dựa trên DB

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Discovery ban đầu đề xuất SQLite. Người dùng chọn PostgreSQL vì máy đã cài PostgreSQL 18. Pipeline cần trạng thái theo (page, stage), resume, retry, rerun, và worker xử lý song song có giới hạn.

## Quyết định

- PostgreSQL 18 local; SQLAlchemy 2 + psycopg 3; migration bằng Alembic.
- Database `manga_translation` (và `manga_translation_test`), user riêng với quyền tối thiểu; kết nối qua `DATABASE_URL` trong `.env`.
- Job engine tự viết: bảng `job` và `stage_run`; worker trong app lấy việc bằng `SELECT … FOR UPDATE SKIP LOCKED`.
- Full-text search (`tsvector` cấu hình `simple` + `unaccent`) và `pg_trgm` cho Translation Context.
- Ảnh không lưu trong DB.

## Phương án đã cân nhắc

- **SQLite:** đơn giản hơn nhưng người dùng đã có Postgres; Postgres có JSONB, FTS, SKIP LOCKED tốt hơn cho worker.
- **Celery/RQ + Redis, Temporal, Prefect:** thêm dịch vụ cần vận hành; vượt nhu cầu. Loại.

## Hệ quả

- Integration test cần Postgres thật (local DB test riêng; CI service `postgres:18`).
- Người dùng phải chạy dịch vụ PostgreSQL khi dùng ứng dụng.

## Việc cần xác minh

- Dịch vụ PostgreSQL local đang chạy và tạo được user/database (Issue scaffold).
- Extension `unaccent`, `pg_trgm` có sẵn.
