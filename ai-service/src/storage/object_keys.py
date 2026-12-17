"""
Object key cho tài liệu AI trong bucket RustFS (bucket-primary từ 2026-12).

Object cũ trong bucket dùng prefix `documents/` + tên bỏ dấu tiếng Việt
(vd. "214.HD-ACT-HC Huong dan vv Dang ky xe di cong tac.pdf"), nên key mới
phải sinh đúng quy tắc đó — nếu không bucket sẽ có 2 bộ object trùng nội dung.
"""
import unicodedata

DOC_PREFIX = "documents"


def fold_ascii(name: str) -> str:
    """Bỏ dấu tiếng Việt: 'Hướng dẫn' -> 'Huong dan'. đ/Đ không có dạng NFD nên thay tay."""
    name = name.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", name)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def document_object_key(file_name: str) -> str:
    return f"{DOC_PREFIX}/{fold_ascii(file_name)}"
