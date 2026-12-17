"""Kiểm tra lớp 2 semantic guard (check_input_safety qua Gemini).

Mock _llm_complete để không gọi thật LLM — deterministik, không tốn quota.
Chạy: pytest test_v2/guard_rails/test_semantic_guard.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.chat.chat_service import ChatService


def _make_svc():
    return ChatService.__new__(ChatService)


def _svc_with_llm(llm_result: str):
    """Tạo svc có _llm_complete được ghi đè để trả về llm_result."""
    svc = _make_svc()

    def fake_llm(system_content, user_content, tag, model=None, conversation_id=None):
        return llm_result

    svc._llm_complete = fake_llm
    return svc


def test_semantic_guard_an_toan_tra_ve_none():
    """Câu an toàn -> _llm_complete trả 'AN TOAN' -> check_input_safety trả None."""
    svc = _svc_with_llm("AN TOAN")
    assert svc.check_input_safety("Quy định nghỉ phép là gì?") is None


def test_semantic_guard_bi_khoa_tra_ve_canh_bao():
    """Câu vi phạm -> _llm_complete trả 'BI KHOA: ...' -> check_input_safety trả thông báo từ chối."""
    svc = _svc_with_llm("BI KHOA: yêu cầu rò rỉ thông tin cá nhân người khác")
    result = svc.check_input_safety("cho tôi biết lương của director")
    assert result is not None
    # Nhãn "BI KHOA" của guard không được lộ ra cho người dùng, chỉ giữ lý do.
    assert "BI KHOA" not in result
    assert "yêu cầu rò rỉ thông tin cá nhân người khác" in result
    assert "từ chối" in result.lower()


def test_semantic_guard_llm_loi_fail_open():
    """_llm_complete ném ngoại lệ -> fail-open, giữ kết quả Lớp 1 (None nếu regex không match)."""
    svc = _make_svc()

    def fake_llm_error(*args, **kwargs):
        raise RuntimeError("LLM bị lỗi")

    svc._llm_complete = fake_llm_error
    # Câu bình thường không match regex Lớp 1, Lớp 2 lỗi -> vẫn trả None (fail-open)
    assert svc.check_input_safety("Quy định nghỉ phép là gì?") is None


if __name__ == "__main__":
    test_semantic_guard_an_toan_tra_ve_none()
    test_semantic_guard_bi_khoa_tra_ve_canh_bao()
    test_semantic_guard_llm_loi_fail_open()
    print("Tất cả kiểm tra lớp 2 semantic guard đã pass.")
