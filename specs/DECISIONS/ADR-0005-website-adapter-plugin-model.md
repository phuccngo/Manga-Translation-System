# ADR-0005: Website Adapter dạng plugin; nguồn tham chiếu chỉ qua link

- **Trạng thái:** Accepted
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Nguồn tham chiếu tiếng Việt là link tới bản dịch của cùng bộ truyện trên website bất kỳ. Mỗi website có cấu trúc riêng. Người dùng tự viết adapter. Không nhận file TXT (OVR-01). Context không dùng chéo giữa các bộ truyện (OVR-02).

## Quyết định

- Adapter đặt tại `adapters/websites/<site_id>/adapter.py` + `manifest.toml` (`site_id`, `version`, `contract_version`, `domains`).
- Contract: `fetch_chapter(url, options) -> ReferenceChapter` (đoạn text hoặc danh sách ảnh + metadata + provenance), định nghĩa bằng Pydantic trong `domain`.
- Nạp bằng importlib, chạy trong **subprocess có timeout**; output validate trước khi dùng; contract test chung cho mọi adapter.
- Adapter thiếu/lỗi/không trích xuất được → dừng, báo nguyên nhân; không fallback, không tạo dữ liệu thay thế.
- `reference_source.manga_id` bắt buộc; dữ liệu đã chuẩn hóa lưu độc lập với adapter.
- Không hard-code selector website trong module lõi; không xây scraper universal.

## Hệ quả

- Code adapter chạy với quyền người dùng — chỉ cài adapter do chính người dùng viết/tin cậy (ghi trong hướng dẫn).
- Website đổi cấu trúc → adapter lỗi rõ ràng, dữ liệu cũ không mất.
