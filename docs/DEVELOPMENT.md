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

> GitHub Issue chỉ có open/closed nên trạng thái trung gian tạm dùng label `status:*`. Có thể chuyển sang GitHub Projects khi token có scope `project` (cần người dùng quyết định).

Labels: `feature`, `bug`, `refactor`, `test`, `docs`, `chore`, `spike`*, `priority:{critical,high,medium,low}`, `size:{small,medium,large}`, `blocked`, `needs-clarification`. (*`spike` sẽ được tạo khi có Issue spike đầu tiên.)

### 1.3 Plan & Approval Gate

1. Claude đọc Issue, HANDOFF, tài liệu; đề xuất Implementation Plan (bước, file, rủi ro, test strategy).
2. Thảo luận nhiều lượt đến khi rõ.
3. Trước khi chấp nhận `APPROVE PLAN`: Issue trên GitHub + `specs/handoff/ISSUE-{id}.md` phải chứa plan, quyết định, rủi ro.
4. `START IMPLEMENTATION` là xác nhận riêng mới được sửa code.
5. Thay đổi đáng kể so với plan đã duyệt → dừng, trình bày, chờ quyết định.

`.claude/settings.json` bật `showClearContextOnPlanAccept` để người dùng có thể xóa context khi chấp nhận plan — chỉ làm sau khi plan đã lưu vào tài liệu bền vững.

### 1.4 Hoàn thành Issue

AC đạt → test chạy thành công → Quality Gates đạt → self-review toàn bộ diff → HANDOFF cập nhật → PR `Closes #id` → **người dùng review và merge**. Sau merge: HANDOFF = Completed (ghi PR, merge commit), đồng bộ `main` local, mới đề xuất Issue tiếp theo.

### 1.5 Hủy Issue

Cập nhật HANDOFF (lý do, trạng thái code), đề xuất xử lý branch; không tự xóa branch hay bỏ thay đổi. Người dùng đóng Issue ("not planned") và PR.

### 1.6 Dependencies

Issue B phụ thuộc A → A phải merge trước. Không tạo branch B từ branch chưa merge của A.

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

Cấm force push nên **không rebase nhánh đã push**:
- Chưa push lần nào: được `git rebase origin/main`.
- Đã push: `git fetch origin && git merge origin/main`.

PR merge bằng **squash merge**, title theo Conventional Commits (vd. `docs: discovery & foundation documents (#1)`).

### 3.4 Đổi loại Issue

- Chưa mở PR: `git branch -m <mới>`, `git push -u origin <mới>`, `git push origin --delete <cũ>` (cần người dùng đồng ý vì xóa nhánh remote).
- Đã mở PR: giữ tên nhánh, chỉ đổi label/title.

### 3.5 Commit

Conventional Commits: `feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`, `perf:`, `ci:`. Scope tùy chọn theo module (`feat(ingestion): …`). Commit nhỏ, có thể review riêng.

### 3.6 Cấm

Làm trực tiếp trên `main`, force push, `--no-verify`, tự merge PR, nhiều Issue In Progress.

## 4. Code review

Mỗi commit và toàn bộ diff trước PR được review theo: đúng đắn, lỗi tiềm ẩn, bảo mật, hiệu năng, khả năng bảo trì, test đủ khóa hành vi, ranh giới module. Phân loại **Critical / High / Medium / Low / Informational**; Critical/High sửa trước khi tiếp tục. Kết quả ghi vào HANDOFF và PR.

## 5. Môi trường local (sẽ hoàn thiện ở Issue scaffold)

- Python 3.12 qua `uv` (không dùng Python 3.14 của hệ thống).
- PostgreSQL 18: database `manga_translation` và `manga_translation_test`, user riêng.
- Ollama: tùy chọn, model chọn sau spike.
- GitHub CLI: `C:\Program Files\GitHub CLI\gh.exe` (chưa có trong PATH).
- Hooks: `git config core.hooksPath .githooks` (sau Issue scaffold).
