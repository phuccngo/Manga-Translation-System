---
name: Standard Development Issue
about: Template thống nhất cho mọi công việc phát triển Manga Translation System
title: "[TYPE] "
labels: ""
assignees: ""
---

# Objective

Mô tả ngắn gọn kết quả cần đạt được sau khi hoàn thành Issue.

# Background / Context

## Vấn đề hiện tại

Mô tả vấn đề, nhu cầu hoặc lý do cần thực hiện công việc này.

## Bối cảnh kỹ thuật

- Module liên quan:
- Tình trạng hiện tại:
- Tài liệu tham khảo:
- Issue liên quan:

# Scope

## In scope

- [ ] Công việc nằm trong phạm vi Issue.
- [ ] ...

## Out of scope

- Những công việc không thuộc phạm vi Issue.
- Những cải tiến có thể thực hiện trong Issue khác.

# Requirements

## Functional requirements

- [ ] FR-01:
- [ ] FR-02:

## Non-functional requirements

- [ ] NFR-01:
- [ ] NFR-02:

# Technical Considerations

## Các module bị ảnh hưởng

-

## Phương án kỹ thuật dự kiến

Mô tả phương án ban đầu nếu đã xác định. Nếu chưa xác định, ghi rõ cần nghiên cứu trong quá trình phân tích Issue.

## Architectural constraints

- Những interface hoặc bất biến phải được giữ nguyên.
- Những module không được phép thay đổi nếu không có lý do và phê duyệt.
- Các yêu cầu tương thích ngược nếu có.

# Dependencies

- Depends on:
- Related Issues:
- External dependencies:

Nếu không có, ghi `None`.

# Acceptance Criteria

Các điều kiện cụ thể để xác định Issue đã hoàn thành.

- [ ] AC-01:
- [ ] AC-02:
- [ ] AC-03:

Acceptance Criteria phải kiểm chứng được, tránh các mô tả mơ hồ như "hoạt động tốt" hoặc "tối ưu".

# Test Cases

| ID | Scenario | Expected Result | Test Type |
|---|---|---|---|
| TC-01 | | | Unit |
| TC-02 | | | Integration |
| TC-03 | | | Regression |

Bổ sung test case khi cần. Không bắt buộc phải có đủ mọi loại test nếu không phù hợp với phạm vi Issue.

# Risks and Edge Cases

- Rủi ro kỹ thuật:
- Trường hợp biên:
- Khả năng ảnh hưởng đến dữ liệu hiện có:
- Phương án xử lý lỗi:

# Definition of Done

- [ ] Tất cả Acceptance Criteria đã đạt.
- [ ] Code nằm đúng phạm vi Issue.
- [ ] Test phù hợp đã được bổ sung hoặc cập nhật.
- [ ] Các test bắt buộc đã chạy thành công.
- [ ] Lint, formatting và type checking đạt yêu cầu nếu áp dụng.
- [ ] Không còn lỗi Critical hoặc High chưa được xử lý.
- [ ] Đã self-review toàn bộ thay đổi.
- [ ] Không có secret hoặc dữ liệu không được phép commit.
- [ ] Tài liệu liên quan đã được cập nhật.
- [ ] HANDOFF của Issue đã được cập nhật.
- [ ] Pull Request đã được tạo và liên kết với Issue.
- [ ] GitHub Actions CI đạt Hard Gates.
- [ ] Tôi đã review và phê duyệt merge.

# Implementation Notes

Phần này được cập nhật trong quá trình thực hiện:

- Các quyết định kỹ thuật:
- Các thay đổi so với thiết kế ban đầu:
- Các vấn đề phát sinh:
- Các giới hạn còn tồn tại:

# Handoff

HANDOFF tương ứng:

`specs/handoff/ISSUE-{id}.md`

Quy tắc: Một Issue chỉ có một HANDOFF. HANDOFF được sử dụng xuyên suốt tất cả phiên Claude Code cho Issue này.

# Completion Summary

Chỉ cập nhật khi hoàn thành:

- Pull Request:
- Merge commit:
- Test results:
- Các Acceptance Criteria đã đạt:
- Các vấn đề còn tồn tại:
- Trạng thái cuối cùng:
