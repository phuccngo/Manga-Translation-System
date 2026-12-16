# HANDOFF — ISSUE-3

## Issue information

- **Issue:** Issue #3 `[DOCS] Carry over Issue #1 follow-ups and tighten PR/Git workflow rules` — https://github.com/phuccngo/Manga-Translation-System/issues/3
- **Branch:** `docs/issue-3-workflow-rules` (tạo từ `main` @ `e7b7b3c`)
- **Labels:** docs, priority:high, size:small, status:in-progress → status:in-review khi mở PR
- **Trạng thái:** **Completed — chờ merge** (HANDOFF finalize trước khi mở PR, theo OVR-13; cập nhật lại 2026-12-15 sau góp ý review bổ sung OVR-14/OVR-15)
- **Bắt đầu:** 2026-12-14 (người dùng duyệt plan và yêu cầu triển khai)

## Objective

Đưa nội dung commit `8a2bfc8` (push sau khi PR #2 đã merge, không vào `main`) vào `main` mà không sửa lịch sử; cập nhật HANDOFF ISSUE-1 sang Completed; ghi quy tắc mở PR / không commit vào nhánh đã đóng và danh sách lệnh git/gh Claude không được chạy.

## Scope

In scope: cherry-pick `8a2bfc8`; `specs/handoff/ISSUE-1.md`; `CLAUDE.md` §6/§7/§8/§10; `docs/DEVELOPMENT.md` §1.4, §1.4.1, §1.4.2, §1.7, §3.3–§3.6; `docs/TESTING.md` §7; `docs/CI-CD.md` §3; `specs/REQUIREMENTS.md` OVR-13/14/15; `.github/pull_request_template.md`; HANDOFF này.

Out of scope: xóa nhánh `docs/issue-1-discovery-foundation`; revert/sửa `e7b7b3c`; cưỡng chế bằng hook/branch protection.

## Acceptance Criteria

- [x] AC-01: Nội dung OVR-12/label `status:*` của `8a2bfc8` có trong nhánh; `git diff 8a2bfc8 HEAD` chỉ khác ở phần của Issue #3.
- [x] AC-02: `8a2bfc8` vẫn còn trên `origin/docs/issue-1-discovery-foundation`; không force push.
- [x] AC-03: CLAUDE.md §6/§7/§10, DEVELOPMENT.md §1.4/§3.6 có quy tắc PR và danh sách lệnh cấm; REQUIREMENTS.md có OVR-13.
- [x] AC-04: HANDOFF ISSUE-1 = Completed; HANDOFF này finalize trước khi mở PR.
- [x] AC-05: Link nội bộ không gãy; OVR-12 không còn ở trạng thái chờ xác nhận.
- [x] AC-06: Issue #1 không còn `status:in-review`; PR #4 `Closes #3` đã mở, chưa merge.
- [x] AC-07: CLAUDE.md §6, DEVELOPMENT.md §1.7, OVR-14 — quy tắc vấn đề phát sinh (trong phạm vi xử lý luôn; ngoài phạm vi → Issue Backlog, xử lý sau).
- [x] AC-08: CLAUDE.md §8, TESTING.md §7, CI-CD.md §3, PR template, OVR-15 — không skip test/không tự cho pass; HANDOFF hiện có không còn PASS dựa trên kiểm tra thay thế.

## Technical design

1. `git checkout main && git pull --ff-only` → `git checkout -b docs/issue-3-workflow-rules`.
2. `git cherry-pick -n 8a2bfc8` → commit mới `Refs #3`, ghi "carried over from 8a2bfc8". Commit cũ không bị đụng.
3. Commit quy tắc (OVR-13), commit HANDOFF ISSUE-1, commit HANDOFF này (commit cuối).
4. Kiểm tra trạng thái Issue/PR → push → mở PR.

## Decisions

| Quyết định | Nguồn | Ghi tại |
|---|---|---|
| Không rewrite history; đưa `8a2bfc8` vào `main` qua Issue mới bằng cherry-pick | Người dùng | Plan, DEVELOPMENT.md §1.4.1 |
| Chỉ mở PR khi Issue hoàn tất, HANDOFF finalize trong commit cuối; sau merge cấm commit vào nhánh cũ | Người dùng | OVR-13, CLAUDE.md §6, DEVELOPMENT.md §1.4 |
| Kiểm tra `gh pr view <branch> --json state` trước mỗi push | Người dùng (plan) | CLAUDE.md §7, DEVELOPMENT.md §3.5 |
| Danh sách lệnh git/gh bị cấm | Người dùng (plan) | CLAUDE.md §7, DEVELOPMENT.md §3.6 |
| Giữ số GitHub (dãy chung Issue/PR), luôn ghi "Issue #N"/"PR #N", tiêu đề PR kết thúc `[Issue #N]` | **Người dùng chọn 2026-12-14** | CLAUDE.md §7, DEVELOPMENT.md §1.4.2, OVR-13, PR template |
| `git rebase` cấm mọi dạng → bỏ ngoại lệ "chưa push được rebase" ở DEVELOPMENT.md §3.3; cập nhật nhánh luôn bằng `git merge origin/main` | Claude (để nhất quán với danh sách cấm) | DEVELOPMENT.md §3.3 |
| Đổi loại Issue: Claude không tự xóa nhánh remote cũ, người dùng tự xóa | Claude (nhất quán với danh sách cấm) | DEVELOPMENT.md §3.4 |
| Vấn đề phát sinh: trong phạm vi xử lý luôn trong Issue; ngoài phạm vi → Issue khác, xử lý sau khi Issue hiện tại xong | **Người dùng 2026-12-15** (góp ý khi PR #4 OPEN → xử lý trong Issue #3) | OVR-14, CLAUDE.md §6, DEVELOPMENT.md §1.7 |
| Không skip test; thiếu công cụ phải báo; không tự cho pass | **Người dùng 2026-12-15** | OVR-15, CLAUDE.md §8, TESTING.md §7, CI-CD.md §3, PR template |
| ISSUE-1 TC-04 (grep thay gitleaks) ghi lại thành `NOT RUN` rồi chạy bù gitleaks thật | Claude (áp dụng OVR-15; trong phạm vi vì nhánh này đã sửa ISSUE-1.md) | specs/handoff/ISSUE-1.md |

## Progress

- [x] Gỡ `status:in-review` khỏi Issue #1.
- [x] Tạo Issue #3 (labels docs, priority:high, size:small, status:in-progress).
- [x] Tạo nhánh từ `main` mới nhất; cherry-pick `8a2bfc8`.
- [x] Thêm quy tắc PR/Git, danh sách lệnh cấm, quy ước số Issue/PR, OVR-13, PR template.
- [x] HANDOFF ISSUE-1 → Completed.
- [x] Kiểm tra (link, log, nhánh cũ).
- [x] Finalize HANDOFF này.
- [x] Mở PR #4 `Closes #3`, chuyển Issue sang `status:in-review` (2026-12-14).
- [x] Góp ý 2026-12-15: thêm OVR-14 (vấn đề phát sinh) và OVR-15 (test); cập nhật Issue #3 (AC-07/08, TC-05/06).
- [ ] Người dùng review và merge.

## Files changed

`CLAUDE.md`, `docs/DEVELOPMENT.md`, `docs/TESTING.md`, `docs/CI-CD.md`, `specs/REQUIREMENTS.md`, `.github/pull_request_template.md`, `specs/handoff/ISSUE-1.md`, `specs/handoff/ISSUE-3.md`.

## Commits

- `3120520` docs: confirm branch conventions (OVR-12) and status labels — carried over from `8a2bfc8`
- `853be43` docs: tighten PR/Git workflow rules and list forbidden commands (OVR-13)
- `d22ce5d` docs: mark ISSUE-1 handoff completed
- `c06efbf` docs: add ISSUE-3 handoff
- `797851e` docs: add rule for issues found while working on an Issue (OVR-14)
- `02dd126` docs: forbid skipping tests and self-declared passes (OVR-15)
- (commit này) docs: update ISSUE-3 handoff for OVR-14/OVR-15

## Tests & results (chạy lại 2026-12-15)

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-01 | `git log --oneline origin/main..HEAD` | PASS — 6 commit, đều của Issue #3 |
| TC-02 | Script kiểm tra link markdown nội bộ + anchor (scratchpad, không commit) | PASS — 0 link gãy (gồm anchor `#36-lệnh-bị-cấm`, `#7-chạy-test-và-báo-cáo-kết-quả-ovr-15`) |
| TC-03 | `grep -rn "chờ người dùng xác nhận\|chờ xác nhận"` | PASS — chỉ còn dòng self-review lịch sử trong ISSUE-1 ghi rằng việc chờ đã được xác nhận |
| TC-04 | `git branch -r --contains 8a2bfc8` | PASS — `origin/docs/issue-1-discovery-foundation`, đầu nhánh vẫn là `8a2bfc8` |
| AC-01 | `git diff 8a2bfc8 HEAD --stat` (sau cherry-pick: rỗng) | PASS (2026-12-14) — sau cherry-pick cây trùng `8a2bfc8`; khác biệt hiện tại chỉ là thay đổi của Issue #3 |
| TC-05 | `grep -rn PASS specs/handoff/` | PASS — không còn PASS dựa trên kiểm tra thay thế (ISSUE-1 TC-04 đã sửa) |
| TC-06 | `gitleaks git --log-opts="origin/main..HEAD"` và `--log-opts="--all"` (gitleaks 8.30.1) | PASS — 6 commit Issue #3 / 12 commit mọi nhánh, no leaks found |

Không có test `NOT RUN`.

## Self-review

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Medium | DEVELOPMENT.md §3.3 cho phép `git rebase origin/main` khi chưa push — mâu thuẫn danh sách cấm "rebase mọi dạng" | Đã sửa: luôn dùng `git merge origin/main` |
| Medium | DEVELOPMENT.md §3.4 hướng dẫn Claude chạy `git push origin --delete` | Đã sửa: người dùng tự xóa nhánh remote |
| Low | Quy tắc chỉ là tài liệu, chưa có cưỡng chế kỹ thuật (hook pre-push, branch protection) | Ngoài phạm vi; có thể đề xuất Issue riêng |
| Low | PR template trộn tiếng Anh và tiếng Việt (checkbox mới theo nguyên văn plan) | Chấp nhận |
| Info | PR #2 merge bằng merge commit thay vì squash (OVR-12) | Ghi vào HANDOFF ISSUE-1, không sửa |
| Low | ISSUE-1 TC-04 ghi PASS dựa trên grep thay gitleaks — vi phạm OVR-15 | Đã sửa thành `NOT RUN` + chạy bù gitleaks thật (PASS) |
| Info | Không có Critical/High; gitleaks không thấy secret | — |

## Open issues

- Nhánh `docs/issue-1-discovery-foundation` (chứa `8a2bfc8`) còn trên remote — người dùng tự quyết xóa hay giữ.

## Blockers & risks

- Không có blocker.

## Remaining work

Không còn việc implement. Chờ người dùng review PR. Góp ý review → commit mới trên nhánh này, chỉ khi PR còn OPEN.

## Next step

Sau khi người dùng merge: Claude đồng bộ `main` local, gỡ `status:in-review` khỏi Issue #3; số PR/merge commit được ghi vào HANDOFF này ở Issue kế tiếp. Đề xuất Issue P0 project scaffold để người dùng xác nhận.

## Definition of Done

Theo Issue #3. CI chưa tồn tại → "GitHub Actions CI đạt Hard Gates" là N/A.

## Completion Summary

- **Pull Request:** PR #4 (`docs/issue-3-workflow-rules`), merged 2026-12-15.
- **Merge commit:** `defe564` trên `main`. Ghi chú (Info): PR #4 được merge bằng *merge commit* thay vì *squash* như OVR-12 quy định; không viết lại lịch sử. Ghi bổ sung trong Issue #5 (theo OVR-13, không commit vào nhánh đã merge).
- **Test results:** TC-01…TC-06 PASS (chạy lại 2026-12-15); không có `NOT RUN`.
- **Acceptance Criteria:** AC-01…AC-08 đạt.
- **Vấn đề còn tồn tại:** chưa có cưỡng chế kỹ thuật cho quy tắc Git; nhánh cũ còn trên remote.
- **Trạng thái cuối cùng:** Done — PR #4 đã merge (`defe564`).
