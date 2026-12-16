# HANDOFF — ISSUE-5

## Issue information

- **Issue:** Issue #5 `[CHORE] Project scaffold: uv, Python 3.12, src layout, ruff/mypy/pytest, githooks, PostgreSQL + Alembic baseline, import-linter` — https://github.com/phuccngo/Manga-Translation-System/issues/5
- **Branch:** `chore/issue-5-project-scaffold` (tạo từ `main` @ `defe564`)
- **Labels:** chore, priority:high, size:medium, status:in-progress
- **Trạng thái:** **Plan approved (2026-12-16) — chờ `START IMPLEMENTATION`**
- **Bắt đầu:** 2026-12-15 (người dùng yêu cầu "bắt đầu tiến hành")

## Objective

Dựng khung dự án chạy được: Python 3.12 qua `uv`, src layout 11 package rỗng, ruff/mypy/pytest/import-linter, cấu hình `.env` + `pydantic-settings`, PostgreSQL 18 qua Docker Compose + Alembic baseline, git hooks cục bộ.

## Scope

Xem Issue #5 (In scope / Out of scope). Tóm tắt out of scope: GitHub Actions, entity/schema nghiệp vụ, branch protection, mọi lệnh xóa volume (`down -v`).

## Acceptance Criteria

- [ ] AC-01: `uv sync` thành công trên Python 3.12 (do uv quản lý).
- [ ] AC-02: `ruff check`, `ruff format --check`, `mypy`, `lint-imports` cho 0 lỗi.
- [ ] AC-03: `pytest -m unit` pass.
- [ ] AC-04: `pytest -m integration` pass với PostgreSQL qua `docker compose`; fail rõ ràng khi DB không chạy.
- [ ] AC-05: Hook chặn commit lên `main` và chặn tên nhánh sai.
- [ ] AC-06: `gitleaks` không phát hiện secret.
- [ ] AC-07: Tài liệu cài đặt + OVR-16 cập nhật; HANDOFF ISSUE-3 có Completion Summary đầy đủ.

## Technical design (Implementation Plan — đã duyệt 2026-12-16)

### Bước 1 — Python & dự án uv
- `uv python install 3.12` (bản do uv quản lý; không đụng Python 3.14/3.10 hệ thống).
- `pyproject.toml`: name `manga-translation`, `requires-python = ">=3.12,<3.13"`, build backend `hatchling`, package `src/manga_translation`.
  - Runtime deps: `pydantic>=2`, `pydantic-settings>=2`, `sqlalchemy>=2.0`, `psycopg[binary]>=3.2`, `alembic>=1.13`.
  - Dev group (`[dependency-groups] dev`): `ruff`, `mypy`, `pytest`, `import-linter`.
  - FastAPI/HTMX, httpx, ONNX… **không** thêm (để Issue nghiệp vụ tương ứng).
- `.python-version` = `3.12`; `uv lock` → commit `uv.lock`.

### Bước 2 — Layout
```
src/manga_translation/__init__.py
src/manga_translation/{domain,ingestion,storage,ocr,context,translation,imaging,output,jobs,application,web}/__init__.py
src/manga_translation/config.py        # Settings (pydantic-settings)
src/manga_translation/db.py            # create_engine từ Settings (infrastructure tối thiểu)
migrations/ (alembic env.py, script.py.mako, versions/0001_baseline.py)
alembic.ini
tests/unit/, tests/integration/, tests/conftest.py
```
- `config.py`/`db.py` đặt ở gốc package (không thuộc module nghiệp vụ). Vị trí lâu dài của tầng infrastructure DB sẽ quyết định ở Issue job engine; ghi vào Decisions.

### Bước 3 — Công cụ chất lượng (cấu hình trong `pyproject.toml`)
- **ruff:** `target-version = "py312"`, `line-length = 100`, rule set `E,F,W,I,B,UP,SIM,RUF`; `ruff format`.
- **mypy:** `python_version = "3.12"`, `files = ["src", "tests"]`, cấu hình chung ở mức `check_untyped_defs`; override `strict = true` cho `manga_translation.domain.*`, `manga_translation.application.*`; plugin `pydantic.mypy`.
- **pytest:** `testpaths = ["tests"]`, `--strict-markers`, markers `unit, contract, integration, e2e, regression, perf, slow`.
- **import-linter** (`[tool.importlinter]`, root `manga_translation`):
  1. `forbidden`: `domain` không import module nào khác trong dự án.
  2. `independence`: `ingestion, storage, ocr, context, translation, imaging, output, jobs`.
  3. `forbidden`: `web` không import `ingestion, storage, ocr, context, translation, imaging, output, jobs` (được dùng `application` và kiểu DTO trong `domain`).
  4. `layers`: `web` → `application` → (8 module nghiệp vụ) → `domain`; chỉ `web` được import `application`.
  - Kiểm chứng contract bằng một import vi phạm tạm thời (không commit) → `lint-imports` phải báo lỗi (TC-06).

### Bước 4 — Cấu hình
- `Settings(BaseSettings)`: `database_url: PostgresDsn` (bắt buộc), `test_database_url` (tùy chọn), `env_file=".env"`, `extra="ignore"`. Thiếu `DATABASE_URL` → `ValidationError`.
- `.env.example` (đã có) bổ sung: `POSTGRES_USER=mts_app`, `POSTGRES_PASSWORD=CHANGE_ME`, `POSTGRES_DB=manga_translation`, `POSTGRES_PORT=5432` (ghi chú đổi 5433 nếu trùng bản cài Windows); `DATABASE_URL`/`TEST_DATABASE_URL` dùng cùng cổng.
- `.gitignore` đã có `.env`, `data/`, `cache/` — chỉ kiểm tra, không đổi nếu đủ.

### Bước 5 — PostgreSQL qua Docker Compose
- `compose.yaml`: service `postgres`, image `postgres:18`, `env_file: .env`, port `127.0.0.1:${POSTGRES_PORT:-5432}:5432`, named volume `mts_pgdata`, healthcheck `pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}`.
  - Lưu ý postgres:18 đổi đường dẫn dữ liệu mặc định sang `/var/lib/postgresql/18/docker` — mount volume vào `/var/lib/postgresql` theo khuyến nghị của image (kiểm chứng khi chạy).
- `docker/postgres/initdb/01-create-test-db.sql`: `CREATE DATABASE manga_translation_test;` (chạy một lần khi volume mới).
- Không có lệnh `down -v` trong tài liệu mặc định.

### Bước 6 — Alembic baseline + smoke test
- `alembic init migrations`; `env.py` lấy URL từ `Settings` (không hardcode trong `alembic.ini`); cho phép override URL bằng `-x db_url=` hoặc biến môi trường để test dùng `TEST_DATABASE_URL`.
- `versions/0001_baseline.py`: revision rỗng.
- Integration test (`tests/integration/test_db_smoke.py`, marker `integration`): chạy `alembic upgrade head` lên `TEST_DATABASE_URL`, rồi `SELECT 1`. DB không chạy → lỗi kết nối nêu rõ "chạy `docker compose up -d --wait`" → **FAIL** (không skip).
- Unit test: import tất cả package (TC-01); Settings thiếu/có `DATABASE_URL` (TC-02, TC-03) dùng `monkeypatch` + `_env_file=None`.

### Bước 7 — Git hooks (`.githooks/`, LF, chạy bằng `sh` của Git for Windows)
- `pre-commit`: chặn khi nhánh là `main`; `uv run ruff format --check` + `uv run ruff check` trên file `.py` staged; `uv run python -m py_compile` file staged; `gitleaks git --staged` (gitleaks 8.30: `protect` đã deprecated → dùng `gitleaks git --staged`, kiểm chứng khi chạy).
- `pre-push`: chặn push `main`; kiểm tra tên nhánh theo regex DEVELOPMENT.md §3.1; kiểm tra `specs/handoff/ISSUE-{id}.md` tồn tại; `pytest -m "unit or contract or (integration and not slow)"`, `mypy`, `ruff check`, `lint-imports`; đo thời gian, in bước lỗi, exit ≠ 0, timeout tổng.
- `.gitattributes`: `*.sh`, `.githooks/*` → `eol=lf`.
- Kích hoạt: `git config core.hooksPath .githooks` (config cục bộ repo — cần người dùng cho phép chạy, hoặc người dùng tự chạy).
- Test hook (TC-07, TC-08): chạy script trực tiếp với tên nhánh giả lập (biến môi trường cho test, ví dụ truyền branch qua tham số) để kiểm exit code — không tạo commit thật trên `main`.

### Bước 8 — Tài liệu
- README: mục "Cài đặt" (uv, `uv python install 3.12`, `uv sync`, `cp .env.example .env`, `docker compose up -d --wait`, `git config core.hooksPath .githooks`, `uv run pytest`).
- DEVELOPMENT.md: mục cài đặt local + `psql` qua `docker compose exec postgres psql -U mts_app -d manga_translation`.
- TESTING.md §3: cách khởi động DB cho integration.
- ARCHITECTURE.md §1: dòng Database → "PostgreSQL 18 chạy qua Docker Compose (OVR-16)".
- REQUIREMENTS.md: thêm OVR-16 (PostgreSQL qua Docker Compose, chỉ bind localhost, không xóa volume trong hướng dẫn mặc định).
- `specs/handoff/ISSUE-3.md` Completion Summary: PR #4, merge commit `defe564`, ghi chú merge commit thay vì squash (Info).
- Không cần ADR mới: OVR-16 chỉ thay cách chạy PostgreSQL, ADR-0002 (chọn PostgreSQL) giữ nguyên. Nếu người dùng muốn ADR → thêm.

### Commit dự kiến (Conventional Commits, `Refs #5`)
1. `docs: add ISSUE-5 handoff` (plan)
2. `chore: add uv project, src layout and quality tooling`
3. `chore: add settings, docker compose postgres and alembic baseline`
4. `test: add unit and integration smoke tests`
5. `chore: add git hooks`
6. `docs: document local setup and OVR-16; complete ISSUE-3 summary`
7. `docs: finalize ISSUE-5 handoff` (commit cuối trước PR)

## Test strategy

| TC | Nội dung | Lệnh |
|---|---|---|
| TC-01 | Import mọi package | `uv run pytest -m unit` |
| TC-02/03 | Settings thiếu/có `DATABASE_URL` | `uv run pytest -m unit` |
| TC-04 | `alembic upgrade head` + `SELECT 1` | `docker compose up -d --wait` → `uv run pytest -m integration` |
| TC-05 | DB không chạy → FAIL rõ ràng | `docker compose stop postgres` → `uv run pytest -m integration` (kỳ vọng FAIL) → `docker compose start postgres` |
| TC-06 | import-linter bắt vi phạm | thêm import vi phạm tạm (không commit) → `uv run lint-imports` báo lỗi → hoàn tác |
| TC-07 | pre-commit chặn `main` | chạy hook với branch giả lập |
| TC-08 | pre-push chặn tên nhánh sai / thiếu HANDOFF | chạy hook với branch giả lập |
| TC-09 | Lint/format/type | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` |
| TC-10 | Secret | `gitleaks git --log-opts="origin/main..HEAD"` |

## Decisions

| Quyết định | Nguồn | Ghi tại |
|---|---|---|
| Python 3.12 qua `uv python install` (không cài hệ thống) | Người dùng (2026-12-15) | Plan |
| PostgreSQL chạy qua Docker Compose, không dùng bản cài Windows | **Người dùng (2026-12-15)** | OVR-16 (sẽ thêm) |
| `config.py`/`db.py` ở gốc package, tạm thời | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-16) | Plan |
| Không thêm FastAPI/ML deps trong scaffold | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-16) | Plan |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #3; đồng bộ `main` @ `defe564`.
- [x] Tạo Issue #5.
- [x] Chuyển Issue #5 sang In Progress (2026-12-16), tạo nhánh `chore/issue-5-project-scaffold` từ `main` @ `defe564`.
- [x] Commit HANDOFF này, push nhánh, lưu plan vào body Issue #5.
- [x] `APPROVE PLAN` (người dùng, 2026-12-16).
- [ ] `START IMPLEMENTATION`.

## Files changed

(chưa có)

## Commits

(chưa có)

## Tests & results

(chưa chạy)

## Self-review

(chưa có)

## Open issues

- PR #4 (Issue #3) được merge bằng merge commit thay vì squash (OVR-12) — Info, không sửa lịch sử.
- Nhánh `docs/issue-1-discovery-foundation` và `docs/issue-3-workflow-rules` còn trên remote — người dùng tự quyết.

## Blockers & risks

- Trùng cổng 5432 với PostgreSQL cài trên Windows → `POSTGRES_PORT`.
- Wheel `psycopg[binary]` trên Windows/Python 3.12 — có sẵn, kiểm chứng khi `uv sync`.
- Hook shell trên Windows: line ending LF qua `.gitattributes`.
- `git config core.hooksPath` cần người dùng cho phép (config cục bộ repo).

## Remaining work

Toàn bộ Implementation Plan.

## Next step

Chờ người dùng gửi `START IMPLEMENTATION`, sau đó bắt đầu Bước 1.

## Definition of Done

Theo Issue #5. CI chưa tồn tại → "GitHub Actions CI đạt Hard Gates" là N/A.

## Completion Summary

- **Pull Request:**
- **Merge commit:**
- **Test results:**
- **Acceptance Criteria:**
- **Vấn đề còn tồn tại:**
- **Trạng thái cuối cùng:**
