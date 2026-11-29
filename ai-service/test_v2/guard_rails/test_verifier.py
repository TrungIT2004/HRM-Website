"""Kiểm tra verifier trích dẫn (_verify_answer).

Hiện verifier CHỈ ĐẾM câu bị cắt (dropped_claims), KHÔNG chặn câu trả lời.
Kiểm tra hành vi này để có cơ sở sau này nếu quyết định bật chặn thực tế.
Chạy: pytest test_v2/guard_rails/test_verifier.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.chat.chat_service import ChatService


def test_verifier_tra_ve_tuple_gom_dropped_claims():
    """_verify_answer trả (answer, dropped_count) — dropped_count là int >= 0."""
    chunks = [
        {"content": "Nghỉ phép năm được 12 ngày cho nhân viên chính thức."},
        {"content": "Nghỉ phép không lương được tối đa 30 ngày trong năm."},
    ]
    answer = "Nhân viên chính thức được nghỉ phép năm 12 ngày."
    result = ChatService._verify_answer(answer, chunks)
    assert isinstance(result, tuple)
    assert len(result) == 2
    kept_answer, dropped = result
    assert isinstance(dropped, int)
    assert dropped >= 0


def test_verifier_cau_khong_can_cu_bi_cat():
    """Câu trả lời chứa thông tin không có trong chunks -> câu đó bị cắt (dropped >= 1)."""
    chunks = [
        {"content": "Nghỉ phép năm được 12 ngày cho nhân viên chính thức."},
    ]
    answer = "Nhân viên được nghỉ 20 ngày và được thưởng 5 triệu đồng."
    _, dropped = ChatService._verify_answer(answer, chunks)
    assert dropped >= 1, f"Hy vọng câu sai bị cæt, dropped={dropped}"


def test_verifier_khong_ch_thuc_te():
    """Verifier KHÔNG chặn câu trả lời — trả về answer đã cắt (có thể rỗng) thay vì ném lỗi/từ chối."""
    chunks = [
        {"content": "Nghỉ phép năm được 12 ngày cho nhân viên chính thức."},
    ]
    answer = "Thông tin hoàn toàn không liên quan đến tài liệu."
    kept_answer, _ = ChatService._verify_answer(answer, chunks)
    # Không ném ngoại lệ, trả về chuỗi (có thể rỗng sau khi cắt hết)
    assert isinstance(kept_answer, str)


if __name__ == "__main__":
    test_verifier_tra_ve_tuple_gom_dropped_claims()
    test_verifier_cau_khong_can_cu_bi_cat()
    test_verifier_khong_ch_thuc_te()
    print("Tất cả kiểm tra verifier đã pass.")
