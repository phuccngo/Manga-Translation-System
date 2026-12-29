# CI/CD & Quality Gates

> CI chỉ phục vụ kiểm soát chất lượng mã nguồn. **Không có deployment / release pipeline.** Triển khai trong Issue #9 (P0 "CI quality gates + reports").

## 1. Git hooks (`.githooks/`, `git config core.hooksPath .githooks`)

### pre-commit (nhanh, < ~10 s)
- `ruff format --check` và `ruff check` trên file staged.
- Kiểm tra cú pháp (`python -m py_compile`) file staged.
- `gitleaks git --staged` (`protect` đã deprecated trong gitleaks 8.x).
- Chặn commit trực tiếp trên `main`.

### pre-push (tin cậy, có timeout)
- Chặn push lên `main`; kiểm tra tên nhánh theo regex ([DEVELOPMENT.md §3.1](DEVELOPMENT.md#31-đặt-tên-nhánh)); kiểm tra `specs/handoff/ISSUE-{id}.md` tồn tại.
- `pytest -m "unit or contract or (integration and not slow)"`.
- `mypy`, `ruff check`, `lint-imports` (import-linter).
- Đo thời gian từng bước, in rõ bước thất bại, exit code ≠ 0 khi lỗi, timeout tổng (mục tiêu < 3 phút).
- Không được bỏ qua bằng `--no-verify`.

### Output của hook (PR #7 review)
- Hai hook dùng chung `.githooks/lib/steps.sh`: mỗi bước in `==> [tên]`, rồi `PASS|FAIL|TIMEOUT [tên] 1.23 s` (thời gian đến 0,01 s); bước không cần chạy in `SKIP [tên] lý do` (vd. không có file `.py` staged). Hook **không dừng ở bước lỗi đầu tiên** (trừ kiểm tra nhánh/ref) — mọi bước đều báo kết quả, cuối cùng in bảng tổng kết và exit 1 nếu có `FAIL`/`TIMEOUT`:
  ```
  ---------------- pre-push summary ----------------
  PASS     ruff check              0.36 s
  PASS     mypy                    1.84 s
  PASS     lint-imports            1.04 s
  FAIL     pytest                 17.56 s   2 failed, 26 passed
  --------------------------------------------------
  total                           22.23 s   -> FAILED (1 of 4 steps)
  ```
- pre-commit **không chạy test** (dòng cuối nhắc: test do pre-push chạy).
- pre-push chạy pytest với `-v` (từng test `PASSED`/`FAILED`), `--durations=10 --durations-min=0` (10 phase test chậm nhất) và `-ra` (danh sách lỗi cuối); dòng tổng kết pytest được đưa vào bảng. Hết ngân sách `MTS_PREPUSH_TIMEOUT` → bước đang chạy và các bước sau là `TIMEOUT`. Push không có ref nào → `pre-push: nothing to push, checks skipped`.
- **Xem output ở đâu:** chạy `git commit`/`git push` trong terminal thì output hiện trực tiếp. Commit/push bằng VS Code Source Control thì output nằm ở **Output → Git** (khi hook lỗi, VS Code chỉ hiện hộp thoại ngắn — mở "Show Command Output").
- Test tự động: `tests/integration/test_git_hooks.py` (repo git tạm + remote bare, gọi `git commit`/`git push` thật; cần `git` và `gitleaks`).
- **Trong GitHub Actions** (`$GITHUB_STEP_SUMMARY` có giá trị), `step_summary` ghi thêm cùng bảng dạng Markdown vào Job Summary — hook và CI dùng chung một bộ chạy bước (§2). Test hook loại biến này để không ghi nhầm vào summary thật.

## 2. GitHub Actions

| Workflow | Trigger | Jobs |
|---|---|---|
| `pr-policy.yml` | pull_request → `main` (opened, edited, synchronize, reopened) | `branch-policy` |
| `ci.yml` | pull_request → `main`, push `main` | `quality`, `tests` (pytest + coverage + diff-cover) |
| `security.yml` | pull_request → `main`, thứ Hai 03:17 UTC, thủ công | `gitleaks`, `sast` (bandit, semgrep → SARIF), `dependencies` (pip-audit, pip-licenses) |
| `perf.yml` | workflow_dispatch, schedule nightly | pytest-benchmark, so với baseline — **chưa có** (Issue sau) |

- **`branch-policy`** (workflow riêng để sửa body PR chỉ chạy lại check này) — `.github/scripts/branch_policy.py` (stdlib, unit test `tests/unit/test_branch_policy.py`): tên nhánh khớp regex của hook và mô tả ≤ 40 ký tự; `specs/handoff/ISSUE-{id}.md` tồn tại; body PR có `Closes #<id>` đúng id của nhánh và không đóng Issue khác; Issue còn open (`gh issue view`, quyền `issues: read`). **Miễn trừ** (người dùng quyết định, Issue #9): PR của Dependabot — tác giả `dependabot[bot]` **và** nhánh `dependabot/…` — không có Issue/HANDOFF nên không áp các luật này; Job Summary ghi `EXEMPT (Dependabot)`, mọi gate khác vẫn bắt buộc. Lỗi in thành annotation `::error::` và Job Summary. Chạy local: `python .github/scripts/branch_policy.py --event event.json --issue-state OPEN`.
- **`quality`** — `ruff format --check`, `ruff check --output-format=github`, `mypy`, `lint-imports`, qua `.githooks/lib/steps.sh` (chạy hết rồi mới fail).
- **`tests`** — `.github/scripts/make_ci_env.py` sinh `.env` từ `.env.example` (mật khẩu ngẫu nhiên, đã `::add-mask::`), `docker compose up -d --wait` dựng PostgreSQL 18 **bằng chính `compose.yaml` + init script** (role `postgres`/`mts_owner`/`mts_runtime` của Issue #6) thay cho `services:`. Cài gitleaks (cho test hook). `pytest -m "not perf and not e2e" -v --cov` (fail < 70 %), PR thêm `diff-cover --compare-branch=origin/main --fail-under=80`. Artifact `test-reports`: JUnit XML, coverage XML/HTML, diff-cover, log pytest (14 ngày).
- **`gitleaks`** — toàn lịch sử, `--redact`.
- **`sast`** — bandit (`src`, `scripts`, `.github/scripts`, `migrations`) và semgrep (`p/python`, image pin digest, `--metrics=off`) ghi **mọi** mức vào SARIF → GitHub Code Scanning; gate là `.github/scripts/sarif_gate.py --fail-on error` (bandit High = SARIF `error`; semgrep `ERROR`).
- **`dependencies`** — `uv export --all-groups` (có hash) → `pip-audit --require-hashes --disable-pip`: **mọi** lỗ hổng đã biết là fail (pip-audit không có mức severity). Bảng license `pip-licenses --from=classifier` (Informational).
- **Chung** — mọi action pin theo commit SHA (comment ghi version); gitleaks pin version + kiểm SHA-256 (`.github/scripts/install-gitleaks.sh`); `permissions` tối thiểu; `UV_LOCKED=1` (lock phải khớp `pyproject.toml`); `concurrency` hủy lần chạy cũ cùng ref. `if: always()` chỉ dùng cho báo cáo/upload, không cho gate. Kiểm workflow local: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint`.
- **Dependabot** (`.github/dependabot.yml`) — mỗi tuần một PR gộp cho `uv` và một cho `github-actions`.

### Công cụ theo nhóm

| Nhóm | Công cụ |
|---|---|
| Lint / format | ruff |
| Type | mypy (strict với `domain`, `application`) |
| Architecture | import-linter |
| Complexity / maintainability | radon, xenon |
| Duplicate | jscpd |
| Dependency | pip-audit, Dependabot |
| SAST | bandit, semgrep |
| Secret | gitleaks |
| License | pip-licenses |
| Coverage | pytest-cov, diff-cover |
| Performance | pytest-benchmark |

## 3. Quality Gates (ngưỡng ban đầu)

| Gate | Loại | Ngưỡng |
|---|---|---|
| Build / Syntax | Hard | Cài đặt + import thành công |
| Lint / Format | Hard | ruff 0 lỗi |
| Type | Hard | mypy 0 lỗi |
| Architecture | Hard | import-linter 0 vi phạm |
| Tests | Hard | unit, contract, integration pass |
| Coverage | Hard | ≥ 70% tổng; diff-cover ≥ 80% (PR); "không giảm > 1%" cần baseline — chưa áp dụng |
| Secret | Hard | gitleaks 0 phát hiện |
| Dependency / SAST | Hard | 0 lỗ hổng High/Critical chưa có exception |
| Branch policy | Hard | Theo §2 |
| Complexity | Warning | xenon: không có hàm hạng worse than C |
| Duplicate | Warning | jscpd < 5% |
| Performance | Warning | Hồi quy > 20% so baseline |
| E2E | Warning → Hard khi ổn định | |
| Metrics khác | Informational | Thời gian test, số test, xu hướng |

Ngưỡng sẽ được xem lại sau khi có baseline; không nâng quá cao khiến dự án khó phát triển.

Hard Gate không được làm mềm bằng `continue-on-error`, `|| true` hay skip test (OVR-15). Skip mới cần người dùng đồng ý và phải hiện trong Job Summary (số lượng + lý do). Xem [TESTING.md §7](TESTING.md#7-chạy-test-và-báo-cáo-kết-quả-ovr-15).

### Exceptions

File `quality/exceptions.yml`: mỗi mục có `id`, `tool`, `rule`, `path`, `reason`, `approved_by`, `review_by` (ngày). Ngoại lệ chỉ có hiệu lực khi vừa có mục trong file vừa được áp tại chỗ chạy công cụ (`--ignore-vuln` trong `security.yml`, `# nosec`, `# nosemgrep`). Cảnh báo tự động khi exception quá hạn: chưa có (Issue sau).

## 4. Báo cáo & Dashboard

- **GitHub Actions Job Summary** (Markdown): bảng pass/fail/skip + thời gian từng gate (`steps.sh`), số test pass/fail, bảng coverage, diff-cover (PR), kết quả branch-policy, số phát hiện theo mức SARIF, bảng license.
- **Artifacts:** `test-reports` (JUnit XML, coverage XML + HTML, diff-cover, log pytest). SARIF nằm trong Code Scanning; benchmark JSON khi có `perf.yml`.
- **SARIF → GitHub Code Scanning** cho bandit/semgrep.
- **Xu hướng:** lưu JSON tóm tắt mỗi lần chạy trên `main`; dashboard tĩnh (GitHub Pages hoặc artifact HTML) chỉ làm khi số liệu đủ. Không xây hệ thống dashboard riêng.

## 5. Repository settings (người dùng cấu hình)

Ruleset cho `main`: bắt buộc qua PR, bắt buộc các Hard Gate pass, chặn force push, chặn xóa nhánh. Bật squash merge và tự xóa nhánh sau merge.

Status check cần đặt là bắt buộc (tên job): `branch-policy` (PR policy), `quality`, `tests` (CI) và `gitleaks`, `sast`, `dependencies` (Security). Để PR luôn dùng squash, tắt *Allow merge commits* và *Allow rebase merging*.
