# -*- coding: utf-8 -*-
"""Postgres error analysis for LLM self-correction."""
import re
from typing import Tuple


_POSTGRES_ERROR_PATTERNS = [
    (re.compile(r'column\s+"?(\w+)"?\s+does not exist', re.IGNORECASE),
     "Cột '{col}' không tồn tại. Chỉ dùng cột trong schema allowlist."),
    (re.compile(r'relation\s+"?(\w+)"?\s+does not exist', re.IGNORECASE),
     "Bảng '{table}' không trong allowlist."),
    (re.compile(r'operator does not exist:.*?(\w+)\s*[=<>]+\s*(\w+)', re.IGNORECASE),
     "Sai kiểu dữ liệu so sánh. Cần CAST đúng kiểu (vd: UUID vs TEXT)."),
    (re.compile(r'invalid input syntax for type\s+(\w+)', re.IGNORECASE),
     "Giá trị không hợp lệ cho kiểu {type}. Kiểm tra format UUID/date/number."),
    (re.compile(r'syntax error at or near\s+"([^"]+)"', re.IGNORECASE),
     "Cú pháp Postgres sai gần '{token}'. KHÔNG dùng MySQL/SQLite syntax."),
    (re.compile(r'function\s+(\w+)\(.*?\)\s+does not exist', re.IGNORECASE),
     "Hàm '{func}' không tồn tại hoặc sai số lượng tham số."),
    (re.compile(r'missing FROM-clause entry for table\s+"?(\w+)"?', re.IGNORECASE),
     "Thiếu JOIN hoặc alias cho bảng '{table}'."),
    (re.compile(r'column reference "(\w+)" is ambiguous', re.IGNORECASE),
     "Cột '{col}' mờ nhì (xuất hiện ở nhiều bảng). Phải qualifier bằng alias (vd: u.user_id)."),
    (re.compile(r'subquery must return only one column', re.IGNORECASE),
     "Subquery chỉ được trả về 1 cột. Sửa SELECT * thành SELECT column_cụ_thể."),
    (re.compile(r'more than one row returned by a subquery used as an expression', re.IGNORECASE),
     "Subquery trả về nhiều dòng. Dùng LIMIT 1 hoặc aggregate (MAX/MIN)."),
    (re.compile(r'division by zero', re.IGNORECASE),
     "Chia cho 0. Dùng NULLIF(denominator, 0) hoặc COALESCE."),
    (re.compile(r'value too long for type character varying\((\d+)\)', re.IGNORECASE),
     "Giá trị vượt quá độ dài cột VARCHAR({len})."),
    (re.compile(r'canceling statement due to statement timeout', re.IGNORECASE),
     "Truy vấn quá chậm (timeout 5s). Thêm index, giảm JOIN, hoặc thêm LIMIT."),
]


def analyze_db_error(error: Exception, sql: str) -> str:
    """
    Parse Postgres error and return specific hint for LLM self-correction.
    Falls back to generic hint if no pattern matches.
    """
    msg = str(error)

    for pattern, hint_template in _POSTGRES_ERROR_PATTERNS:
        match = pattern.search(msg)
        if match:
            groups = match.groups()
            hint = hint_template
            for i, group in enumerate(groups):
                placeholder = ['{col}', '{table}', '{type}', '{token}', '{func}', '{len}'][i] if i < 6 else f'{{group{i}}}'
                hint = hint.replace(placeholder, group)
            return f"{hint}\nSQL gây lỗi: {sql[:500]}"

    if "permission denied" in msg.lower():
        return f"Quyền truy vấn bị từ chối (role hrm_ai_reader). SQL: {sql[:500]}"
    if "uuid" in msg.lower() and "malformed" in msg.lower():
        return f"UUID sai format. Không tự bịa UUID, chỉ dùng %(uid)s. SQL: {sql[:500]}"

    return (f"Lỗi DB không xác định: {msg[:200]}. "
            f"Thử sửa: kiểm tra tên cột/bảng trong allowlist, kiểu dữ liệu, cú pháp Postgres. "
            f"SQL: {sql[:500]}")