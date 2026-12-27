# Development Workflow

Quy tắc ngắn gọn nằm trong [CLAUDE.md](../CLAUDE.md). Tài liệu này mô tả chi tiết.

## 1. Issue-driven Development

**1 Issue = 1 Branch = 1 HANDOFF = 1 Pull Request.** Chỉ đúng một Issue In Progress tại mọi thời điểm.

### 1.1 Problem Intake

Người dùng mô tả vấn đề bằng ngôn ngữ tự nhiên → Claude phân tích (mục tiêu, module, loại, phạm vi, FR/NFR, rủi ro, AC, test case, thông tin thiếu) → kiểm tra Issue trùng → tạo Issue theo [.github/ISSUE_TEMPLATE/standard-issue.md](../.github/ISSUE_TEMPLATE/standard-issue.md) bằng `gh issue create`.

Trong Issue phải phân biệt: thông tin người dùng cung cấp / Claude đã kiểm chứng / giả định cần xác minh / đề xuất chưa được duyệt.

Issue mới: `status:backlog` hoặc (nếu đủ điều kiện) `status:ready`. Thiếu thông tin → `needs-clarification`. **Tạo Issue không có nghĩa là được triển khai.**

### 1.2 Trạng thái

| Trạng thái | Thể hiện | Điều kiện |
|---|---|---|
| Backlog | open, không có `status:*` | Mặc định |
| Ready | `status:ready` | Objective, Scope, AC, Dependencies rõ; không còn điểm cần làm rõ lớn |
| In Progress | `status:in-progress` | Người dùng cho phép; chỉ 1 Issue |
| In Review | `status:in-review` | PR đã mở |
| Done | closed (PR merged) | Người dùng merge |

> GitHub Issue chỉ có open/closed nên trạng thái trung gian dùng label `status:*` (người dùng xác nhận 2026-12-14; chưa dùng GitHub Projects).

Labels: `feature`, `bug`, `refactor`, `test`, `docs`, `chore`, `spike`*, `priority:{critical,high,medium,low}`, `size:{small,medium,large}`, `blocked`, `needs-clarification`. (*`spike` sẽ được tạo khi có Issue spike đầu tiên.)

### 1.3 Plan & Approval Gate

1. Claude đọc Issue, HANDOFF, tài liệu; đề xuất Implementation Plan (bước, file, rủi ro, test strategy).
2. Thảo luận nhiều lượt đến khi rõ.
3. Trước khi chấp nhận `APPROVE PLAN`: Issue trên GitHub + `specs/handoff/ISSUE-{id}.md` phải chứa plan, quyết định, rủi ro.
4. `START IMPLEMENTATION` là xác nhận riêng mới được sửa code.
5. Thay đổi đáng kể so với plan đã duyệt → dừng, trình bày, chờ quyết định.

`.claude/settings.json` bật `showClearContextOnPlanAccept` để người dùng có thể xóa context khi chấp nhận plan — chỉ làm sau khi plan đã lưu vào tài liệu bền vững.

### 1.4 Hoàn thành Issue (OVR-13)

Thứ tự bắt buộc:

1. **Hoàn tất:** mọi AC đạt → test bắt buộc đã chạy thành công, không còn `NOT RUN` chưa được người dùng chấp nhận ([TESTING.md §7](TESTING.md#7-chạy-test-và-báo-cáo-kết-quả-ovr-15)) → Quality Gates đạt → self-review toàn bộ diff so với `main`, không còn Critical/High.
2. **Finalize HANDOFF:** trạng thái `Completed — chờ merge`, điền Progress, Files, Commits, Tests, Self-review, Completion Summary (để trống PR/merge commit nếu chưa có). Commit HANDOFF là **commit cuối** trước khi mở PR.
3. **Kiểm tra trạng thái PR rồi push** (xem §3.5).
4. **Mở PR** `Closes #id`, tiêu đề kết thúc bằng `[Issue #N]`; đổi label Issue sang `status:in-review`.
5. **Trong lúc PR OPEN:** chỉ commit để xử lý góp ý review của người dùng, mỗi lần push đều kiểm tra lại trạng thái PR.
6. **Người dùng review và merge.** Claude không merge.
7. **Sau merge:** Claude chỉ đồng bộ `main` local (`git switch main && git pull --ff-only`). **Không** commit/push gì thêm vào nhánh cũ, kể cả cập nhật HANDOFF. Số PR/merge commit của Issue vừa xong được ghi vào HANDOFF cũ ở Issue kế tiếp. Gỡ `status:in-review` khỏi Issue đã đóng (label, không phải commit), rồi đề xuất Issue tiếp theo.

Không mở PR khi còn việc dở. PR mở sớm để lấy góp ý phải là **Draft** và người dùng yêu cầu rõ.

### 1.4.1 Phát hiện vấn đề sau khi merge

PR đã merge/đóng hoặc Issue đã đóng → nhánh đó **đóng băng**:

1. Không commit, không push, không revert trên nhánh cũ; không sửa lịch sử.
2. Tạo Issue mới (theo §1.1) mô tả vấn đề và tham chiếu Issue/PR cũ ("Issue #1", "PR #2").
3. Làm trên nhánh mới tạo từ `main`. Nếu cần lấy lại commit đã lỡ push vào nhánh cũ: `git cherry-pick -n <sha>` rồi commit mới (`Refs #<issue mới>`, ghi "carried over from <sha>").
4. Nhánh cũ giữ nguyên; người dùng tự quyết xóa hay giữ.

### 1.4.2 Số Issue và PR

GitHub dùng **chung một dãy số** cho Issue và PR (ví dụ Issue #1, PR #2, Issue #3, PR #4). Quy ước (người dùng chọn 2026-12-14):

- Nhánh, HANDOFF và `Refs` trong commit luôn theo **số Issue thật**: `docs/issue-3-…`, `ISSUE-3.md`, `Refs #3`.
- Trong tài liệu, commit, PR và báo cáo luôn ghi kèm loại: "Issue #3", "PR #4". Không viết `#3` trơn, trừ cú pháp `Closes #3`/`Refs #3`.
- Tiêu đề PR kết thúc bằng `[Issue #N]`, ví dụ `docs: tighten workflow rules [Issue #3]`.

### 1.5 Hủy Issue

Cập nhật HANDOFF (lý do, trạng thái code), đề xuất xử lý branch; không tự xóa branch hay bỏ thay đổi. Người dùng đóng Issue ("not planned") và PR.

### 1.6 Dependencies

Issue B phụ thuộc A → A phải merge trước. Không tạo branch B từ branch chưa merge của A.

### 1.7 Vấn đề phát sinh trong lúc làm Issue (OVR-14)

Phân loại dựa trên Issue trên GitHub (Objective, Scope, Acceptance Criteria):

| Loại | Khi nào |
|---|---|
| **Trong phạm vi** | Thuộc Objective / In scope; hoặc phải sửa để AC đạt, test bắt buộc pass; hoặc là lỗi do chính thay đổi của Issue này gây ra (kể cả phát hiện khi self-review) |
| **Ngoài phạm vi** | Thuộc Out of scope; lỗi có sẵn từ trước và không chặn AC; cải tiến, refactor, tính năng mới; thuộc module/Issue khác |

Không chắc thuộc loại nào → hỏi người dùng, không tự quyết.

**Trong phạm vi:**

1. Xử lý ngay trong Issue hiện tại; ghi vào HANDOFF (Decisions hoặc Self-review).
2. Nếu làm lệch đáng kể plan đã duyệt → dừng, trình bày, chờ quyết định (§1.3 bước 5).
3. Khi PR đã mở: chỉ xử lý khi PR còn OPEN (§1.4 bước 5). PR đã merge/đóng → coi là vấn đề mới, theo §1.4.1.

**Ngoài phạm vi:**

1. Không sửa trong Issue hiện tại, không làm song song.
2. Ghi vào HANDOFF (Open issues) và tạo Issue mới ở Backlog ngay (§1.1) để không bị quên. Tạo Issue không có nghĩa là được triển khai.
3. Chỉ bắt đầu Issue đó **sau khi** Issue hiện tại hoàn tất (PR được người dùng merge), theo quy trình bình thường: người dùng cho phép, `APPROVE PLAN`, `START IMPLEMENTATION`.
4. Nếu vấn đề ngoài phạm vi **chặn** Issue hiện tại → giữ In Progress, gắn `blocked`, ghi HANDOFF, báo người dùng quyết định (tách Issue phụ thuộc theo §1.6, hoặc mở rộng phạm vi). Claude không tự mở rộng phạm vi.

## 2. HANDOFF

- Đường dẫn: `specs/handoff/ISSUE-{id}.md`. Một Issue một file, dùng xuyên suốt mọi phiên.
- Nội dung: Issue info, Objective, Scope, AC, Technical design, Decisions, Progress, Done, Files changed, Commits, Tests & results, Self-review, Open issues, Blockers & risks, Remaining work, Next step, DoD, Completion Summary.
- Phản ánh trạng thái thực tế. Không ghi dữ liệu nhạy cảm.
- Đầu phiên đọc; cuối phiên cập nhật.

## 3. Git

### 3.1 Đặt tên nhánh

```
{prefix}/issue-{id}-{mo-ta-ngan}
```

| Loại Issue (label) | Prefix |
|---|---|
| `feature` | `feat/` |
| `bug` | `fix/` |
| `refactor` / `test` / `docs` / `chore` | trùng tên label |
| `spike` (nghiên cứu, PoC) | `spike/` |

Prefix theo type của Conventional Commits nên `feature → feat`, `bug → fix`.

Phần mô tả: lấy từ title Issue, bỏ tag (`[DOCS]`, `Spike:`), bỏ dấu tiếng Việt (`đ → d`), chữ thường, chỉ `[a-z0-9-]`, 2–5 từ, ≤ 40 ký tự; tổng tên nhánh ≤ 60 ký tự.

Regex kiểm tra:

```
^(feat|fix|refactor|test|docs|chore|spike)/issue-([1-9][0-9]*)-[a-z0-9]+(-[a-z0-9]+)*$
```

Ví dụ: `docs/issue-1-discovery-foundation`, `spike/issue-8-ollama-cpu`.

### 3.2 Bắt đầu Issue

```bash
git switch main
git pull --ff-only origin main
git status                       # phải sạch
git switch -c docs/issue-1-discovery-foundation
# tạo specs/handoff/ISSUE-1.md, commit đầu tiên
git push -u origin docs/issue-1-discovery-foundation
```

### 3.3 Khi `main` thay đổi

Claude không dùng `git rebase` (§3.6). Cập nhật nhánh bằng `git fetch origin && git merge origin/main`, dù đã push hay chưa.

PR merge bằng **squash merge** (người dùng thực hiện), title theo Conventional Commits và kết thúc bằng `[Issue #N]` (vd. `docs: discovery & foundation documents [Issue #1]`).

### 3.4 Đổi loại Issue

- Chưa mở PR: `git branch -m <mới>`, `git push -u origin <mới>`; nhánh remote cũ do **người dùng** tự xóa (Claude không chạy `git push origin --delete`).
- Đã mở PR: giữ tên nhánh, chỉ đổi label/title.

### 3.5 Commit và push

Conventional Commits: `feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`, `perf:`, `ci:`. Scope tùy chọn theo module (`feat(ingestion): …`). Commit nhỏ, có thể review riêng. Thân commit có `Refs #<issue>`.

**Trước mỗi `git push`:**

```bash
gh issue view <issue> --json state          # phải OPEN
gh pr view <branch> --json state,number     # không có PR, hoặc state = OPEN
```

- Không có PR hoặc PR `OPEN` → được push.
- PR `MERGED`/`CLOSED`, hoặc Issue `CLOSED` → **không push**, không commit thêm; xử lý theo §1.4.1.

Sửa sai bằng commit mới, không amend.

### 3.6 Lệnh bị cấm

Claude **không được chạy** các lệnh sau, kể cả khi "chỉ trên nhánh của mình". Nếu thật sự cần, trình bày lý do và để người dùng tự chạy.

| Nhóm | Lệnh | Lý do |
|---|---|---|
| Viết lại lịch sử | `git push --force`, `git push -f`, `git push --force-with-lease`, push với `+refspec` | Ghi đè lịch sử remote |
| | `git rebase` (mọi dạng, kể cả `-i`, `--onto`, `pull --rebase`) | Viết lại commit; dùng `git merge origin/main` |
| | `git commit --amend` | Viết lại commit; sửa bằng commit mới |
| | `git reset --hard`; `git reset` lùi qua commit đã push | Mất thay đổi / lịch sử |
| | `git filter-branch`, `git filter-repo`, `git replace` | Viết lại / thay thế object |
| | `git reflog expire`, `git gc --prune=now` | Xóa khả năng khôi phục |
| Bỏ qua hook | `--no-verify` (commit/push), `-c core.hooksPath=…` | Né Quality Gates |
| Xóa dữ liệu/nhánh | `git branch -d`, `git branch -D` | Xóa nhánh — người dùng quyết |
| | `git push origin --delete <b>`, `git push origin :<b>` | Xóa nhánh remote |
| | `git tag -d` | Xóa tag |
| | `git clean -f…` | Xóa file chưa track |
| | `git checkout -- .`, `git restore`, `git stash drop`, `git stash clear` khi đụng thay đổi của người dùng | Mất thay đổi chưa commit |
| Thao tác trên `main` | commit, push, merge trực tiếp vào `main` | Chỉ thay đổi `main` qua PR do người dùng merge |
| Nhánh đã đóng | commit/push vào nhánh có PR đã merge/đóng hoặc Issue đã đóng | Thay đổi không vào `main` (sự cố Issue #1 / PR #2) |
| GitHub CLI | `gh pr merge` | Chỉ người dùng merge |
| | `gh issue close`, `gh issue delete` | Người dùng đóng Issue (qua merge PR) |
| | `gh repo delete`, `gh repo edit` | Cài đặt repo |
| | `gh api` với method `DELETE`/`PATCH`/`PUT` trên cài đặt repo hoặc branch | Cài đặt repo / branch protection |
| Cấu hình | `git config --global`, `git config --system` | Cấu hình ngoài repo |

Ngoài ra cấm: nhiều Issue In Progress cùng lúc.

`git config` cục bộ của repo (vd. `core.hooksPath .githooks` ở Issue scaffold) được phép khi Issue yêu cầu.

## 4. Code review

Mỗi commit và toàn bộ diff trước PR được review theo: đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, khả năng bảo trì, test đủ khóa hành vi, ranh giới module. Phân loại **Critical / High / Medium / Low / Informational**; Critical/High sửa trước khi tiếp tục. Kết quả ghi vào HANDOFF và PR.

## 5. Môi trường local

Yêu cầu: Git (kèm Git Bash trên Windows), [`uv`](https://docs.astral.sh/uv/), Docker Desktop (Compose v2), [`gitleaks`](https://github.com/gitleaks/gitleaks), GitHub CLI. Ollama tùy chọn (model chọn sau spike).

```bash
uv python install 3.12              # Python do uv quản lý; không dùng Python 3.14 của hệ thống
uv sync                             # tạo .venv từ uv.lock (gồm nhóm dev)
cp .env.example .env                # đổi mọi CHANGE_ME (mật khẩu 3 role) và mật khẩu tương ứng trong 4 URL
docker compose up -d --wait         # PostgreSQL 18 (OVR-16), healthy trên 127.0.0.1:${POSTGRES_PORT}
uv run alembic upgrade head         # migrate database chính (role owner, MIGRATION_DATABASE_URL)
git config core.hooksPath .githooks # bật hook (config cục bộ của repo, mỗi clone một lần)
```

- **PostgreSQL** chạy trong container `postgres` (image `postgres:18`), dữ liệu trong named volume `mts_pgdata`. Lần khởi tạo volume đầu tiên tạo superuser `POSTGRES_USER`, database `manga_translation` và `manga_translation_test`, rồi chạy `docker/postgres/initdb/02-roles.sh` để tạo hai role quyền tối thiểu.
  - **Ba role** (Issue #6; không role nào ngoài `POSTGRES_USER` có `SUPERUSER`/`CREATEDB`/`CREATEROLE`/`REPLICATION`/`BYPASSRLS`):

    | Role | Biến `.env` | Quyền | Dùng cho |
    |---|---|---|---|
    | `POSTGRES_USER` (mặc định `postgres`) | `POSTGRES_PASSWORD` | superuser | chỉ quản trị (`psql`, cấp role). Ứng dụng **không** dùng. |
    | `mts_owner` | `MTS_DB_OWNER_*`, `MIGRATION_DATABASE_URL`, `TEST_MIGRATION_DATABASE_URL` | sở hữu 2 database → DDL trong schema `public` | Alembic, integration test khi migrate |
    | `mts_runtime` | `MTS_DB_APP_*`, `DATABASE_URL`, `TEST_DATABASE_URL` | `CONNECT`, `USAGE` schema, `SELECT/INSERT/UPDATE/DELETE` trên bảng, `USAGE/SELECT` trên sequence | ứng dụng |

    Bảng/sequence do `mts_owner` tạo về sau tự cấp quyền DML cho `mts_runtime` (`ALTER DEFAULT PRIVILEGES`). Migration luôn chạy bằng `mts_owner`; `migrations/env.py` không dùng `DATABASE_URL`.
  - **Volume tạo trước Issue #6** (superuser là `mts_app`; PostgreSQL không cho gỡ `SUPERUSER` khỏi role bootstrap): giữ `POSTGRES_USER=mts_app` trong `.env`, thêm 4 biến `MTS_DB_*` và 4 URL theo `.env.example`, rồi nâng cấp tại chỗ (không xóa dữ liệu):

    ```bash
    docker compose up -d --wait   # tạo lại container để nhận biến MTS_DB_*; volume giữ nguyên
    docker compose exec postgres bash /docker-entrypoint-initdb.d/02-roles.sh
    ```

    Script idempotent: tạo role nếu chưa có, đồng bộ mật khẩu và thuộc tính, chuyển owner database và `alembic_version` sang `mts_owner`, cấp quyền. `mts_app` từ đó chỉ dùng để quản trị.
  - **Đổi mật khẩu** `mts_owner`/`mts_runtime`: sửa `MTS_DB_*_PASSWORD` và URL tương ứng trong `.env` → hai lệnh trên. Đổi `POSTGRES_PASSWORD` sau khi volume đã tạo **không** đổi mật khẩu trong DB; dùng `ALTER ROLE` qua `psql`.
  - Dừng: `docker compose stop` (giữ dữ liệu). `docker compose down` cũng giữ volume.
  - `psql` quản trị: `docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d manga_translation'`.
  - Trùng cổng 5432 → đổi `POSTGRES_PORT` (vd. 5433) và cổng trong bốn URL ở `.env`.
- **Kiểm tra chất lượng** (giống pre-push):

  ```bash
  uv run ruff format --check
  uv run ruff check
  uv run mypy
  uv run lint-imports
  uv run pytest -m "unit or contract or (integration and not slow)"
  ```

- **Hooks** (`.githooks/`, chi tiết [CI-CD.md §1](CI-CD.md#1-git-hooks-githooks-git-config-corehookspath-githooks)): pre-commit chặn commit trên `main` và tên nhánh sai, chạy ruff/`py_compile` cho file `.py` staged và `gitleaks`; pre-push chặn push `main`, kiểm tra tên nhánh và HANDOFF, chạy ruff/mypy/lint-imports/pytest (cần DB đang chạy). Thời gian tối đa đặt bằng `MTS_PREPUSH_TIMEOUT` (giây, mặc định 300). Mỗi bước in `PASS`/`FAIL`/`SKIP`/`TIMEOUT` kèm thời gian và hook kết thúc bằng bảng tổng kết; pre-commit không chạy test. Chạy `git commit`/`git push` trong terminal để thấy output trực tiếp — commit/push từ VS Code Source Control thì xem ở **Output → Git**.
- **Cấu trúc mã:** `src/manga_translation/<module>/` theo [ARCHITECTURE.md §2](ARCHITECTURE.md#2-tổng-quan--modular-monolith); ranh giới module được `import-linter` kiểm (`[tool.importlinter]` trong `pyproject.toml`). `config.py` (Settings) và `db.py` (engine) tạm ở gốc package; vị trí lâu dài quyết định ở Issue job engine.
- **Migration:** `uv run alembic revision -m "..."`; không sửa migration đã merge vào `main`.
- GitHub CLI: `C:\Program Files\GitHub CLI\gh.exe`.
