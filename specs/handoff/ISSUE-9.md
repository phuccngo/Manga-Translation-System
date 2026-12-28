# HANDOFF — ISSUE-9

## Issue information

- **Issue:** Issue #9 `[CHORE] CI quality gates: GitHub Actions ci.yml + security.yml with Job Summary` — https://github.com/phuccngo/Manga-Translation-System/issues/9
- **Branch:** `chore/issue-9-ci-quality-gates` (tạo từ `main` @ `55b3e09`)
- **Labels:** chore, priority:high, size:medium, status:in-progress (→ `status:in-review` khi mở PR)
- **Trạng thái:** **Done** — PR #10 merged (squash) @ `64d11e2` (2026-12-28; Completion Summary ghi trong Issue #12 theo OVR-13)
- **Bắt đầu:** 2026-12-28 (người dùng đồng ý plan "Đóng Issue #6 và bắt đầu Issue kế tiếp (CI quality gates)")

## Objective

Mọi PR và mọi push lên `main` chạy các Hard Quality Gate trên GitHub Actions và báo kết quả trong Job Summary.

## Scope

- **In scope:** `ci.yml` (branch-policy, quality, tests + coverage, Job Summary, artifacts); `security.yml` (gitleaks, bandit, pip-audit, semgrep, pip-licenses, SARIF); `dependabot.yml`; cập nhật `docs/CI-CD.md`/`docs/TESTING.md` nếu triển khai khác thiết kế.
- **Out of scope:** `perf.yml`, e2e, xenon/jscpd, dashboard xu hướng, gate "coverage không giảm > 1%" (cần baseline), tự động hóa `quality/exceptions.yml`, ruleset/branch protection (người dùng cấu hình, CI-CD.md §5).

## Acceptance Criteria

- [x] AC-01: CI chạy trên mọi PR và push `main`; Job Summary hiện kết quả + thời gian từng gate.
- [x] AC-02: Hard Gate fail → job fail; không `continue-on-error`, `|| true`, không skip test (OVR-15).
- [x] AC-03: Integration test chạy trong CI trên PostgreSQL 18 với các role quyền tối thiểu của Issue #6.
- [x] AC-04: `branch-policy` từ chối tên nhánh sai, thiếu HANDOFF, hoặc body PR không có `Closes #<id của nhánh>`.
- [x] AC-05: `security.yml` báo gitleaks, bandit, pip-audit, semgrep và fail khi vượt ngưỡng CI-CD.md §3.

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
| Miễn branch-policy cho PR Dependabot (tác giả `dependabot[bot]` **và** nhánh `dependabot/`); gate khác vẫn bắt buộc | **Người dùng (2026-12-28)**, Claude hỏi khi triển khai | `15f66cd`, CI-CD.md §2 |
| TC-08 dùng lỗi mà hook local không bắt (`quote-style = "single"`, test chỉ fail khi `GITHUB_ACTIONS=true`, `hashlib.md5`) thay cho "sai format/secret giả": hook pre-commit/pre-push chặn các lỗi kia và không được `--no-verify` | Claude, theo Quyết định 2 | `3d783ba` → revert `f32b87a` |
| Bộ ngưỡng SARIF chung `.github/scripts/sarif_gate.py`: công cụ ghi **mọi** mức vào SARIF (bandit `--exit-zero`, semgrep không `--error`), gate fail ở level `error` (bandit High, semgrep ERROR) | Claude, khi triển khai (bandit SARIF: HIGH→`error`, MEDIUM→không level = `warning`, LOW→`note`, đã kiểm) | `fba918d` |
| semgrep chạy bằng `docker run` trên runner Ubuntu (không `container:` Alpine cho action JS) | Claude, khi triển khai | `security.yml` |
| Helper stdlib trong `.github/scripts/` (`branch_policy.py`, `make_ci_env.py`, `sarif_gate.py`, `install-gitleaks.sh`) có unit test; pytest `pythonpath`, mypy/ruff bao gồm thư mục này | Claude, khi triển khai | `pyproject.toml` |
| `branch-policy` tách sang `pr-policy.yml` (chạy cả khi sửa body PR) | Claude, self-review (Medium) | `3f87b9c` |
| Bỏ `FORCE_COLOR` (mã ANSI làm mất note "N passed" trong summary) | Claude, phát hiện qua lần chạy CI đầu | `e472b6d` |
| Revert commit probe được tạo lại bằng `git reset --soft HEAD~1` khi **chưa push** để thêm `Refs #9` + Co-Authored-By (không `--amend`) | Claude | `f32b87a` |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #6 (đã đóng); ghi Completion Summary Issue #6 (PR #8, `55b3e09`).
- [x] Tạo Issue #9 (người dùng đồng ý phạm vi, 2026-12-28); chuyển sang In Progress; tạo nhánh từ `main` @ `55b3e09`.
- [x] Tạo HANDOFF này; commit, push, chép plan vào body Issue #9.
- [x] `APPROVE PLAN` (người dùng, 2026-12-28; chấp nhận 4 quyết định).
- [x] `START IMPLEMENTATION` (người dùng, 2026-12-28).
- [x] Bước 1: `pytest-cov`, `diff-cover` (dev); group `security` (bandit[sarif], pip-audit, pip-licenses); `[tool.coverage]` — coverage hiện 100 %.
- [x] Bước 2: `steps.sh` ghi Job Summary Markdown; test.
- [x] Bước 3: `branch_policy.py` + unit test; miễn trừ Dependabot (quyết định người dùng).
- [x] Bước 4–6: `ci.yml`, `security.yml`, `pr-policy.yml`, `dependabot.yml`, `quality/exceptions.yml`, helper scripts.
- [x] TC-07/TC-08 trên GitHub qua trigger `push` tạm; gỡ trigger (`3152b78`).
- [x] Bước 7: CI-CD.md §1–§5, TESTING.md §3.
- [x] Self-review toàn diff; sửa 1 Medium (`3f87b9c`); finalize HANDOFF → mở PR.

## Files changed

- Mới: `.github/workflows/{ci,security,pr-policy}.yml`, `.github/dependabot.yml`, `.github/scripts/{branch_policy.py,make_ci_env.py,sarif_gate.py,install-gitleaks.sh}`, `quality/exceptions.yml`, `tests/unit/{test_branch_policy,test_make_ci_env,test_sarif_gate}.py`, `specs/handoff/ISSUE-9.md`.
- Sửa: `.githooks/lib/steps.sh`, `tests/integration/test_git_hooks.py`, `pyproject.toml`, `uv.lock`, `docs/CI-CD.md`, `docs/TESTING.md`, `specs/handoff/ISSUE-6.md` (Completion Summary, OVR-13).
- Cục bộ, không commit: image Docker `rhysd/actionlint`, `semgrep/semgrep` (người dùng cho phép); `.venv` có thêm group `security`.

## Commits

| Commit | Nội dung |
|---|---|
| `bfc2b5f` | docs: add ISSUE-9 handoff with implementation plan (+ Completion Summary Issue #6) |
| `90909d3` | docs: record plan approval in ISSUE-9 handoff |
| `2bad33e` | chore: add coverage and security tool dependencies |
| `e6bf973` | chore: write CI job summaries from shared step runner |
| `d9d6e17` | feat: add branch policy check for pull requests |
| `7cca6ab` | ci: add quality and test workflow |
| `fba918d` | ci: add security workflow and dependabot |
| `e472b6d` | ci: keep pytest output plain for the job summary |
| `3d783ba` | test: add temporary CI failure probe (TC-08) |
| `f32b87a` | Revert "test: add temporary CI failure probe" |
| `cadf985` | docs: document CI workflows |
| `15f66cd` | feat: exempt Dependabot pull requests from the branch policy |
| `3152b78` | ci: remove temporary Issue branch push triggers |
| `3f87b9c` | ci: run the branch policy in its own workflow |
| (commit này) | docs: finalize ISSUE-9 handoff |

## Tests & results

Chạy ngày 2026-12-28. Local: Windows 11, Python 3.12.16 (uv), Docker 29.0.1, gitleaks 8.30.1, actionlint 1.7.12 (image pin digest), semgrep 1.189.0 (image pin digest), bandit 1.9.4. GitHub: runner `ubuntu-24.04`.

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-01 | `uv run ruff format --check`, `ruff check`, `mypy`, `lint-imports` | **PASS** — 54 files formatted; 0 lỗi; mypy 29 source files; 4 contracts kept |
| TC-01 | `uv run pytest --cov` (DB chạy) | **PASS** — 78 passed; coverage 100 % (≥ 70 %) |
| TC-02 | `pytest tests/unit/test_branch_policy.py` | **PASS** — 33 passed (tên sai ×9, mô tả > 40, thiếu HANDOFF, thiếu/sai `Closes` ×5, đóng Issue khác, Issue đóng, Dependabot ×6, CLI) |
| TC-02 | CLI với payload giả lập + `gh` thật: Issue #9 / Issue #6 (đã đóng) / `Refs #9` / `Chore/bad` | **PASS** — exit 0 / 1 "Issue #6 is CLOSED" / 1 "must contain `Closes #9`" / 1 "does not match" |
| TC-03 | `pytest tests/integration/test_git_hooks.py` | **PASS** — 9 passed (gồm 2 test Job Summary Markdown) |
| TC-04 | `docker run rhysd/actionlint@sha256:b193…` (kèm shellcheck) | **PASS** — exit 0, 0 lỗi (sau mỗi lần sửa workflow) |
| TC-05 | coverage local | **PASS** — 100 %; `diff-cover` chỉ chạy trên PR (xem TC-07 PR) |
| TC-06 | bandit → `sarif_gate --fail-on error`; pip-audit `--require-hashes`; pip-licenses; semgrep `p/python` | **PASS** — bandit 3 `note` (subprocess trong `branch_policy.py`), 0 `error`; "No known vulnerabilities found"; semgrep 151 rules, 0 findings |
| TC-06 | bandit probe (md5, pickle, shell=True) | **PASS** — B324 → `error`, gate exit 1 |
| TC-07 | CI + Security trên GitHub, `fba918d` (run 52253181925, 52253182046) | **PASS** — quality 4 PASS; tests 72 passed, coverage 100 %, PostgreSQL qua compose + role Issue #6; gitleaks no leaks; sast bandit/semgrep 0 `error`, SARIF lên Code Scanning; pip-audit 0 |
| TC-08 | probe `3d783ba` (run 52253525225, 52253525254) | **PASS** — CI **failure**: `FAIL ruff format --check` (ruff check/mypy/lint-imports vẫn chạy, PASS), `FAIL pytest 1 failed, 72 passed`; Security **failure**: `FAIL bandit` B324, semgrep PASS |
| TC-07 | sau revert `f32b87a` và `15f66cd` (run 52253849270/…391, 52258020224/…366) | **PASS** — CI + Security success |
| TC-07 (PR) | `pr-policy.yml`, `diff-cover` và workflow sau khi gỡ trigger tạm (`3152b78`, `3f87b9c`) chỉ chạy được trên PR | Kết quả ghi ở PR (chạy sau commit này) |
| TC-09 | `gitleaks git --no-banner --redact --log-opts="origin/main..HEAD"` | **PASS** — no leaks found |

Không có `NOT RUN`. TC-07 (PR) là lần chạy cuối trên PR, theo Quyết định 1.

## Self-review

Review toàn diff `origin/main..HEAD` (đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, bảo trì, test, ranh giới module):

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Medium | `pull_request` không chạy lại khi sửa body PR → `branch-policy` đỏ tới commit sau | Sửa — `pr-policy.yml` với `types: [opened, edited, synchronize, reopened]` (`3f87b9c`) |
| Medium | Test hook chạy trong Actions sẽ ghi vào Job Summary thật | Sửa trước khi commit — test loại `GITHUB_STEP_SUMMARY` (`e6bf973`) |
| Low | `FORCE_COLOR` làm mất note pytest trong summary | Sửa — `e472b6d` |
| Low | PR từ fork / Dependabot có thể không có quyền `security-events: write` → upload SARIF fail | Chấp nhận — repo một người; theo dõi khi Dependabot mở PR đầu tiên |
| Low | semgrep `p/python` và advisory DB của pip-audit cần mạng; dịch vụ ngoài lỗi → job fail (không skip) | Chấp nhận — chạy lại job |
| Low | Chưa có cảnh báo exception quá hạn trong `quality/exceptions.yml` | Ngoài phạm vi (Issue #9 Out of scope) |
| Info | Body PR chỉ được đọc như dữ liệu trong Python (không nội suy `${{ }}` vào shell) → không có script injection | — |
| Info | Commit probe + revert còn trong lịch sử nhánh; squash merge sẽ gộp lại | — |
| Info | `install-gitleaks.sh` kiểm SHA-256; mọi action pin SHA; `permissions` tối thiểu theo job; `persist-credentials: false` | — |
| Info | Ranh giới module không đổi (`lint-imports` 4 kept); helper CI không import ứng dụng | — |

Không có Critical/High.

## Open issues

- PR #8 (Issue #6), như PR #4 và PR #7, được merge bằng merge commit thay vì squash (OVR-12) — Info. Gợi ý: tắt *Allow merge commits* / *Allow rebase merging* (CI-CD.md §5, người dùng cấu hình).
- Ruleset `main` với status check bắt buộc (`branch-policy`, `quality`, `tests`, `gitleaks`, `sast`, `dependencies`) — người dùng cấu hình sau khi PR merge (CI-CD.md §5).
- Nhánh đã merge còn trên remote — người dùng tự quyết.

## Blockers & risks

- Không có blocker.
- Lần chạy cuối của `pr-policy.yml`/`diff-cover` chỉ có trên PR; nếu fail → xử lý như góp ý review trong PR.

## Remaining work

Không còn (trong phạm vi Issue #9). Người dùng review và merge PR.

## Next step

Người dùng review PR, merge bằng **squash** (OVR-12), cấu hình ruleset (CI-CD.md §5). Sau merge: ghi PR/merge commit vào Completion Summary ở Issue kế tiếp (OVR-13); P0 hoàn tất → đề xuất Issue đầu tiên của P1 (MangaDex client).

## Definition of Done

Theo Issue #9: mọi AC đạt; test đã chạy (bảng trên, không `NOT RUN`); CI chạy xanh trên PR (kiểm sau khi mở PR); self-review xong; tài liệu + HANDOFF cập nhật; PR `Closes #9`. Merge do người dùng.

## Completion Summary

- **Pull Request:** PR #10 (`Closes #9`), mọi check xanh.
- **Merge commit:** `64d11e2` (squash, 2026-12-28) — ghi trong Issue #12 theo OVR-13.
- **Test results:** TC-01…TC-09 PASS; 78 test, coverage 100 %; CI/Security xanh trên GitHub, đường FAIL đã kiểm (format, pytest, bandit); không có `NOT RUN`.
- **Acceptance Criteria:** AC-01…AC-05 đạt.
- **Vấn đề còn tồn tại:** cảnh báo exception quá hạn, perf/e2e, gate "coverage không giảm" (ngoài phạm vi); ruleset do người dùng cấu hình.
- **Trạng thái cuối cùng:** Done. Ruleset `main-protection` đã có trên repo (người dùng cấu hình). Dependabot PR #11 (nâng công cụ dev) merged @ `30a1df7`, branch-policy miễn trừ hoạt động đúng.
