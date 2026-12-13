# Architecture Decision Records

Mỗi quyết định kiến trúc quan trọng là một file `ADR-NNNN-<slug>.md`. Trạng thái: `Proposed` (chưa duyệt) · `Accepted` · `Superseded by ADR-XXXX` · `Rejected`. Không sửa nội dung ADR đã Accepted; tạo ADR mới để thay thế.

Mẫu: [ADR-TEMPLATE.md](ADR-TEMPLATE.md)

| ADR | Tiêu đề | Trạng thái |
|---|---|---|
| [0001](ADR-0001-modular-monolith-python.md) | Modular Monolith bằng Python 3.12 | Accepted |
| [0002](ADR-0002-postgresql-and-db-backed-jobs.md) | PostgreSQL và job engine dựa trên DB | Accepted |
| [0003](ADR-0003-temporary-source-permanent-output.md) | Temporary Source + Permanent Output | Accepted |
| [0004](ADR-0004-ai-provider-interface.md) | AI Provider Interface: Ollama, ChatGPT Browser, Manual | Accepted (ChatGPT Browser phụ thuộc spike) |
| [0005](ADR-0005-website-adapter-plugin-model.md) | Website Adapter dạng plugin, nguồn tham chiếu chỉ qua link | Accepted |
| [0006](ADR-0006-cpu-only-model-choices.md) | Lựa chọn model OCR/inpaint cho CPU | Proposed (chờ spike) |
| [0007](ADR-0007-release-summary-instead-of-default-selection.md) | Bảng tổng hợp phát hành thay cho chọn mặc định | Accepted |
