# HANDOFF — ISSUE-1

## Issue information

- **Issue:** #1 `[DOCS] Discovery & foundation documents` — https://github.com/phuccngo/Manga-Translation-System/issues/1
- **Branch:** `docs/issue-1-discovery-foundation`
- **Labels:** docs, priority:high, size:medium, status:in-review
- **Trạng thái:** In Review — PR #2 https://github.com/phuccngo/Manga-Translation-System/pull/2 (chờ người dùng review/merge)
- **Bắt đầu:** 2026-12-13 (người dùng duyệt Issue và yêu cầu triển khai)

## Objective

Tạo bộ tài liệu nền tảng và cấu hình quy trình, ghi lại kết quả Discovery đã được thống nhất, để các phiên sau làm việc dựa trên tài liệu bền vững.

## Scope

In scope: CLAUDE.md, README.md, docs/ (ARCHITECTURE, DEVELOPMENT, TESTING, CI-CD), specs/ (REQUIREMENTS, ROADMAP, source/master-prompt.md, DECISIONS/, handoff/), .github/ (issue template, PR template), .claude/settings.json, .gitignore, .env.example.

Out of scope: code nghiệp vụ, scaffold Python, Git hooks, GitHub Actions, database, model, spike.

## Acceptance Criteria

- [ ] AC-01: Tất cả file in-scope tồn tại trên branch.
- [ ] AC-02: `.claude/settings.json` hợp lệ, có `showClearContextOnPlanAccept: true`.
- [ ] AC-03: Link nội bộ trong tài liệu không gãy.
- [ ] AC-04: REQUIREMENTS.md có mục Overrides đầy đủ.
- [ ] AC-05: `.gitignore` loại trừ `.env`, `data/`, `cache/`, browser profile; `.env.example` không có giá trị thật.
- [ ] AC-06: PR `Closes #1` được tạo, chưa merge.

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
| Quy ước nhánh (merge thay rebase, squash merge, `spike/`) | Đề xuất của subagent tư vấn — **chưa được người dùng xác nhận rõ** | OVR-12 (đánh dấu Đề xuất), DEVELOPMENT.md §3 |
| Trạng thái Issue tạm dùng label `status:*` | Claude (do GitHub Issue chỉ có open/closed) — **chờ người dùng quyết định có dùng GitHub Projects không** | DEVELOPMENT.md §1.2 |
| `specs/source/master-prompt.md`: template §5.5 thay bằng link tới file template để tránh hai bản sao | Claude | Ghi chú đầu file |

## Progress

- [x] Tạo labels trên GitHub (17 label).
- [x] Tạo Issue #1, chuyển `status:in-progress`.
- [x] Tạo branch từ `main` mới nhất.
- [x] Viết toàn bộ tài liệu in-scope.
- [x] Kiểm tra (JSON, link, gitignore, secret).
- [x] Commit, push, mở PR #2.
- [ ] Người dùng review và merge PR #2.

## Files changed

`.claude/settings.json`, `.env.example`, `.gitignore`, `.github/ISSUE_TEMPLATE/standard-issue.md`, `.github/pull_request_template.md`, `CLAUDE.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `docs/TESTING.md`, `docs/CI-CD.md`, `specs/REQUIREMENTS.md`, `specs/ROADMAP.md`, `specs/source/master-prompt.md`, `specs/DECISIONS/README.md`, `specs/DECISIONS/ADR-TEMPLATE.md`, `specs/DECISIONS/ADR-0001…0007`, `specs/handoff/ISSUE-1.md`.

## Commits

- `0f988f1` chore: add repo config, issue and PR templates
- `2892c38` docs: add CLAUDE.md, README and architecture/development/testing/CI docs
- `db88dff` docs: add requirements, roadmap, ADRs, master prompt and ISSUE-1 handoff
- (commit cập nhật HANDOFF này)

## Tests & results (2026-12-13)

| TC | Lệnh | Kết quả |
|---|---|---|
| TC-01 | `python -m json.tool .claude/settings.json` | PASS |
| TC-02 | Script kiểm tra link markdown nội bộ + anchor (scratchpad, không commit) | PASS — 0 link gãy |
| TC-03 | `git check-ignore -v .env data/x cache/x browser-profile/a` | PASS — cả 4 bị ignore |
| TC-04 | grep pattern secret trên diff staged | PASS — chỉ khớp từ ngữ trong tài liệu, không có giá trị secret (gitleaks chưa cài) |

AC-01…AC-06: đạt (PR #2 đã mở, chưa merge).

## Self-review

| Mức | Phát hiện | Xử lý |
|---|---|---|
| Medium | CLAUDE.md ghi quy ước merge/squash như đã chốt trong khi OVR-12 chưa được xác nhận | Đã thêm ghi chú "đề xuất, chờ xác nhận" |
| Low | Git cảnh báo LF→CRLF trên Windows; chưa có `.gitattributes` | Ngoài phạm vi; đề xuất thêm `.gitattributes` trong Issue scaffold |
| Info | `master-prompt.md` không hoàn toàn nguyên văn (template §5.5 thay bằng link) | Ghi rõ ở đầu file |
| Info | Không có Critical/High | — |

## Open issues

- Người dùng cần xác nhận quy ước nhánh (OVR-12) và cách quản lý trạng thái Issue (label hay GitHub Projects — cần `gh auth refresh -s project`).
- `gh` chưa có trong PATH (`C:\Program Files\GitHub CLI\gh.exe`).

## Blockers & risks

- Không có blocker.
- Rủi ro: tài liệu mô tả công nghệ chưa qua spike — đã đánh dấu "cần spike"/`Proposed`.

## Remaining work

Chờ người dùng review PR #2; xử lý góp ý nếu có (commit mới trên cùng nhánh, không force push).

## Next step

Sau khi PR #1 được người dùng merge: cập nhật HANDOFF = Completed; đề xuất Issue P0 tiếp theo (project scaffold) để người dùng xác nhận.

## Definition of Done

Theo Issue #1. CI chưa tồn tại → mục "GitHub Actions CI đạt Hard Gates" là N/A cho Issue này.

## Completion Summary

(chỉ cập nhật khi hoàn thành)
