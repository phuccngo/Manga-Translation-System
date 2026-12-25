# CI/CD & Quality Gates

> CI chỉ phục vụ kiểm soát chất lượng mã nguồn. **Không có deployment / release pipeline.** Triển khai trong Issue P0 "CI quality gates + reports".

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

## 2. GitHub Actions

| Workflow | Trigger | Jobs |
|---|---|---|
| `ci.yml` | pull_request, push `main` | `branch-policy`, `quality`, `tests` (unit/contract/integration với `postgres:18` service), `coverage`, `e2e` (PR) |
| `security.yml` | pull_request, schedule hằng tuần | gitleaks, bandit, semgrep, pip-audit, pip-licenses |
| `perf.yml` | workflow_dispatch, schedule nightly | pytest-benchmark, so với baseline |

`branch-policy`: tên nhánh khớp regex, HANDOFF tồn tại, body PR có `Closes #<id>` đúng id của nhánh, Issue còn open.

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
| Coverage | Hard | ≥ 70% tổng; không giảm > 1%; diff-cover ≥ 80% |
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

File `quality/exceptions.yml`: mỗi mục có `id`, `tool`, `rule`, `path`, `reason`, `approved_by`, `review_by` (ngày). CI cảnh báo khi exception quá hạn.

## 4. Báo cáo & Dashboard

- **GitHub Actions Job Summary** (Markdown): bảng pass/fail/skip, thời gian, coverage, số lỗ hổng, trạng thái gate.
- **Artifacts:** JUnit XML, coverage XML + HTML, SARIF, benchmark JSON.
- **SARIF → GitHub Code Scanning** cho bandit/semgrep.
- **Xu hướng:** lưu JSON tóm tắt mỗi lần chạy trên `main`; dashboard tĩnh (GitHub Pages hoặc artifact HTML) chỉ làm khi số liệu đủ. Không xây hệ thống dashboard riêng.

## 5. Repository settings (người dùng cấu hình)

Ruleset cho `main`: bắt buộc qua PR, bắt buộc các Hard Gate pass, chặn force push, chặn xóa nhánh. Bật squash merge và tự xóa nhánh sau merge.
