# HANDOFF — ISSUE-1

## Issue information

- **Issue:** #1 `[DOCS] Discovery & foundation documents` — https://github.com/phuccngo/Manga-Translation-System/issues/1
- **Branch:** `docs/issue-1-discovery-foundation`
- **Labels:** docs, priority:high, size:medium (`status:in-review` đã gỡ 2026-12-14 khi Issue đóng)
- **Trạng thái:** **Completed** — PR #2 https://github.com/phuccngo/Manga-Translation-System/pull/2 đã merge 2026-12-14; Issue #1 closed. (Cập nhật trong Issue #3, theo OVR-13.)
- **Bắt đầu:** 2026-12-13 (người dùng duyệt Issue và yêu cầu triển khai)

## Objective

Tạo bộ tài liệu nền tảng và cấu hình quy trình, ghi lại kết quả Discovery đã được thống nhất, để các phiên sau làm việc dựa trên tài liệu bền vững.

## Scope

In scope: CLAUDE.md, README.md, docs/ (ARCHITECTURE, DEVELOPMENT, TESTING, CI-CD), specs/ (REQUIREMENTS, ROADMAP, source/master-prompt.md, DECISIONS/, handoff/), .github/ (issue template, PR template), .claude/settings.json, .gitignore, .env.example.

Out of scope: code nghiệp vụ, scaffold Python, Git hooks, GitHub Actions, database, model, spike.

## Acceptance Criteria

- [x] AC-01: Tất cả file in-scope tồn tại trên branch.
- [x] AC-02: `.claude/settings.json` hợp lệ, có `showClearContextOnPlanAccept: true`.
- [x] AC-03: Link nội bộ trong tài liệu không gãy.
- [x] AC-04: REQUIREMENTS.md có mục Overrides đầy đủ.
- [x] AC-05: `.gitignore` loại trừ `.env`, `data/`, `cache/`, browser profile; `.env.example` không có giá trị thật.
- [x] AC-06: PR `Closes #1` được tạo, chưa merge.

(Trạng thái AC cập nhật ở mục Tests & results.)

## Technical design

Theo Discovery plan đã được duyệt (2026-12-12), ghi tại `docs/ARCHITECTURE.md` và ADR-0001…0007.

## Decisions

| Quyết định | Nguồn | Ghi tại |
|---|---|---|
| ChatGPT Browser giữ lại (chấp nhận rủi ro ToS) + Ollama + Manual | Người dùng | ADR-0004, OVR-08 |
| CPU-only, local web UI, MVP English | Người dùng | REQUIREMENTS §2 |
| PostgreSQL | Người dùng | ADR-0002, OVR-07 |
| Coverage 70% / 80% code mới | Người dùng | OVR-11, CI-CD.md |
| Link-only reference, context theo bộ truyện, loại MangaDex `vi`, version + checksum, bảng tổng hợp, long-strip ngoài phạm vi | Người dùng | OVR-01…06, ADR-0005, ADR-0007 |
| `externalUrl` không cho chọn; nguồn = tập group | Người dùng | OVR-09, OVR-10 |
| Quy ước nhánh (merge thay rebase, squash merge, `spike/`) | Subagent tư vấn đề xuất; **người dùng xác nhận 2026-12-14** | OVR-12, CLAUDE.md §7, DEVELOPMENT.md §3 |
| Trạng thái Issue dùng label `status:*`, chưa dùng GitHub Projects | **Người dùng xác nhận 2026-12-14** | DEVELOPMENT.md §1.2 |
| `specs/source/master-prompt.md`: template §5.5 thay bằng link tới file template để tránh hai bản sao | Claude | Ghi chú đầu file |

## Progress

- [x] Tạo labels trên GitHub (17 label).
- [x] Tạo Issue #1, chuyển `status:in-progress`.
- [x] Tạo branch từ `main` mới nhất.
- [x] Viết toàn bộ tài liệu in-scope.
- [x] Kiểm tra (JSON, link, gitignore, secret).
- [x] Commit, push, mở PR #2.
- [x] Người dùng review và merge PR #2 (2026-12-14).

## Files changed

`.claude/settings.json`, `.env.example`, `.gitignore`, `.github/ISSUE_TEMPLATE/standard-issue.md`, `.github/pull_request_template.md`, `CLAUDE.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `docs/TESTING.md`, `docs/CI-CD.md`, `specs/REQUIREMENTS.md`, `specs/ROADMAP.md`, `specs/source/master-prompt.md`, `specs/DECISIONS/README.md`, `specs/DECISIONS/ADR-TEMPLATE.md`, `specs/DECISIONS/ADR-0001…0007`, `specs/handoff/ISSUE-1.md`.

## Commits

- `0f988f1` chore: add repo config, issue and PR templates
- `2892c38` docs: add CLAUDE.md, README and architecture/development/testing/CI docs
- `db88dff` docs: add requirements, roadmap, ADRs, master prompt and ISSUE-1 handoff
- `300b4c4` docs: update ISSUE-1 handoff with commits, tests and PR
- `e7b7b3c` Merge pull request #2 (merge vào `main`, 2026-12-14)
- `8a2bfc8` docs: confirm branch conventions (OVR-12) and status labels — **push sau khi PR #2 đã merge**, chỉ nằm trên `docs/issue-1-discovery-foundation`, không vào `main`. Nội dung được chuyển sang Issue #3 (commit `3120520`, cherry-pick, không sửa lịch sử).

## Tests & results (2026-12-13)

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-01 | `python -m json.tool .claude/settings.json` | PASS |
| TC-02 | Script kiểm tra link markdown nội bộ + anchor (scratchpad, không commit) | PASS — 0 link gãy |
| TC-03 | `git check-ignore -v .env data/x cache/x browser-profile/a` | PASS — cả 4 bị ignore |
| TC-04 | Quét secret bằng gitleaks | 2026-12-13: `NOT RUN` — gitleaks chưa cài; kiểm tra thay thế bằng grep trên diff staged không thấy secret (lúc đầu ghi nhầm là PASS). **2026-12-15 (trong Issue #3):** `gitleaks git --log-opts="--all"` (v8.30.1) → PASS — 12 commit, mọi nhánh, no leaks found. |

AC-01…AC-06: đạt (PR #2 đã mở, sau đó người dùng merge).

## Self-review

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Medium | CLAUDE.md ghi quy ước merge/squash như đã chốt trong khi OVR-12 chưa được xác nhận | Đã thêm ghi chú chờ xác nhận; người dùng xác nhận 2026-12-14 → đã đổi thành đã chốt |
| Low | Git cảnh báo LF→CRLF trên Windows; chưa có `.gitattributes` | Ngoài phạm vi; đề xuất thêm `.gitattributes` trong Issue scaffold |
| Info | `master-prompt.md` không hoàn toàn nguyên văn (template §5.5 thay bằng link) | Ghi rõ ở đầu file |
| Info | Không có Critical/High | — |

## Open issues

- `gh` chưa có trong PATH (`C:\Program Files\GitHub CLI\gh.exe`).

## Blockers & risks

- Không có blocker.
- Rủi ro: tài liệu mô tả công nghệ chưa qua spike — đã đánh dấu "cần spike"/`Proposed`.

## Remaining work

Không còn. Việc phát sinh sau merge (`8a2bfc8` không vào `main`, quy tắc PR/Git) xử lý ở Issue #3.

## Next step

Không có (Issue đã đóng). Issue kế tiếp: Issue #3; sau đó đề xuất Issue P0 project scaffold.

## Definition of Done

Theo Issue #1. CI chưa tồn tại → mục "GitHub Actions CI đạt Hard Gates" là N/A cho Issue này.

## Completion Summary

- **Pull Request:** PR #2 — merged 2026-12-14 08:53 UTC.
- **Merge commit:** `e7b7b3c`. Kiểu *merge commit*, không phải squash như OVR-12 quy định — ghi nhận, không cần sửa.
- **Test results:** TC-01…TC-03 PASS (2026-12-13). TC-04: `NOT RUN` lúc 2026-12-13 (gitleaks chưa cài); chạy bù 2026-12-15 trong Issue #3 → PASS, no leaks found.
- **Acceptance Criteria:** AC-01…AC-06 đạt.
- **Vấn đề còn tồn tại:** commit `8a2bfc8` (chốt OVR-12, label `status:*`) push sau khi merge nên không có trong `main` → chuyển sang Issue #3. Nhánh `docs/issue-1-discovery-foundation` giữ nguyên, người dùng tự quyết xóa hay giữ. Đề xuất `.gitattributes` vẫn để cho Issue scaffold.
- **Trạng thái cuối cùng:** Done (Issue #1 closed).
