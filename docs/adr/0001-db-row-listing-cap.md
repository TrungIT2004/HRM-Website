# ADR 0001 — Liệt kê đủ dòng dữ liệu cá nhân trong câu trả lời chatbot

- **Trạng thái:** Chấp nhận (2026-12-16)
- **Phạm vi:** `ai-service/src/sql/executor.py`, `ai-service/src/chat/chat_service.py` (`DB_SYSTEM_PROMPT`)
- **Liên quan:** `docs/chatbot-prompts-audit.md` mục 7 (Đợt 3), `docs/chatbot-prompts-baseline.md` mục 7

## Bối cảnh

Người dùng hỏi *"liệt kê các ngày đi làm trong tháng 8, từng ngày kèm giờ vào, giờ ra và tổng số giờ"*.
Màn hình chấm công có 22 ngày (03→31/08), chatbot chỉ liệt kê **10 ngày đầu (03→14/08)** và trình bày
như danh sách đầy đủ ("Dưới đây là chi tiết thời gian đi làm…").

Điều tra:

1. **Không phải giới hạn output token.** `_ans_config.max_output_tokens = 8192`
   (`chat_service.py`), 22 bullet chỉ ~500 token; câu trả lời của model kết thúc gọn gàng.
2. **Nguyên nhân:** `executor.summarize_result()` (`executor.py:325-332`) gửi cho LLM
   dòng header `số dòng: {row_count}` (tổng thật, 22) nhưng body chỉ nối `result["rows"][:10]`.
   `DB_SYSTEM_PROMPT` không dặn gì về việc liệt kê thiếu, nên model không biết mình đang thiếu.
   `chat_service._run_text2sql()` gọi `summarize_result({"rows": rows, "row_count": len(rows)}, tables)`
   với `rows` đã đủ 22 dòng; `_db_stream_prompt` chèn nguyên văn `db_summary` vào prompt composer.
3. **Hai cắt âm thầm khác cùng chuỗi:**
   - `MAX_ROWS = 100` (`executor.py:28`): `validate_sql` tự thêm `LIMIT 100` nếu SQL chưa có LIMIT;
     `run_hrm_query` trả `rows[:100]` và `row_count = len(rows)` tính sau khi cắt ⇒ khi >100 dòng
     header không cho biết đã bị cắt.
   - `_JARGON` (`executor.py:228`): `\d+\s*(?:dòng|bản ghi|records?)` → `"chưa có dữ liệu"`.
     Nếu câu trả lời ghi "22 dòng" thì `scrub_jargon` (chạy ở `_answer_with_db` và luồng stream)
     đổi thành "chưa có dữ liệu" — cản trở mọi hướng sửa muốn LLM nói tổng số dòng.

## Quyết định

1. **Đưa đủ dòng cho composer.** `summarize_result` bỏ `[:10]`, nối toàn bộ `rows`
   (tối đa `MAX_ROWS = 100` do `run_hrm_query` đã chặn). Khi `len(rows) >= MAX_ROWS` thì thêm dòng
   `(LƯU Ý: kết quả đã chạm giới hạn 100 dòng — có thể còn dữ liệu chưa hiển thị; ...)`.
2. **Giữ trần 100 dòng** và **không** chạy `COUNT(*)` để biết tổng chính xác: khi chạm đúng 100
   dòng thì chấp nhận câu "có thể còn dữ liệu chưa hiển thị" (`shortcut:` nằm ở chú thích
   `summarize_result`; nâng trần nếu về sau cần liệt kê dài hơn 100 dòng).
   Lý do không nâng trần ~400: 366 bullet ≈ 7k token, sát/vượt `max_output_tokens=8192` → bị cắt giữa
   câu, tái hiện đúng lỗi đang sửa.
3. **LLM vẫn là nơi soạn câu trả lời**; thêm vào `DB_SYSTEM_PROMPT` đoạn:
   `LIỆT KÊ ĐẦY ĐỦ: khi [DỮ LIỆU CÁ NHÂN] có nhiều dòng, liệt kê đủ từng dòng đúng theo dữ liệu, không gộp, không bỏ sót, không thêm dòng không có. Nếu dữ liệu ghi đã chạm giới hạn (có thể còn dữ liệu chưa hiển thị) thì nói rõ điều đó và gợi ý người dùng thu hẹp khoảng thời gian.`
4. **Thu hẹp `_JARGON`** từ `\d+\s*(?:dòng|bản ghi|records?)` xuống `\b0\s*(?:dòng|bản ghi|records?)`
   — chỉ thay câu đếm 0 mang từ ngữ DB, không phá số đếm thật.
5. **Test tại seam** `summarize_result` và `scrub_jargon`: `ai-service/tests/test_summarize_result.py`.

### Phương án bị loại

- **Chỉ tăng `[:10]` lên 30/50:** vẫn cắt âm thầm khi vượt, chỉ đẩy ngưỡng.
- **Nâng `MAX_ROWS` lên 400 cho đủ năm:** rủi ro vượt `max_output_tokens` (mục 2 ở Quyết định).
- **Chạy thêm `COUNT(*)` để biết tổng:** SQL do LLM sinh nên phải bọc subquery, đụng validate/guardrail —
  không đáng cho một câu "có thể còn".
- **App tự render danh sách deterministic thay cho LLM:** cần nhận diện câu hỏi liệt kê + format + SSE events,
  sửa nhiều hơn mà không cần cho nhu cầu hiện tại.

## Hệ quả

- Prompt composer lớn thêm theo số dòng: ~30 dòng ≈ vài trăm token; tối đa 100 dòng ≈ vài nghìn token
  (trong ngữ cảnh Gemini hiện tại vẫn dư sức). Không tăng `max_output_tokens`.
- Khi kết quả đúng tròn 100 dòng (hiếm) bot vẫn thêm câu "có thể còn dữ liệu chưa hiển thị" —
  chấp nhận.
- Trường hợp >100 dòng: người dùng được báo thu hẹp khoảng thời gian thay vì nhận danh sách thiếu im lặng.
- LLM vẫn có thể sót 1 dòng khi liệt kê rất dài (xác suất thấp); chưa có kiểm tra deterministic —
  chấp nhận theo Q5(a), cân nhắc lại nếu eval lộ lỗi.
- Không đổi schema câu trả lời API, không đổi `temperature/top_p/top_k` hay `max_output_tokens`.

## Thuật ngữ (glossary)

- **`[DỮ LIỆU CÁ NHÂN]`**: khối text `summarize_result` tạo ra và chèn vào prompt composer nhánh CSDL:
  dòng header (`bảng: ...; số dòng: N`), mỗi dòng dữ liệu 1 JSON, và (nếu chạm trần) dòng `LƯU Ý`.
- **Chạm trần (MAX_ROWS)**: `len(rows) >= 100` — đã đạt giới hạn văn bản hoá; không có nghĩa dữ liệu
  chắc chắn còn dòng khác.
- **Composer**: bước LLM sinh câu trả lời tự nhiên từ `[DỮ LIỆU CÁ NHÂN]` (+ tài liệu nếu có);
  dùng chung prompt `_db_stream_prompt` cho cả sync và stream.
