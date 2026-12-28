# HANDOFF — ISSUE-5

## Issue information

- **Issue:** Issue #5 `[CHORE] Project scaffold: uv, Python 3.12, src layout, ruff/mypy/pytest, githooks, PostgreSQL + Alembic baseline, import-linter` — https://github.com/phuccngo/Manga-Translation-System/issues/5
- **Branch:** `chore/issue-5-project-scaffold` (tạo từ `main` @ `defe564`)
- **Labels:** chore, priority:high, size:medium, status:in-progress (→ `status:in-review` khi mở PR)
- **Trạng thái:** **Done** — PR #7 merged @ `817cf74` (2026-12-25; Completion Summary ghi trong Issue #6 theo OVR-13)
- **Bắt đầu:** 2026-12-15 (người dùng yêu cầu "bắt đầu tiến hành")

## Objective

Dựng khung dự án chạy được: Python 3.12 qua `uv`, src layout 11 package rỗng, ruff/mypy/pytest/import-linter, cấu hình `.env` + `pydantic-settings`, PostgreSQL 18 qua Docker Compose + Alembic baseline, git hooks cục bộ.

## Scope

Xem Issue #5 (In scope / Out of scope). Tóm tắt out of scope: GitHub Actions, entity/schema nghiệp vụ, branch protection, mọi lệnh xóa volume (`down -v`).

## Acceptance Criteria

- [x] AC-01: `uv sync` thành công trên Python 3.12 (do uv quản lý).
- [x] AC-02: `ruff check`, `ruff format --check`, `mypy`, `lint-imports` cho 0 lỗi.
- [x] AC-03: `pytest -m unit` pass.
- [x] AC-04: `pytest -m integration` pass với PostgreSQL qua `docker compose`; fail rõ ràng khi DB không chạy.
- [x] AC-05: Hook chặn commit lên `main` và chặn tên nhánh sai.
- [x] AC-06: `gitleaks` không phát hiện secret.
- [x] AC-07: Tài liệu cài đặt + OVR-16 cập nhật; HANDOFF ISSUE-3 có Completion Summary đầy đủ.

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
| PostgreSQL chạy qua Docker Compose, không dùng bản cài Windows | **Người dùng (2026-12-15)** | OVR-16 (`specs/REQUIREMENTS.md`) |
| `config.py`/`db.py` ở gốc package, tạm thời | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-16) | Plan, DEVELOPMENT.md §5 |
| Không thêm FastAPI/ML deps trong scaffold | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-16) | Plan |
| Không ADR mới (OVR-16 chỉ đổi cách chạy PostgreSQL; ADR-0002 giữ nguyên) | Plan đã duyệt | Plan |
| Kích hoạt `git config core.hooksPath .githooks` (config cục bộ repo) | **Người dùng cho phép (2026-12-16)** | — |
| URL DB dùng `127.0.0.1` thay `localhost` | Claude, trong phạm vi (OVR-14): `localhost` thử `::1` trước, mỗi kết nối chờ ~2 s (integration 10.07 s → 1.72 s) | `.env.example`, commit `b78fe4c` |
| Bỏ `env_file: .env` trong `compose.yaml`; container chỉ nhận `POSTGRES_*` | Claude, self-review (Medium): tránh lộ secret khác của `.env` vào container | commit `14998b5` |
| Kiểm tra kết nối DB nằm trong thân test (không ở fixture) để kết quả là `FAILED` (không phải `ERROR`), mật khẩu bị che | Claude, trong phạm vi NFR-02 | `tests/integration/test_db_smoke.py` |
| `create_db_engine(..., poolclass=)` thay vì thay pool bằng thuộc tính private trong `migrations/env.py` | Claude, self-review | `src/manga_translation/db.py` |
| Hook pre-commit dùng `gitleaks git --staged` (`protect` deprecated) | Plan; cập nhật CI-CD.md §1 | `docs/CI-CD.md` |

Lệch nhỏ so với plan (không ảnh hưởng phạm vi/AC): test hook bằng repo tạm trong scratchpad + chạy script với stdin giả lập thay vì biến môi trường override tên nhánh (biến override sẽ là đường bypass hook).

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #3; đồng bộ `main` @ `defe564`.
- [x] Tạo Issue #5.
- [x] Chuyển Issue #5 sang In Progress (2026-12-16), tạo nhánh `chore/issue-5-project-scaffold` từ `main` @ `defe564`.
- [x] Commit HANDOFF này, push nhánh, lưu plan vào body Issue #5.
- [x] `APPROVE PLAN` (người dùng, 2026-12-16).
- [x] `START IMPLEMENTATION` (người dùng, 2026-12-16).
- [x] Bước 1–3: uv project, layout, ruff/mypy/pytest/import-linter.
- [x] Bước 4–6: Settings, compose + init script, Alembic baseline, unit + integration test.
- [x] Bước 7: git hooks, `.gitattributes`; `core.hooksPath` đã kích hoạt (người dùng cho phép).
- [x] Bước 8: tài liệu, OVR-16, Completion Summary ISSUE-3.
- [x] Self-review toàn diff; sửa 2 vấn đề phát sinh trong phạm vi (`b78fe4c`, `14998b5`); tạo Issue #6 (Backlog) cho vấn đề ngoài phạm vi.
- [x] Finalize HANDOFF (`ba3affa`) → mở PR #7.
- [x] Xử lý góp ý review PR #7: kết quả và thời gian từng bước trong hook (xem mục Review feedback).

## Files changed

- Mới: `pyproject.toml`, `uv.lock`, `.python-version`, `.gitattributes`, `.githooks/pre-commit`, `.githooks/pre-push`, `compose.yaml`, `docker/postgres/initdb/01-create-test-db.sql`, `alembic.ini`, `migrations/{README,env.py,script.py.mako,versions/0001_baseline.py}`, `src/manga_translation/` (`__init__.py`, `py.typed`, `config.py`, `db.py`, 11 package `__init__.py`), `tests/` (`unit/test_packages.py`, `unit/test_config.py`, `integration/test_db_smoke.py`), `specs/handoff/ISSUE-5.md`.
- Sửa: `.env.example`, `README.md`, `docs/ARCHITECTURE.md` §1, `docs/CI-CD.md` §1, `docs/DEVELOPMENT.md` §5, `docs/TESTING.md` (đầu trang, §3), `specs/REQUIREMENTS.md` (OVR-16), `specs/handoff/ISSUE-3.md` (Completion Summary).
- Review PR #7: mới `.githooks/lib/steps.sh`, `tests/integration/test_git_hooks.py`; sửa `.githooks/pre-commit`, `.githooks/pre-push`, `.gitattributes` (`.githooks/**`), `docs/CI-CD.md` §1, `docs/DEVELOPMENT.md` §5, HANDOFF này.
- Cục bộ, không commit: `.env` (mật khẩu ngẫu nhiên, gitignored), `.venv/`, volume Docker `manga-translation_mts_pgdata`, `git config core.hooksPath .githooks`.

## Commits

| Commit | Nội dung |
|---|---|
| `4a9d4a5` | docs: add ISSUE-5 handoff with implementation plan |
| `66ecf7d` | docs: record plan approval in ISSUE-5 handoff |
| `e3bb46d` | chore: add uv project, src layout and quality tooling |
| `2575f80` | chore: add settings, docker compose postgres and alembic baseline |
| `1cf823d` | test: add unit and integration smoke tests |
| `abf7272` | chore: add git hooks |
| `37a681b` | docs: document local setup and OVR-16; complete ISSUE-3 summary |
| `b78fe4c` | fix: use 127.0.0.1 in example database URLs |
| `14998b5` | fix: pass only POSTGRES_* variables to the database container |
| `ba3affa` | docs: finalize ISSUE-5 handoff |
| `885eec7` | chore: show per-step results and timings in git hooks (review PR #7) |
| `2500064` | test: add integration tests for git hooks (review PR #7) |
| (commit này) | docs: document hook output; update ISSUE-5 handoff for PR #7 review |

## Tests & results

Chạy ngày 2026-12-16 trên Windows 11, Python 3.12.16 (uv), Docker 29.0.1, PostgreSQL 18.7 (container), gitleaks 8.30.1.

| TC | Lệnh | Kết quả |
|---|---|---|
| AC-01 | `uv python install 3.12`; `uv sync`; `uv sync --locked` | **PASS** (3.12.16; 33 package, lock khớp) |
| TC-01/02/03 | `uv run pytest -m unit` | **PASS** — 19 passed |
| TC-04 | `docker compose up -d --wait` → `uv run pytest -m integration` | **PASS** — 2 passed (1.56–1.72 s); `alembic upgrade head` trên DB chính → `0001_baseline (head)` |
| TC-05 | `docker compose stop postgres` → `uv run pytest -m integration` → `docker compose start postgres` | **PASS** — 2 **FAILED** như kỳ vọng, exit 1, thông báo "Cannot connect … Start PostgreSQL with `docker compose up -d --wait`", mật khẩu hiển thị `***`; sau khi start lại: 2 passed |
| TC-06 | thêm import vi phạm tạm (không commit) → `uv run lint-imports` | **PASS** — `ocr→translation`, `domain→jobs`, `web→storage`, `ingestion→application` đều bị báo BROKEN; hoàn tác → 4 kept, 0 broken |
| TC-07 | pre-commit trong repo tạm: commit trên `main`, nhánh `my-branch`, nhánh hợp lệ, file có secret giả | **PASS** — exit 1 / 1 / 0 / 1 đúng kỳ vọng; file `.py` sai format, sai cú pháp → exit 1; file đúng → exit 0 |
| TC-08 | pre-push với stdin giả lập: push `main`, `HEAD:main`, tên sai, prefix sai, thiếu HANDOFF, push rỗng; `MTS_PREPUSH_TIMEOUT=1` | **PASS** — exit 1 ×5, 0; timeout → exit 1 "total time budget … exhausted" |
| TC-08 (thật) | `git push` với hook đã kích hoạt | **PASS** — ruff, mypy, lint-imports, pytest (21 passed) ok, tổng 8 s |
| TC-09 | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, `uv run lint-imports` | **PASS** — 0 lỗi; mypy "no issues found in 22 source files"; 4 contracts kept |
| TC-10 | `gitleaks git --no-banner --redact --log-opts="origin/main..HEAD"` | **PASS** — no leaks found (~115 KB) |
| Full | `uv run pytest` | **PASS** — 21 passed |

Không có `NOT RUN`.

### Sau góp ý review PR #7 (chạy 2026-12-25, cùng môi trường)

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-07/08 (tự động) | `uv run pytest tests/integration/test_git_hooks.py -v` | **PASS** — 7 passed (commit trên `main`, nhánh sai, nhánh hợp lệ có SKIP/PASS + thời gian + bảng; push `main`, tên sai, thiếu HANDOFF, push rỗng) |
| pre-commit thật, file `.py` sai format | `git commit` (test file chưa `ruff format`) | **PASS** — bảng `FAIL ruff format --check`, `FAIL ruff check` (dòng > 100), `PASS py_compile`, `PASS gitleaks`, `-> FAILED (2 of 4 steps)`, commit bị chặn |
| pre-commit thật, hợp lệ | `git commit` cho `885eec7` (không `.py`), `2500064` (`.py`) | **PASS** — 3 SKIP + PASS gitleaks; 4 PASS, có thời gian từng bước |
| pre-push, DB chạy | gọi `.githooks/pre-push` với stdin giả lập ref nhánh | **PASS** — 4 PASS, pytest `-v` liệt kê 28 test, "slowest 10 durations", bảng `PASS pytest 13.27 s 28 passed`, exit 0 |
| pre-push, DB tắt | `docker compose stop postgres` → như trên → `docker compose start postgres` | **PASS** — chạy đủ 4 bước, `FAIL pytest 17.56 s 2 failed, 26 passed`, `-> FAILED (1 of 4 steps)`, exit 1 |
| pre-push, timeout | `MTS_PREPUSH_TIMEOUT=1` | **PASS** — `TIMEOUT mypy`, `lint-imports`/`pytest` "not started: budget exhausted", exit 1 |
| pre-push, push rỗng | stdin rỗng | **PASS** — `pre-push: nothing to push, checks skipped`, exit 0 |
| TC-09 | `uv run ruff check`, `ruff format --check`, `mypy`, `lint-imports` | **PASS** — 0 lỗi; mypy 23 source files; 4 contracts kept |
| Full | `uv run pytest` (trong pre-push) | **PASS** — 28 passed |
| TC-10 | `gitleaks git --no-banner --redact --log-opts="origin/main..HEAD"` | **PASS** — 12 commits, no leaks found |
| pre-push qua `git push` thật | push các commit review | Kết quả ghi ở PR #7 (chạy sau commit này) |

Không có `NOT RUN`. `shellcheck` không có trên máy — không dùng làm tiêu chí; đã kiểm `sh -n` cho 3 script.

## Review feedback (PR #7)

- **Yêu cầu người dùng (2026-12-25):** khi chạy hook không thấy kết quả test; muốn terminal hiện rõ phần nào pass/fail và thời gian từng phần.
- **Nguyên nhân:** commit/push từ VS Code UI → output chỉ ở Output → Git; pre-commit không chạy test (thiết kế); pre-push dừng ở bước lỗi đầu tiên, `pytest -q` chỉ in dấu chấm, thời gian theo giây nguyên, không có bảng tổng kết; push rỗng thoát im lặng.
- **Quyết định của người dùng:** pre-commit vẫn **không** chạy test (chỉ in rõ từng bước + thời gian); làm trong PR #7 như góp ý review (trong phạm vi Issue #5: hook là AC-05 / Bước 7).
- **Thay đổi:** `.githooks/lib/steps.sh` (PASS/FAIL/SKIP/TIMEOUT, thời gian ms, không dừng ở bước lỗi, bảng tổng kết ASCII); pre-push pytest `-v --durations=10 --durations-min=0`, dòng tổng kết pytest vào bảng; thông báo push rỗng; `.gitattributes` `.githooks/**`; test tự động `tests/integration/test_git_hooks.py`; tài liệu CI-CD.md §1, DEVELOPMENT.md §5.
- **Lưu ý:** hook vẫn dừng ngay ở kiểm tra nhánh/ref (điều kiện tiên quyết). Thời gian từng bước có ~0,2 s chi phí khởi động `uv run`/`date` trên Windows.

## Self-review

Review toàn diff `origin/main..HEAD` (đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, bảo trì, test, ranh giới module):

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Medium | `compose.yaml` `env_file: .env` đưa mọi biến (gồm secret tương lai) vào container | Sửa — `14998b5` |
| Medium | `localhost` → mỗi kết nối DB chậm ~2 s trên Windows | Sửa — `b78fe4c` |
| Low | pre-commit chạy ruff trên bản working tree của file staged, không phải nội dung staged (khác nhau khi stage một phần) | Chấp nhận cho hook nhanh; CI (Issue riêng) kiểm lại trên commit |
| Low | App dùng role superuser của container | Ngoài phạm vi → Issue #6 (Backlog) |
| Info | `alembic.ini` giữ phần lớn template mặc định | Giữ, dễ đối chiếu tài liệu Alembic |
| Info | Git cảnh báo LF→CRLF (`core.autocrlf`) với file thường; hooks được ép LF qua `.gitattributes` (đã kiểm `i/lf w/lf`) | Không ảnh hưởng |

| Low | Review PR #7: `timeout` dừng `uv run` nhưng tiến trình con (vd. mypy) trên Windows có thể chạy tiếp tới khi xong | Chấp nhận — như trước thay đổi; chỉ xảy ra khi hết ngân sách |
| Info | Review PR #7: test hook lọc mọi biến `GIT_*` để không ghi nhầm vào repo thật khi pytest chạy trong hook | Đã làm |

Không còn Critical/High.

## Open issues

- PR #4 (Issue #3) được merge bằng merge commit thay vì squash (OVR-12) — Info, không sửa lịch sử; đã ghi vào Completion Summary ISSUE-3.
- Nhánh `docs/issue-1-discovery-foundation` và `docs/issue-3-workflow-rules` còn trên remote — người dùng tự quyết.
- Issue #6 (Backlog): role PostgreSQL least-privilege cho ứng dụng — xử lý sau khi Issue #5 merge.

## Blockers & risks

- Không có blocker.
- pre-push cần PostgreSQL đang chạy (integration); DB tắt → push bị chặn với thông báo rõ.

## Remaining work

Không còn (trong phạm vi Issue #5). Người dùng review và merge PR.

## Next step

Người dùng review PR, merge bằng **squash** (OVR-12). Sau merge: ghi PR/merge commit vào Completion Summary ở Issue kế tiếp (OVR-13), chọn Issue Ready tiếp theo (vd. "CI quality gates" hoặc Issue #6).

## Definition of Done

Theo Issue #5. Mọi AC đạt; test đã chạy (bảng trên); self-review xong; tài liệu + HANDOFF cập nhật. CI chưa tồn tại → "GitHub Actions CI đạt Hard Gates" là N/A. Merge do người dùng.

## Completion Summary

- **Pull Request:** PR #7 (`Closes #5`), merged 2026-12-25.
- **Merge commit:** `817cf74` trên `main`. Ghi chú (Info): PR #7 được merge bằng *merge commit* thay vì *squash* như OVR-12 quy định; không viết lại lịch sử. Ghi bổ sung trong Issue #6 (theo OVR-13, không commit vào nhánh đã merge).
- **Test results:** AC-01, TC-01…TC-10 PASS; sau review PR #7: 28 test pass, hook kiểm thủ công PASS/FAIL/TIMEOUT/push rỗng; không có `NOT RUN`.
- **Review PR #7:** hook in kết quả + thời gian từng bước và bảng tổng kết (`885eec7`, `2500064`, `bd5e634`).
- **Acceptance Criteria:** AC-01…AC-07 đạt.
- **Vấn đề còn tồn tại:** Issue #6 (least-privilege DB role, đang xử lý); pre-commit kiểm working tree thay vì nội dung staged (Low).
- **Trạng thái cuối cùng:** Done — PR #7 đã merge (`817cf74`).
