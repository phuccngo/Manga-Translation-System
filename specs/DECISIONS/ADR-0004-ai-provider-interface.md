# ADR-0004: AI Provider Interface — Ollama, ChatGPT Browser, Manual

- **Trạng thái:** Accepted (ChatGPT Browser Provider phụ thuộc kết quả spike)
- **Ngày:** 2026-12-12
- **Issue:** #1

## Bối cảnh

Người dùng muốn dùng ChatGPT miễn phí qua giao diện web và Ollama local. Máy không có GPU. Điều khoản sử dụng của OpenAI cấm trích xuất output bằng phương tiện tự động/lập trình; giao diện web không phải API ổn định. Người dùng đã được thông báo và chấp nhận rủi ro.

## Quyết định

Interface chung `TranslationProvider.translate(batch) -> result`, các implementation:

1. **OllamaProvider** — HTTP `localhost:11434`, structured JSON output, model cấu hình. Model mặc định chọn sau spike đo tốc độ/chất lượng trên CPU.
2. **ChatGPTBrowserProvider** — Playwright, persistent profile do người dùng tự đăng nhập. Chỉ xây sau spike xác minh: tạo Project/new chat, phát hiện phản hồi hoàn tất, phát hiện lỗi/giới hạn. Không bypass CAPTCHA, rate limit, giới hạn sử dụng.
3. **ManualProvider** — xuất prompt + context, người dùng dán kết quả. Luôn có.
4. **FakeProvider** — deterministic cho test.

Quy tắc chung: idempotency key; trạng thái `pending/sent/awaiting/received/validated/failed/unknown`; `unknown` không tự gửi lại; không tự chuyển provider khi lỗi; output JSON theo `region_id` qua validator.

## Phương án đã cân nhắc

- **API trả phí (OpenAI/Anthropic/Gemini):** ổn định nhất nhưng tốn chi phí; có thể thêm sau qua cùng interface.

## Hệ quả và rủi ro

- **ToS:** tài khoản ChatGPT có thể bị hạn chế/khóa. Rủi ro do người dùng chấp nhận.
- **Độ bền:** DOM thay đổi làm hỏng adapter; cần nhận diện lỗi rõ ràng và dừng.
- **Ollama CPU:** model 7–8B Q4 ước 3–8 token/s; một chapter có thể mất vài phút.

## Việc cần xác minh

- Spike Ollama (ASM-04), spike ChatGPT browser (ASM-05).
