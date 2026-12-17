from src.storage.object_keys import document_object_key, fold_ascii

# Bảng fold dùng đúng tên file thật trong bucket production (2026-12-12).
CASES = [
    ("214.HD-ACT-HC Hướng dẫn vv Đăng ký xe đi công tác.pdf",
     "documents/214.HD-ACT-HC Huong dan vv Dang ky xe di cong tac.pdf"),
    ("QT.ACT.HC-05 Quy trình quản lý văn phòng phẩm, vệ sinh phẩm và mực in.pdf",
     "documents/QT.ACT.HC-05 Quy trinh quan ly van phong pham, ve sinh pham va muc in.pdf"),
    ("bo-luat-lao-dong-2019.docx", "documents/bo-luat-lao-dong-2019.docx"),
    ("917.QĐ-ACT_Quyết định ban hành Quy định.pdf",
     "documents/917.QD-ACT_Quyet dinh ban hanh Quy dinh.pdf"),
]


def test_key_matches_existing_bucket_objects():
    for file_name, expected in CASES:
        assert document_object_key(file_name) == expected


def test_fold_keeps_name_without_diacritics_untouched():
    assert fold_ascii("bo-luat-lao-dong-2019.docx") == "bo-luat-lao-dong-2019.docx"


def test_d_with_stroke_is_handled():
    assert fold_ascii("Đơn đăng ký") == "Don dang ky"
