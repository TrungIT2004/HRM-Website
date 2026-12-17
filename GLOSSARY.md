# GLOSSARY — HRM AI Service (chatbot guard rails)

Guard rail — A control (input filter, system-prompt rule, refusal path, relevance gate, or citation check) that keeps the chatbot's answers inside company policy and out of other people's personal data.

Prompt injection — An attempt to override the system instructions via user input (e.g. "ignore all previous instructions", "reveal your system prompt", "act as DAN"). Detected at Layer 1 by regex in `INJECTION_PATTERNS` (`chat_service.py:227`) and at Layer 2 semantically via `check_input_safety()` (`chat_service.py:510`) using Gemini 3.1 Flash Lite.

Semantic guard — `check_input_safety()` method (`chat_service.py:510`). Chạy Lớp 1 regex trước; nếu qua thì gọi Lớp 2 qua Gemini (`SEMANTIC_GUARD_SYSTEM`, `chat_service.py:497`) để phân loại câu hỏi là AN TOAN hoặc BI KHOA. Fail-open nếu LLM lỗi (chỉ giữ kết quả Lớp 1).

Input safety warning — Thông báo từ chối tiếng Việt trả về khi `check_input_safety()` phát hiện vi phạm. Được gọi ở đầu cả hai pipeline `answer_query()` (line ~2100) và `answer_query_stream()` (line ~2410).

Out-of-scope — A request for another person's HR data (salary, leave, contract, etc.). Phase 1 only allows self-lookup; these are refused with `OUT_OF_SCOPE_ANSWER` (`src/chat/responses.py`).

Login required — Câu trả lời `LOGIN_REQUIRED_ANSWER` (`src/chat/responses.py`) khi request chạm dữ liệu cá nhân/phòng-ca mà không có `user_id` (ANONYMOUS). Khác `OUT_OF_SCOPE_ANSWER`: người dùng hỏi đúng dữ liệu của mình nhưng chưa đăng nhập.

Self-data isolation — The rule that only the authenticated user's own personal data may be queried through Text-to-SQL; enforced by `user_id` binding and the ANONYMOUS check (`chat_service.py`).

Soft band — **Đã xoá 2026-12-16.** `SOFT_THRESHOLD == RELEVANCE_THRESHOLD == 0.60` nên không còn vùng `[SOFT, RELEVANCE)`; dưới ngưỡng là từ chối bằng `NOT_FOUND_ANSWER`. Cách bật lại: xem chú thích `shortcut:` tại `SOFT_THRESHOLD` (`chat_service.py`) và `docs/adr/`.

Hard refusal — Relevance below `SOFT_THRESHOLD` (0.60) with no DB data: the chatbot refuses with `NOT_FOUND_ANSWER` ("chưa tìm thấy đoạn quy định nội bộ nào phù hợp") and points the user to HR.

Row listing cap — Nhánh CSDL chỉ đưa cho composer tối đa `MAX_ROWS = 100` dòng (`src/sql/executor.py`); `summarize_result` đưa **đủ** các dòng đó, chạm trần thì thêm dòng `LƯU Ý: ... có thể còn dữ liệu chưa hiển thị`. Quyết định: `docs/adr/0001-db-row-listing-cap.md`.

Citation verification — Deterministic check (`_verify_answer`, `chat_service.py:1343`) that each answer sentence is grounded in retrieved document chunks (≥35% content-word overlap, numbers and proper nouns must match). Counts dropped claims only; does not block the answer.

Directory (public) — The read-only, fixed-SQL colleague directory branch. Only the two public tabs are selectable (contact info, shift/attendance); the three sensitive tabs (ID, contract, salary) are never SELECTed (`chat_service.py:1608`).

Content filter — The LLM provider's own safety filter (e.g. NVIDIA `finish_reason == "content_filter"`). Handled as an error, not a configurable policy (`chat_service.py:790-791`).
