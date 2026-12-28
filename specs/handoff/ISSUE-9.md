# HANDOFF — ISSUE-9

## Issue information

- **Issue:** Issue #9 `[CHORE] CI quality gates: GitHub Actions ci.yml + security.yml with Job Summary` — https://github.com/phuccngo/Manga-Translation-System/issues/9
- **Branch:** `chore/issue-9-ci-quality-gates` (tạo từ `main` @ `55b3e09`)
- **Labels:** chore, priority:high, size:medium, status:in-progress
- **Trạng thái:** **In Progress — plan đã duyệt (2026-12-28), chờ `START IMPLEMENTATION`**
- **Bắt đầu:** 2026-12-28 (người dùng đồng ý plan "Đóng Issue #6 và bắt đầu Issue kế tiếp (CI quality gates)")

## Objective

Mọi PR và mọi push lên `main` chạy các Hard Quality Gate trên GitHub Actions và báo kết quả trong Job Summary.

## Scope

- **In scope:** `ci.yml` (branch-policy, quality, tests + coverage, Job Summary, artifacts); `security.yml` (gitleaks, bandit, pip-audit, semgrep, pip-licenses, SARIF); `dependabot.yml`; cập nhật `docs/CI-CD.md`/`docs/TESTING.md` nếu triển khai khác thiết kế.
- **Out of scope:** `perf.yml`, e2e, xenon/jscpd, dashboard xu hướng, gate "coverage không giảm > 1%" (cần baseline), tự động hóa `quality/exceptions.yml`, ruleset/branch protection (người dùng cấu hình, CI-CD.md §5).

## Acceptance Criteria

- [ ] AC-01: CI chạy trên mọi PR và push `main`; Job Summary hiện kết quả + thời gian từng gate.
- [ ] AC-02: Hard Gate fail → job fail; không `continue-on-error`, `|| true`, không skip test (OVR-15).
- [ ] AC-03: Integration test chạy trong CI trên PostgreSQL 18 với các role quyền tối thiểu của Issue #6.
- [ ] AC-04: `branch-policy` từ chối tên nhánh sai, thiếu HANDOFF, hoặc body PR không có `Closes #<id của nhánh>`.
- [ ] AC-05: `security.yml` báo gitleaks, bandit, pip-audit, semgrep và fail khi vượt ngưỡng CI-CD.md §3.

## Bối cảnh

- Gate hiện chỉ chạy trong git hook cục bộ (Issue #5) — bỏ qua được, không chạy trên GitHub.
- Repo **public** → GitHub Code Scanning (SARIF) dùng được miễn phí.
- Máy local không có `act`/`actionlint`; có Docker, gitleaks 8.30.1, uv.

## Technical design (Implementation Plan — đã duyệt 2026-12-28)

### Bước 1 — Dependency & cấu hình
- Dev group thêm `pytest-cov`, `diff-cover` (cần cho local và CI).
- Group mới `security`: `bandit[sarif]`, `pip-audit`, `pip-licenses` (CI cài bằng `uv sync --locked --group security`; không ép mọi dev cài). semgrep **không** vào lock (không hỗ trợ Windows) → chạy bằng image `semgrep/semgrep` pin digest.
- `[tool.coverage]` trong `pyproject.toml`: `source = ["manga_translation"]`, `branch = true`, report `fail_under = 70`, `show_missing`.

### Bước 2 — Job Summary dùng lại `.githooks/lib/steps.sh`
- Mở rộng `steps.sh`: khi có `$GITHUB_STEP_SUMMARY`, ghi thêm bảng Markdown (gate, kết quả, thời gian, ghi chú); hành vi trong terminal giữ nguyên. Một nguồn duy nhất cho logic PASS/FAIL/thời gian giữa hook và CI.
- Test: mở rộng `tests/integration/test_git_hooks.py` (hoặc test riêng cho `steps.sh`) kiểm tra file summary được ghi khi đặt biến.

### Bước 3 — `branch-policy` bằng Python có unit test
- `.github/scripts/branch_policy.py` (stdlib, không import `manga_translation`): hàm thuần `check(branch, pr_body, handoff_exists, issue_state) -> list[str]`; CLI đọc `GITHUB_HEAD_REF`, body PR từ event payload (`GITHUB_EVENT_PATH`), trạng thái Issue qua `gh issue view` (token `GITHUB_TOKEN`, quyền `issues: read`).
- Luật: regex nhánh giống hooks; `specs/handoff/ISSUE-{id}.md` tồn tại; body có `Closes #{id}` đúng id nhánh; Issue còn open.
- Unit test `tests/unit/test_branch_policy.py` (tên sai, prefix sai, thiếu HANDOFF, thiếu/sai `Closes`, Issue đóng, hợp lệ). Thêm `.github/scripts` vào `mypy`/`ruff`.

### Bước 4 — `.github/workflows/ci.yml`
- Trigger: `pull_request` (vào `main`), `push` `main`. `concurrency` theo ref, cancel bản cũ. `permissions: contents: read` (+ `issues: read`, `pull-requests: read` cho branch-policy).
- Mọi action pin theo **commit SHA** (comment ghi version); `astral-sh/setup-uv` với cache; Python 3.12 do uv cài; `uv sync --locked`.
- Job `branch-policy` (chỉ PR): chạy script Bước 3.
- Job `quality`: ruff format --check, ruff check, mypy, lint-imports qua `steps.sh` (chạy hết rồi mới fail, như pre-push).
- Job `tests`:
  - Sinh `.env` từ `.env.example` với mật khẩu ngẫu nhiên (`secrets.token_hex`), `::add-mask::` từng mật khẩu.
  - `docker compose up -d --wait` → dùng đúng `compose.yaml` + init `01`/`02-roles.sh` (role `postgres`/`mts_owner`/`mts_runtime`) → AC-03, đồng thời kiểm đường khởi tạo volume mới.
  - Cài gitleaks (release pin version + kiểm SHA-256) vì `test_git_hooks.py` cần; `git config user.*` cục bộ nếu test cần.
  - `uv run pytest -m "unit or contract or integration" --junitxml=… --cov --cov-report=xml --cov-report=html` (fail < 70%).
  - PR: `diff-cover coverage.xml --compare-branch=origin/main --fail-under=80` (checkout `fetch-depth: 0`).
  - Summary: số test pass/fail/skip, coverage %, diff-cover; artifact JUnit XML + coverage XML/HTML (`if: always()` chỉ cho upload/summary, không cho gate).

### Bước 5 — `.github/workflows/security.yml`
- Trigger: `pull_request`, `schedule` hằng tuần, `workflow_dispatch`. `permissions: contents: read, security-events: write`.
- gitleaks: toàn lịch sử (`fetch-depth: 0`), `--redact`; Hard.
- bandit: `-r src` (+ `.github/scripts`), fail ở severity **High**; SARIF → `github/codeql-action/upload-sarif`.
- semgrep: image pin digest, `semgrep scan --config p/python --error --severity ERROR`, SARIF upload; Hard.
- pip-audit: audit `uv export --locked` (requirements có hash); pip-audit không có severity → **mọi** lỗ hổng là fail; ngoại lệ chỉ qua `--ignore-vuln` có ghi lý do trong `quality/exceptions.yml` (tạo file rỗng có schema comment).
- pip-licenses: bảng Markdown vào Summary, Informational (không fail).

### Bước 6 — `.github/dependabot.yml`
- Ecosystem `uv` (root) và `github-actions`, weekly, nhãn `chore`.

### Bước 7 — Tài liệu
- `docs/CI-CD.md` §1–§4: cách CI dựng DB (compose), Job Summary dùng chung `steps.sh`, quy tắc pip-audit/exceptions, cách đọc artifact. `docs/TESTING.md` §3 (CI dùng compose thay `services:`). Ghi Decisions; không cần ADR (thiết kế CI đã có trong CI-CD.md).

### Commit dự kiến (`Refs #9`)
1. `docs: add ISSUE-9 handoff with implementation plan; record Issue #6 merge`
2. `chore: add coverage and security tool dependencies`
3. `chore: write CI job summaries from shared step runner`
4. `feat: add branch policy check for pull requests` (+ unit test)
5. `ci: add quality and test workflow`
6. `ci: add security workflow and dependabot`
7. `docs: document CI workflows`
8. `docs: finalize ISSUE-9 handoff`

## Test strategy

| TC | Nội dung | Cách kiểm |
|---|---|---|
| TC-01 | Lint/type/import, unit | `uv run ruff check`, `ruff format --check`, `mypy`, `lint-imports`, `pytest -m unit` |
| TC-02 | branch-policy (AC-04) | unit test các ca sai/đúng; chạy CLI với event payload giả lập |
| TC-03 | Summary từ `steps.sh` | test tự động với `GITHUB_STEP_SUMMARY` trỏ file tạm; hook local vẫn như cũ |
| TC-04 | Cú pháp workflow | `docker run rhysd/actionlint` (pin tag) trên `.github/workflows` |
| TC-05 | Coverage local | `uv run pytest --cov` ≥ 70%; `diff-cover` chạy được |
| TC-06 | Security tool local | bandit, pip-audit, pip-licenses (uv), semgrep (Docker) cho 0 phát hiện vượt ngưỡng |
| TC-07 | CI thật trên GitHub, đường PASS (AC-01, AC-03, AC-05) | xem "Cần người dùng quyết định" |
| TC-08 | CI thật, đường FAIL (AC-02, AC-04) | commit lỗi cố ý (format/test/secret giả) rồi `git revert` — xem quyết định |
| TC-09 | Secret | `gitleaks git --log-opts="origin/main..HEAD"` |

## Quyết định của người dùng (đã duyệt cùng `APPROVE PLAN`, 2026-12-28 — chấp nhận cả 4 đề xuất)

1. **Chạy thử workflow trước khi mở PR.** Workflow `pull_request` chỉ chạy khi có PR, còn OVR-13 cấm mở PR khi chưa xong. `workflow_dispatch` cũng không dùng được vì workflow chưa nằm trên `main`. Đề xuất: trong lúc làm, thêm tạm trigger `push` cho `chore/issue-9-*` (branch-policy kiểm bằng payload giả lập), rồi gỡ trigger này ở commit trước khi finalize. Trên PR, CI sẽ chạy thật lần cuối.
2. **Kiểm đường FAIL trên GitHub (TC-08).** Đề xuất: push commit lỗi cố ý (sai format, test fail, secret giả dạng test fixture), xem CI fail, rồi `git revert`. Các commit này sẽ nằm trong lịch sử nhánh; nếu PR merge bằng squash thì không còn trên `main`.
3. **Ngưỡng coverage.** Đề xuất: tổng ≥ 70% và diff-cover ≥ 80% là Hard ngay (theo CI-CD.md §3). Tôi đo trước ở Bước 1; nếu dưới 70% thì dừng và hỏi, không tự hạ ngưỡng.
4. **Docker image cho kiểm tra local.** Cần pull `rhysd/actionlint` và `semgrep/semgrep` để chạy TC-04 và TC-06.

## Decisions

| Quyết định | Nguồn | Ghi tại |
|---|---|---|
| Issue kế tiếp là CI quality gates, phạm vi như Issue #9 | **Người dùng (2026-12-28)** | Issue #9 |
| CI dựng PostgreSQL bằng `docker compose` (không `services:`) để dùng đúng init + role Issue #6 | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-28) | Plan |
| Job Summary dùng chung `.githooks/lib/steps.sh` | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-28) | Plan |
| Action pin theo commit SHA; semgrep chạy bằng image pin digest | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-28) | Plan |
| pip-audit: mọi lỗ hổng là fail (không có severity); ngoại lệ qua `quality/exceptions.yml` | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-28) | Plan |
| Không ADR mới | Claude đề xuất, người dùng duyệt qua `APPROVE PLAN` (2026-12-28) | Plan |
| Trigger `push` tạm cho `chore/issue-9-*`, gỡ trước khi finalize | **Người dùng (2026-12-28)** | Quyết định 1 |
| Commit lỗi cố ý trên nhánh để kiểm đường FAIL, sau đó `git revert` | **Người dùng (2026-12-28)** | Quyết định 2 |
| Coverage tổng ≥ 70% + diff-cover ≥ 80% là Hard ngay; dưới ngưỡng → dừng hỏi | **Người dùng (2026-12-28)** | Quyết định 3 |
| Pull image `rhysd/actionlint`, `semgrep/semgrep` cho kiểm tra local | **Người dùng cho phép (2026-12-28)** | Quyết định 4 |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #6 (đã đóng); ghi Completion Summary Issue #6 (PR #8, `55b3e09`).
- [x] Tạo Issue #9 (người dùng đồng ý phạm vi, 2026-12-28); chuyển sang In Progress; tạo nhánh từ `main` @ `55b3e09`.
- [x] Tạo HANDOFF này; commit, push, chép plan vào body Issue #9.
- [x] `APPROVE PLAN` (người dùng, 2026-12-28; chấp nhận 4 quyết định).
- [ ] `START IMPLEMENTATION`.
- [ ] Bước 1–7.
- [ ] Self-review toàn diff; finalize HANDOFF; mở PR.

## Files changed

- Mới: `specs/handoff/ISSUE-9.md`.
- Sửa: `specs/handoff/ISSUE-6.md` (Completion Summary, OVR-13).

## Commits

| Commit | Nội dung |
|---|---|
| `bfc2b5f` | docs: add ISSUE-9 handoff with implementation plan (+ Completion Summary Issue #6) |
| (commit này) | docs: record plan approval in ISSUE-9 handoff |

## Tests & results

Chưa chạy (chưa có `START IMPLEMENTATION`).

## Self-review

Chưa thực hiện.

## Open issues

- PR #8 (Issue #6), như PR #4 và PR #7, được merge bằng merge commit thay vì squash (OVR-12) — Info, không sửa lịch sử. Gợi ý: bật chỉ-squash trong cài đặt repo (CI-CD.md §5, người dùng tự cấu hình).
- Nhánh đã merge còn trên remote (`chore/issue-5-…`, `chore/issue-6-…`, nhánh docs cũ) — người dùng tự quyết.

## Blockers & risks

- Không có blocker.
- semgrep registry (`p/python`) và advisory DB của pip-audit cần mạng trong CI — nếu dịch vụ ngoài lỗi, job fail (không skip); xử lý bằng chạy lại.
- `test_git_hooks.py` cần gitleaks và git user trong runner — cài trong job `tests`.
- Thời gian CI: semgrep/pull image có thể mất vài phút; chấp nhận cho `security.yml`.

## Remaining work

Toàn bộ Bước 1–7, test, self-review, finalize HANDOFF, PR.

## Next step

Chờ người dùng gửi `START IMPLEMENTATION`.

## Definition of Done

Theo Issue #9: mọi AC đạt; test đã chạy (không còn `NOT RUN` chưa được người dùng chấp nhận); CI chạy xanh trên PR; self-review xong; tài liệu + HANDOFF cập nhật; PR `Closes #9`. Merge do người dùng.

## Completion Summary

(điền khi hoàn tất)
