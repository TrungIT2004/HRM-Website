# -*- coding: utf-8 -*-
"""Toàn bộ câu trả lời cố định của chatbot — 1 chỗ duy nhất để sửa lời.

Quy ước: module này chỉ chứa CHỮ hiển thị cho người dùng. Logic (route, cờ
confidence, cách ghép event SSE) giữ ở chat_service.py. Ngoại lệ có chủ ý:
NO_INFO_MARKERS nằm ngay dưới NOT_FOUND_ANSWER vì sửa câu từ chối là phải sửa
marker cùng lúc (nếu không, cache và _refusal_cleanup sẽ bỏ sót).
"""

# Nhãn công ty lặp ở câu chào + năng lực. Đổi khách triển khai thì sửa ở đây.
COMPANY = "Công ty Cổ phần Viễn thông ACT"

GREETING_ANSWER = (
    f"Chào bạn! Tôi là Trợ lý AI Quản trị Nhân sự của {COMPANY}. "
    "Bạn cần hỗ trợ gì về quy chế, lương, phép, chấm công hay thông tin cá nhân hôm nay?"
)

CAPABILITY_ANSWER = (
    f"Tôi là Trợ lý AI Quản trị Nhân sự của **{COMPANY}**.\n\n"
    "Tôi có thể giúp bạn:\n"
    "1. **Trả lời câu hỏi về tài liệu nội bộ** mà bạn được phép xem: quy chế, nội quy, chính sách, thủ tục (nghỉ phép, lương thưởng, chấm công, bảo hiểm, hợp đồng, xe công tác, văn phòng phẩm, IT...).\n"
    "2. **Tra cứu dữ liệu cá nhân của bạn**: ngày phép còn lại, lương/thưởng/phụ cấp, chấm công/OT, hợp đồng, tài khoản ngân hàng, đơn nghỉ phép, đánh giá hiệu suất, tài sản được cấp, lịch làm việc/ca, v.v.\n"
    "3. **Tra danh bạ công khai** của đồng nghiệp: SĐT, email, phòng ban, chức danh, ca làm việc, trạng thái hôm nay.\n\n"
    "**Lưu ý**: Tôi chỉ tra được dữ liệu của **chính bạn** (lương, phép, hợp đồng...). Câu hỏi về đồng nghiệp (lương, thưởng, phép của người khác) sẽ bị từ chối theo quy định bảo mật.\n\n"
    "Bạn hãy hỏi trực tiếp nhé — ví dụ: \"Tôi còn bao nhiêu ngày phép?\", \"Quy định nghỉ cưới được mấy ngày?\", \"SĐT trưởng phòng Kế Toán là gì?\""
)

# Hỏi dữ liệu NGƯỜI KHÁC (giai đoạn 1 chỉ tra chính mình).
OUT_OF_SCOPE_ANSWER = (
    "Rất tiếc, tôi chỉ được phép tra cứu dữ liệu của chính bạn. "
    "Câu hỏi về đồng nghiệp hoặc phòng ban khác vui lòng liên hệ trực tiếp với Phòng Nhân sự (HR)."
)

# Chưa đăng nhập (không có user_id): không tra được dữ liệu cá nhân lẫn phòng/ca.
LOGIN_REQUIRED_ANSWER = "Bạn cần đăng nhập để tôi tra được dữ liệu của bạn."

# Không retrieval được căn cứ nào đủ điểm (nhánh tài liệu). Chỉ nói "chưa tìm thấy":
# điều kiện thật là top1 < 0.60, không phải "công ty không có quy định này".
NOT_FOUND_ANSWER = (
    "Rất tiếc, tôi chưa tìm thấy đoạn quy định nội bộ nào phù hợp với câu hỏi này. "
    "Bạn vui lòng liên hệ trực tiếp với Phòng Nhân sự (HR) để được hướng dẫn chi tiết."
)

# Câu trên là suy đoán của LLM, không phải kết luận từ tài liệu → không cache,
# không gắn citations, hạ confidence. Sửa NOT_FOUND_ANSWER thì sửa cả đây.
NO_INFO_MARKERS = ("chưa tìm thấy đoạn quy định",
                   "không có thông tin quy định", "không có quy định về câu hỏi",
                   "liên hệ trực tiếp với phòng nhân sự")

# Text-to-SQL lỗi/không sinh được SQL (nhánh DB_ONLY dừng hẳn).
DB_UNAVAILABLE_ANSWER = (
    "Tôi chưa tra được dữ liệu của bạn lúc này. "
    "Bạn thử lại sau hoặc liên hệ Phòng Nhân sự (HR)."
)

# Không gọi được LLM (hết key / 429 / timeout / trả rỗng).
LLM_ERROR_ANSWER = (
    "Hệ thống AI hiện đang bận hoặc gặp sự cố kết nối. Bạn vui lòng thử lại sau giây lát."
)

# Regex/guard chặn prompt injection — nói trung tính, không buộc tội nhân viên.
INJECTION_BLOCKED_ANSWER = "Yêu cầu này không được xử lý. Bạn vui lòng diễn đạt lại câu hỏi giúp mình."


def semantic_blocked(reason: str) -> str:
    """Bỏ nhãn "BI KHOA:" của guard — đó là chữ của máy, không phải để nhân viên đọc."""
    return ("Cảnh báo bảo mật: Yêu cầu của bạn đã bị từ chối. Lý do: "
            + (reason or "câu hỏi không phù hợp với trợ lý nhân sự."))


# =========================================================================
# DANH BẠ (nhánh DIRECTORY — ghép text, không qua LLM)
# =========================================================================

DIR_CARD_HEADER = "Thông tin danh bạ:"
DIR_NO_DEPT = "Tôi chưa xác định được phòng ban của bạn. Bạn liên hệ Phòng Nhân sự (HR) để xác nhận."
DIR_NO_SHIFT = ("Bạn chưa được xếp ca nên tôi không tìm được người cùng ca. "
                "Bạn liên hệ Phòng Nhân sự (HR).")
DIR_NO_MATCH = ("Không tìm thấy nhân viên nào khớp. Bạn kiểm tra lại chính tả "
                "hoặc cho mình họ tên đầy đủ (ví dụ: SĐT anh Nguyễn Văn Hùng là gì?).")


def dir_empty(label: str) -> str:
    return f"{label}: hiện chưa có dữ liệu. Bạn liên hệ Phòng Nhân sự (HR) để xác nhận."


def dir_title_ambiguous(count: int) -> str:
    return (f"Có {count} người cùng chức danh này. Bạn cho mình thêm "
            "phòng ban hoặc họ tên để tôi tra chính xác.")


def dir_many_matches(span: str) -> str:
    return (f"Tìm thấy nhiều người tên gần giống “{span}”\n"
            "Bạn hỏi ai trong số trên? Cho mình họ tên đầy đủ.")


def dir_resigned(name: str) -> str:
    return (f"{name} đã nghỉ việc tại công ty. Bạn liên hệ Phòng Nhân sự (HR) "
            "nếu cần thông tin bàn giao.")


def dir_headline(headline: str, count: int) -> str:
    return f"{headline} ({count} người):"


def dir_schedule_work(stamp: str, start: str, end: str) -> str:
    return f"→ {stamp}: Đi làm ({start}–{end})."


def dir_schedule_off(stamp: str) -> str:
    return f"→ {stamp}: Nghỉ — không phải ngày làm việc."


def dir_schedule_today(name: str, status: str) -> str:
    return f"→ Hôm nay {name} {status.lower()}."
