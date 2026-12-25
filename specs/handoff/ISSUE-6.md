# HANDOFF — ISSUE-6

## Issue information

- **Issue:** Issue #6 `[CHORE] PostgreSQL: use a least-privilege role for the application instead of the superuser` — https://github.com/phuccngo/Manga-Translation-System/issues/6
- **Branch:** `chore/issue-6-least-privilege-db-role` (tạo từ `main` @ `817cf74`)
- **Labels:** chore, priority:medium, size:small, status:in-progress
- **Trạng thái:** **In Progress — plan đã duyệt (2026-12-25), chờ `START IMPLEMENTATION`**
- **Bắt đầu:** 2026-12-25 (người dùng yêu cầu "giải quyết issue 6")

## Objective

Ứng dụng kết nối PostgreSQL bằng role quyền tối thiểu (chỉ DML) thay vì superuser của container; Alembic chạy bằng role migration riêng.

## Scope

- **In scope:** tách role migration (chạy Alembic) và role app (DML trên schema ứng dụng), tạo bằng init script; cập nhật `.env.example`, `docs/DEVELOPMENT.md` §5, integration test.
- **Out of scope:** xóa volume hiện có — volume cũ phải được nâng cấp tại chỗ (dữ liệu giữ nguyên).

## Acceptance Criteria

- [ ] AC-01: App kết nối bằng role không phải superuser, không `CREATEDB`/`CREATEROLE`.
- [ ] AC-02: Alembic vẫn migrate bằng role phù hợp.
- [ ] AC-03: Integration test pass và FAIL rõ khi cấu hình sai.

## Bối cảnh & ràng buộc đã kiểm chứng

- Issue #5 (PR #7, merge @ `817cf74`): app và Alembic đều dùng `mts_app` = `POSTGRES_USER` = superuser bootstrap của container.
- PG16+ không cho gỡ `SUPERUSER` khỏi bootstrap role → trên volume cũ `mts_app` vẫn là superuser, nên role app mới phải có **tên khác**.
- PG15+: schema `public` thuộc `pg_database_owner` → owner của database có quyền DDL trong `public`; `PUBLIC` không còn quyền `CREATE` mặc định (vẫn `REVOKE` tường minh cho chắc).

## Technical design (Implementation Plan — đã duyệt 2026-12-25)

### Ba role

| Role | Thuộc tính | Dùng cho |
|---|---|---|
| `POSTGRES_USER` (superuser bootstrap; mới: `postgres`, volume cũ: `mts_app`) | SUPERUSER | Chỉ khởi tạo/cấp role, `psql` quản trị. App không dùng. |
| `mts_owner` | LOGIN, NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS | Sở hữu `manga_translation` và `manga_translation_test`; chạy Alembic (DDL trong `public`) |
| `mts_runtime` | như trên | App: CONNECT + USAGE schema + SELECT/INSERT/UPDATE/DELETE trên bảng, USAGE/SELECT trên sequence |

### Bước 1 — Script cấp role `docker/postgres/initdb/02-roles.sh` (mới, LF, idempotent)
- Đọc `MTS_DB_OWNER_USER`, `MTS_DB_OWNER_PASSWORD`, `MTS_DB_APP_USER`, `MTS_DB_APP_PASSWORD`; thiếu → thoát lỗi rõ.
- `psql -v ON_ERROR_STOP=1` + biến psql, sinh SQL bằng `format(%I, %L) \gexec` (không nội suy chuỗi shell vào SQL).
- `CREATE ROLE` nếu chưa có, rồi `ALTER ROLE … LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD …` (chạy lại = đồng bộ mật khẩu).
- Với mỗi DB (`POSTGRES_DB`, `manga_translation_test`): `ALTER DATABASE … OWNER TO mts_owner`; `REVOKE ALL ON DATABASE … FROM PUBLIC`; `GRANT CONNECT … TO mts_runtime`; trong DB: `REVOKE CREATE ON SCHEMA public FROM PUBLIC`, `GRANT USAGE ON SCHEMA public TO mts_runtime`, `ALTER TABLE IF EXISTS public.alembic_version OWNER TO mts_owner` (volume cũ), `GRANT … ON ALL TABLES/SEQUENCES IN SCHEMA public` + `ALTER DEFAULT PRIVILEGES FOR ROLE mts_owner IN SCHEMA public GRANT …` cho bảng/sequence tương lai.
- Volume mới: entrypoint tự chạy sau `01-create-test-db.sql`. Volume cũ: `docker compose exec postgres bash /docker-entrypoint-initdb.d/02-roles.sh`.

### Bước 2 — Compose & `.env.example`
- `compose.yaml`: thêm 4 biến `MTS_DB_*` vào `environment` (dạng `${VAR:?…}`), vẫn không dùng `env_file`.
- `.env.example`: `POSTGRES_USER=postgres` (ghi chú: volume tạo trước Issue #6 giữ giá trị cũ); 4 biến `MTS_DB_*`; URL:
  - `DATABASE_URL` / `TEST_DATABASE_URL` → `mts_runtime`;
  - mới `MIGRATION_DATABASE_URL` / `TEST_MIGRATION_DATABASE_URL` → `mts_owner`.

### Bước 3 — Cấu hình & Alembic
- `src/manga_translation/config.py`: thêm `migration_database_url: PostgresDsn | None`, `test_migration_database_url: PostgresDsn | None`.
- `migrations/env.py`: thứ tự URL `config.attributes["db_url"]` → `-x db_url` → `MIGRATION_DATABASE_URL`; thiếu → lỗi rõ ("set MIGRATION_DATABASE_URL…"), **không** fallback sang `DATABASE_URL` (role app không có quyền DDL). Cập nhật `migrations/README`, comment `alembic.ini`.
- `tests/unit/test_config.py`: hai field mới tùy chọn, đọc từ env.

### Bước 4 — Integration test `tests/integration/test_db_smoke.py`
Giữ kiểu fail trong thân test, che mật khẩu.
- Helper đọc `TEST_DATABASE_URL` + `TEST_MIGRATION_DATABASE_URL`; FAIL rõ nếu thiếu, trùng DB với URL chính, hoặc hai URL dùng cùng user.
- Upgrade head bằng role migration (2 lần, idempotent) → `0001_baseline`.
- AC-01: role app không `rolsuper/rolcreatedb/rolcreaterole/rolreplication/rolbypassrls`, không sở hữu DB; role migration cũng không superuser/CREATEDB/CREATEROLE. Sai → FAIL kèm hướng dẫn chạy `02-roles.sh` (DEVELOPMENT.md §5).
- Role app `CREATE TABLE` → bị từ chối (insufficient privilege).
- Role migration tạo bảng tạm thật (tên riêng cho test), role app INSERT/SELECT/UPDATE/DELETE được (kiểm default privileges), role migration drop bảng trong `finally`.

### Bước 5 — Tài liệu
- `docs/DEVELOPMENT.md` §5: 3 role, `psql` quản trị bằng `POSTGRES_USER`, lệnh nâng cấp volume cũ, đổi mật khẩu = sửa `.env` rồi chạy lại script.
- `docs/TESTING.md` §3; `docs/ARCHITECTURE.md` §PostgreSQL nếu cần.
- ADR-0002 đã nêu "user riêng với quyền tối thiểu" → không cần ADR mới.

### Local (người dùng cho phép, 2026-12-25)
Cập nhật `.env` local: thêm `MTS_DB_*` (mật khẩu ngẫu nhiên, không in ra), 4 URL mới, giữ `POSTGRES_USER=mts_app`. `docker compose up -d --wait` → chạy `02-roles.sh` trên volume hiện có. **Không** `down -v`.

### Commit dự kiến (Conventional Commits, `Refs #6`)
1. `docs: add ISSUE-6 handoff with implementation plan` (gồm Completion Summary Issue #5)
2. `chore: provision least-privilege database roles` (script, compose, `.env.example`)
3. `feat: separate migration and application database URLs` (config, env.py, unit test)
4. `test: verify database role privileges`
5. `docs: document database roles`
6. `docs: finalize ISSUE-6 handoff` (commit cuối trước PR)

## Test strategy

| TC | Nội dung | Lệnh |
|---|---|---|
| TC-01 | Settings: hai URL migration tùy chọn, đọc từ env | `uv run pytest -m unit` |
| TC-02 | Lint/format/type/import | `uv run ruff check`, `ruff format --check`, `mypy`, `lint-imports` |
| TC-03 | Script cấp role idempotent trên volume hiện có | chạy `02-roles.sh` 2 lần qua `docker compose exec` |
| TC-04 | Alembic bằng role migration (DB test + DB chính) → `0001_baseline` | `uv run pytest -m integration`; `uv run alembic upgrade head` |
| TC-05 | AC-01: thuộc tính role app/migration; app không `CREATE TABLE`; app có DML trên bảng mới | `uv run pytest -m integration` |
| TC-06 | Cấu hình sai → FAIL rõ: `TEST_DATABASE_URL` dùng superuser; thiếu `TEST_MIGRATION_DATABASE_URL`; DB tắt | đổi env tạm trong shell (không sửa `.env`) → `uv run pytest -m integration` (kỳ vọng FAIL) |
| TC-07 | Volume mới: init tự tạo role | compose project tạm `-p mts-issue6-check`, cổng khác → integration test PASS → `down -v` chỉ project tạm (hỏi người dùng trước) |
| TC-08 | Secret | `gitleaks git --log-opts="origin/main..HEAD"` |

## Decisions

| Quyết định | Nguồn | Ghi tại |
|---|---|---|
| Tên role `mts_owner` (migration) + `mts_runtime` (app) | **Người dùng (2026-12-25)** | Plan |
| Claude cập nhật `.env` local (mật khẩu ngẫu nhiên) và chạy script cấp role trên volume hiện có | **Người dùng cho phép (2026-12-25)** | Plan |
| `POSTGRES_USER` mặc định mới `postgres`; volume cũ giữ `mts_app` (không gỡ được SUPERUSER) | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-25) | Plan |
| Không fallback Alembic sang `DATABASE_URL` | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-25) | Plan |
| Không ADR mới (ADR-0002 đã yêu cầu user quyền tối thiểu) | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-25) | Plan |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #5 (đã đóng); ghi Completion Summary Issue #5 (PR #7, `817cf74`).
- [x] Chuyển Issue #6 sang In Progress (2026-12-25), tạo nhánh từ `main` @ `817cf74`.
- [x] Tạo HANDOFF này; commit, push, chép plan vào body Issue #6.
- [x] `APPROVE PLAN` (người dùng, 2026-12-25).
- [ ] `START IMPLEMENTATION`.
- [ ] Bước 1–5.
- [ ] Self-review toàn diff; finalize HANDOFF; mở PR.

## Files changed

- Mới: `specs/handoff/ISSUE-6.md`.
- Sửa: `specs/handoff/ISSUE-5.md` (Completion Summary, OVR-13).

## Commits

| Commit | Nội dung |
|---|---|
| `51ae6a5` | docs: add ISSUE-6 handoff with implementation plan |
| (commit này) | docs: record plan approval in ISSUE-6 handoff |

## Tests & results

Chưa chạy (chưa có `START IMPLEMENTATION`).

## Self-review

Chưa thực hiện.

## Open issues

- PR #7 (Issue #5) được merge bằng merge commit thay vì squash (OVR-12) — Info, không sửa lịch sử; đã ghi vào Completion Summary ISSUE-5.
- Nhánh `chore/issue-5-project-scaffold` (và các nhánh docs cũ) còn trên remote — người dùng tự quyết.

## Blockers & risks

- Không có blocker.
- Default privileges cho `mts_runtime` cũng có DML trên `alembic_version` (Low) — chấp nhận, ghi Self-review; có thể siết sau.
- Volume cũ: `mts_app` vẫn là superuser — chỉ dùng quản trị, ghi tài liệu.
- pre-push chạy integration test → cần `.env` mới; người dùng/clone khác phải làm bước nâng cấp volume.

## Remaining work

Toàn bộ Bước 1–5, test, self-review, finalize HANDOFF, PR.

## Next step

Chờ người dùng gửi `START IMPLEMENTATION`.

## Definition of Done

Theo Issue #6: mọi AC đạt; test đã chạy (không còn `NOT RUN` chưa được người dùng chấp nhận); self-review xong; tài liệu + HANDOFF cập nhật; PR `Closes #6`. Merge do người dùng.

## Completion Summary

(điền khi hoàn tất)
