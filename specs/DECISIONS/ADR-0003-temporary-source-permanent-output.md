# ADR-0003: Temporary Source + Permanent Output

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Ảnh nguồn đã có trên MangaDex; giữ bản sao lâu dài làm tăng dung lượng. Ảnh đã dịch là dữ liệu chính thức cần bảo toàn và đọc offline.

## Quyết định

- Lưu lâu dài: metadata nguồn (URL, MangaDex hash, SHA-256, version, trạng thái) trong DB; ảnh output trong `data/blobs/sha256/…` (content-addressed).
- Lưu tạm: ảnh nguồn, mask, ảnh trung gian trong `cache/jobs/<job_id>/`; TTL + giới hạn dung lượng; tùy chọn giữ để debug.
- Thay output: staged → validate → promote trong transaction; bản cũ chỉ `superseded` sau khi bản mới hợp lệ.
- Cleanup chỉ khi output tồn tại, đọc được, metadata đã commit, đã promote.
- Ảnh nguồn mất khỏi cache → tải lại từ URL và so SHA-256; không giả định URL còn sống.
- Chapter có version mới → diff checksum, tái sử dụng page không đổi.

## Phương án đã cân nhắc

- **Giữ toàn bộ ảnh nguồn:** an toàn khi xử lý lại nhưng tốn dung lượng; chỉ là tùy chọn debug.

## Hệ quả

- Xử lý lại sau khi ảnh nguồn bị xóa khỏi MangaDex có thể không thực hiện được — output cũ vẫn được giữ.
