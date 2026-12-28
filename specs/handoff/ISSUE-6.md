# HANDOFF — ISSUE-6

## Issue information

- **Issue:** Issue #6 `[CHORE] PostgreSQL: use a least-privilege role for the application instead of the superuser` — https://github.com/phuccngo/Manga-Translation-System/issues/6
- **Branch:** `chore/issue-6-least-privilege-db-role` (tạo từ `main` @ `817cf74`)
- **Labels:** chore, priority:medium, size:small, status:in-progress (→ `status:in-review` khi mở PR)
- **Trạng thái:** **Done** — PR #8 merged @ `55b3e09` (2026-12-28; Completion Summary ghi trong Issue #9 theo OVR-13)
- **Bắt đầu:** 2026-12-25 (người dùng yêu cầu "giải quyết issue 6")

## Objective

Ứng dụng kết nối PostgreSQL bằng role quyền tối thiểu (chỉ DML) thay vì superuser của container; Alembic chạy bằng role migration riêng.

## Scope

- **In scope:** tách role migration (chạy Alembic) và role app (DML trên schema ứng dụng), tạo bằng init script; cập nhật `.env.example`, `docs/DEVELOPMENT.md` §5, integration test.
- **Out of scope:** xóa volume hiện có — volume cũ phải được nâng cấp tại chỗ (dữ liệu giữ nguyên).

## Acceptance Criteria

- [x] AC-01: App kết nối bằng role không phải superuser, không `CREATEDB`/`CREATEROLE`.
- [x] AC-02: Alembic vẫn migrate bằng role phù hợp.
- [x] AC-03: Integration test pass và FAIL rõ khi cấu hình sai.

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
| `migrations/env.py` đọc `MIGRATION_DATABASE_URL` qua `Settings` (env + `.env`, có validate) | Claude, khi triển khai | `migrations/env.py` |
| `02-roles.sh` chạy thân script trong subshell: entrypoint *source* file `.sh` không có quyền thực thi, `exit`/`set` không được rò vào entrypoint; file commit với mode `100755` | Claude, khi triển khai | `docker/postgres/initdb/02-roles.sh` |
| Mật khẩu đọc bằng `\getenv` trong psql (không đưa lên command line); giá trị vào SQL chỉ qua biến psql `:'x'`/`:"x"` | Claude, theo plan | `02-roles.sh` |
| Ghi chú mật khẩu chỉ dùng chữ + số (hoặc percent-encode) vì nằm trong URL | Claude, self-review (Low) | `.env.example`, `d01e9b6` |
| Bảng probe trong integration test dùng tên ngẫu nhiên `mts_test_app_*_{uuid}`; luôn rollback/drop | Claude, khi triển khai | `tests/integration/test_db_smoke.py` |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #5 (đã đóng); ghi Completion Summary Issue #5 (PR #7, `817cf74`).
- [x] Chuyển Issue #6 sang In Progress (2026-12-25), tạo nhánh từ `main` @ `817cf74`.
- [x] Tạo HANDOFF này; commit, push, chép plan vào body Issue #6.
- [x] `APPROVE PLAN` (người dùng, 2026-12-25).
- [x] `START IMPLEMENTATION` (người dùng, 2026-12-27).
- [x] Bước 1–2: `02-roles.sh`, compose, `.env.example`; `.env` local cập nhật; nâng cấp volume hiện có tại chỗ (chạy script 2 lần).
- [x] Bước 3: `Settings` + `migrations/env.py` + unit test.
- [x] Bước 4: integration test quyền role.
- [x] Bước 5: tài liệu (DEVELOPMENT.md §5, TESTING.md §3, ARCHITECTURE.md, README).
- [x] Kiểm tra volume mới bằng compose project tạm `mts-issue6-check`.
- [x] Self-review toàn diff; sửa 1 vấn đề Low (`d01e9b6`); finalize HANDOFF → mở PR.

## Files changed

- Mới: `docker/postgres/initdb/02-roles.sh` (mode 100755, LF), `specs/handoff/ISSUE-6.md`.
- Sửa: `compose.yaml`, `.env.example`, `docker/postgres/initdb/01-create-test-db.sql` (comment), `src/manga_translation/config.py`, `migrations/env.py`, `migrations/README`, `alembic.ini` (comment), `tests/unit/test_config.py`, `tests/integration/test_db_smoke.py`, `docs/DEVELOPMENT.md` §5, `docs/TESTING.md` §3, `docs/ARCHITECTURE.md`, `README.md`, `specs/handoff/ISSUE-5.md` (Completion Summary, OVR-13).
- Cục bộ, không commit: `.env` (thêm `MTS_DB_*` với mật khẩu ngẫu nhiên + 4 URL; giữ `POSTGRES_USER=mts_app`); volume `manga-translation_mts_pgdata` đã nâng cấp tại chỗ (role `mts_owner`/`mts_runtime`, owner database + `alembic_version` → `mts_owner`); volume tạm `mts-issue6-check_mts_pgdata` của TC-07 đã xóa (người dùng cho phép, 2026-12-27), cùng 2 file tạm chứa mật khẩu trong scratchpad.

## Commits

| Commit | Nội dung |
|---|---|
| `51ae6a5` | docs: add ISSUE-6 handoff with implementation plan |
| `725059f` | docs: record plan approval in ISSUE-6 handoff |
| `3f505a4` | chore: provision least-privilege database roles |
| `015b354` | feat: separate migration and application database URLs |
| `0c0876d` | test: verify database role privileges |
| `64748e2` | docs: document database roles |
| `d01e9b6` | docs: note URL-safe database passwords in .env.example |
| `d6dd440` | docs: finalize ISSUE-6 handoff |
| (commit này) | docs: record temporary volume cleanup in ISSUE-6 handoff (yêu cầu của người dùng trên PR #8) |

## Tests & results

Chạy ngày 2026-12-27 trên Windows 11, Python 3.12.16 (uv), Docker 29.0.1, PostgreSQL 18.7 (container), gitleaks 8.30.1.

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-01 | `uv run pytest -m unit` | **PASS** — 21 passed (gồm 2 test mới cho URL migration) |
| TC-02 | `uv run ruff format --check`, `ruff check`, `mypy`, `lint-imports` | **PASS** — 0 lỗi; mypy 23 source files; 4 contracts kept |
| TC-03 | `docker compose up -d --wait` → `docker compose exec postgres bash /docker-entrypoint-initdb.d/02-roles.sh` ×2 | **PASS** — exit 0 cả hai lần; `pg_roles`: `mts_owner`, `mts_runtime` đều `f` ở 5 thuộc tính, có LOGIN; 2 database và `alembic_version` thuộc `mts_owner`; default privileges `mts_runtime=arwd` (table), `rU` (sequence) |
| TC-04 | `uv run alembic current` / `upgrade head` (DB chính, `MIGRATION_DATABASE_URL`) | **PASS** — `0001_baseline (head)` |
| TC-04 | thiếu `MIGRATION_DATABASE_URL` (chạy từ thư mục không có `.env`) → `alembic current` | **PASS** — `RuntimeError: No migration database URL: set MIGRATION_DATABASE_URL …` |
| TC-04/05 | `uv run pytest -m integration -v` | **PASS** — 13 passed (6 DB + 7 git hooks) |
| TC-06 | `TEST_DATABASE_URL` = superuser `mts_app` (env tạm) | **PASS** — 2 FAILED như kỳ vọng: "role 'mts_app' is not least privilege: rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls", "CREATE TABLE as the application role succeeded …", kèm hướng dẫn `02-roles.sh`; 4 passed |
| TC-06 | thiếu `TEST_MIGRATION_DATABASE_URL` | **PASS** — 6 FAILED, "TEST_MIGRATION_DATABASE_URL is not set …" |
| TC-06 | `TEST_MIGRATION_DATABASE_URL` cùng role với `TEST_DATABASE_URL` | **PASS** — 6 FAILED, "both use role 'mts_runtime' …" |
| TC-06 | DB tắt (`docker compose stop postgres`) | **PASS** — 6 FAILED, "Cannot connect … `docker compose up -d --wait`", mật khẩu hiện `***`; start lại → 6 passed |
| TC-07 | compose project tạm `-p mts-issue6-check` (cổng 55432, `.env` sinh từ `.env.example`, `POSTGRES_USER=postgres`) | **PASS** — entrypoint chạy `01-create-test-db.sql` rồi `02-roles.sh`; `postgres` superuser, `mts_owner`/`mts_runtime` không; `alembic upgrade head` → `0001_baseline` (`alembic_version` thuộc `mts_owner`); `pytest tests/integration/test_db_smoke.py` → 6 passed |
| Full | `uv run pytest` | **PASS** — 34 passed |
| TC-08 | `gitleaks git --no-banner --redact --log-opts="origin/main..HEAD"` | **PASS** — no leaks found |
| Script | `sh -n docker/postgres/initdb/02-roles.sh`; `git ls-files --eol` | **PASS** — cú pháp ok; `i/lf w/lf` |

Không có `NOT RUN`. `shellcheck` không có trên máy — không phải tiêu chí của Issue; đã kiểm `sh -n` và chạy thật script trên cả volume cũ và mới.

## Self-review

Review toàn diff `origin/main..HEAD` (đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, bảo trì, test, ranh giới module):

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Low | Mật khẩu role nằm trong URL; ký tự `@ : / %` làm hỏng URL | Sửa — ghi chú trong `.env.example` (`d01e9b6`) |
| Low | Default privileges cho `mts_runtime` DML trên mọi bảng của owner, gồm `alembic_version` | Chấp nhận (theo plan); có thể siết khi có bảng nghiệp vụ |
| Low | `ALTER ROLE … PASSWORD` gửi mật khẩu dạng rõ tới server; nếu câu lệnh lỗi, server có thể ghi nó vào log container | Chấp nhận — chỉ socket nội bộ container, `log_statement` mặc định `none`; không in mật khẩu ra stdout |
| Low | Volume cũ: `mts_app` vẫn superuser (PostgreSQL không gỡ được thuộc tính khỏi role bootstrap) | Chấp nhận — chỉ dùng quản trị; tài liệu DEVELOPMENT.md §5 |
| Info | Tên database test `manga_translation_test` cố định trong `01`/`02` | Giữ — khớp `01-create-test-db.sql` |
| Info | `migrations/env.py` cần `DATABASE_URL` hợp lệ (vì `Settings` bắt buộc field này) ngay cả khi chỉ migrate | Chấp nhận — `.env` luôn có cả hai; lỗi pydantic rõ |
| Info | Ranh giới module không đổi (`lint-imports` 4 kept); không log secret | — |

Không có Critical/High.

## Open issues

- PR #7 (Issue #5) được merge bằng merge commit thay vì squash (OVR-12) — Info, không sửa lịch sử; đã ghi vào Completion Summary ISSUE-5.
- Nhánh `chore/issue-5-project-scaffold` (và các nhánh docs cũ) còn trên remote — người dùng tự quyết.
- ~~Volume tạm `mts-issue6-check_mts_pgdata` (TC-07)~~ — đã xóa bằng `docker volume rm` (người dùng cho phép, 2026-12-27).

## Blockers & risks

- Không có blocker.
- Clone/máy khác có volume cũ: phải cập nhật `.env` theo `.env.example` và chạy `02-roles.sh` (DEVELOPMENT.md §5) trước khi pre-push (integration test) pass.

## Remaining work

Không còn (trong phạm vi Issue #6). Người dùng review và merge PR.

## Next step

Người dùng review PR, merge bằng **squash** (OVR-12). Sau merge: ghi PR/merge commit vào Completion Summary ở Issue kế tiếp (OVR-13), chọn Issue Ready tiếp theo.

## Definition of Done

Theo Issue #6. Mọi AC đạt; test đã chạy (bảng trên, không `NOT RUN`); self-review xong; tài liệu + HANDOFF cập nhật. CI chưa tồn tại → N/A. Merge do người dùng.

## Completion Summary

- **Pull Request:** PR #8 (`Closes #6`), merged 2026-12-28.
- **Merge commit:** `55b3e09` trên `main`. Ghi chú (Info): PR #8 được merge bằng *merge commit* thay vì *squash* như OVR-12 quy định; không viết lại lịch sử. Ghi bổ sung trong Issue #9 (theo OVR-13, không commit vào nhánh đã merge).
- **Test results:** TC-01…TC-08 PASS; 34 test pass; cấu hình sai FAIL rõ (superuser, thiếu URL, trùng role, DB tắt); không có `NOT RUN`.
- **Acceptance Criteria:** AC-01 (role `mts_runtime` không superuser/CREATEDB/CREATEROLE/REPLICATION/BYPASSRLS), AC-02 (Alembic chạy bằng `mts_owner`), AC-03 đạt.
- **Review PR #8:** người dùng yêu cầu ghi việc xóa volume tạm TC-07 vào HANDOFF (`1da0734`).
- **Vấn đề còn tồn tại:** `mts_runtime` có DML trên `alembic_version` (Low); `mts_app` superuser trên volume cũ (chỉ quản trị).
- **Trạng thái cuối cùng:** Done — PR #8 đã merge (`55b3e09`).
