# ADR-0007: Bảng tổng hợp phát hành thay cho chọn mặc định

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Master Prompt đề xuất tự gợi ý ngôn ngữ/nhóm dựa trên "chapter mới nhất". PoC cho thấy: chapter licensed có `externalUrl` và không tải được; số chapter có thể null/thập phân; một chapter có thể có nhiều nhóm. Tự chọn dễ gây sai. Người dùng quyết định hiển thị bảng tổng hợp và tự chọn (OVR-05).

## Quyết định

- Hiển thị: chapter lớn nhất đã phát hành (chỉ readable); theo ngôn ngữ (loại `vi`): chapter lớn nhất, số chapter, cập nhật gần nhất; theo nhóm (tập group): khoảng chapter đã dịch dạng gọn, chapter lớn nhất, số chapter, upload gần nhất, số bản chỉ có link ngoài.
- Bản chỉ có `externalUrl`: hiển thị, đánh dấu "không tải được", không cho chọn.
- Hệ thống không tự chọn; chỉ sắp xếp để dễ đọc.
- Dữ liệu lấy bằng `/chapter` theo từng ngôn ngữ, phân trang, tôn trọng rate limit, có cache.

## Hệ quả

- Truyện nhiều chapter × nhiều ngôn ngữ → nhiều request; cần cache và hiển thị tiến độ (ASM-02).
