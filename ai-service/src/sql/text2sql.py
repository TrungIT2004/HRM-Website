# -*- coding: utf-8 -*-
"""Sinh SQL readonly từ câu hỏi + schema allowlist."""
import re

from .schema_registry import describe_schema
from .semantic import build_enhanced_text2sql_prompt

TEXT2SQL_SYSTEM = """Bạn viết đúng 1 câu SQL PostgreSQL readonly cho hệ thống HRM.
Schema cho phép (bảng: cột. user_col là cột bắt buộc lọc theo người hỏi):
{SCHEMA}

--- LUẬT CỨNG (vi phạm là SQL bị loại):
1. Chỉ SELECT hoặc WITH...SELECT. Cấm INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/TRUNCATE/COPY/GRANT và mọi dấu ; -- /*
2. Mỗi bảng gắn user xuất hiện trong SQL PHẢI có điều kiện "<bảng hoặc alias>.<user_col> = %(uid)s".
   leave_requests và overtime_records dùng requestor_id, các bảng còn lại dùng user_id.
3. Cấm SELECT *. Liệt kê cột rõ ràng, chỉ dùng cột trong schema trên.
4. Chỉ dùng placeholder %(uid)s và %(year)s. Năm hiện tại: %(year)s. Không tự bịa UUID.
5. Ưu tiên monthly_timesheets cho tổng hợp giờ/ngày/đi muộn theo tháng/năm; luôn có LIMIT tối đa 100 khi liệt kê chi tiết.
6. Trả về duy nhất 1 khối ```sql ... ```, không giải thích, không comment.
7. Mọi truy vấn `monthly_timesheets`, `payrolls`, `attendances` PHẢI chọn `period_year`, `period_month` (hoặc `work_date` cho attendances) để cung cấp ngữ cảnh thời gian.
8. KHI hỏi "tháng này / kỳ này / gần nhất / năm nay": KHÔNG dùng `CURRENT_DATE` / `EXTRACT(YEAR FROM CURRENT_DATE)`. DÙNG: `ORDER BY period_year DESC, period_month DESC LIMIT 1` (monthly_timesheets/payrolls) hoặc `ORDER BY work_date DESC LIMIT 1` (attendances/leave_requests). Chỉ dùng `CURRENT_DATE` cho "hôm nay / today" rõ ràng (vd: thâm niên).
9. KHI cần "năm gần nhất / năm mới nhất": DÙNG subquery `period_year = (SELECT MAX(period_year) FROM table WHERE user_id = %(uid)s)`. KHÔNG dùng `%(year)s` trừ khi câu hỏi rõ "năm 2026".
10. CHỈ SELECT các cột được yêu cầu RÕ RÀNG hoặc xuất hiện trong gold SQL. KHÔNG thêm cột phụ (contract_id, session_id, created_at, updated_at, ILIKE filter...) trừ khi câu hỏi yêu cầu rõ.
"""

FEW_SHOTS = """
Mỗi ví dụ dạy 1 idiom khác nhau. Bảng nào chưa có ví dụ thì dựa vào schema ở trên.

Vd1: "Tôi còn bao nhiêu ngày phép?" -- users, select cột + tự trừ
```sql
SELECT annual_leave_days, used_leave_days,
       (annual_leave_days - used_leave_days) AS remaining_days
FROM users WHERE user_id = %(uid)s
```

Vd2: "Lương và ngân hàng của tôi?" -- JOIN thẳng; LEFT JOIN cho bảng có thể thiếu (user_id = %(uid)s ở ON)
```sql
SELECT s.base_salary, s.pay_frequency, b.bank_name, b.account_number, b.account_holder_name
FROM salaries s
LEFT JOIN user_bank_accounts b ON b.user_id = s.user_id AND b.user_id = %(uid)s AND b.is_default = TRUE
WHERE s.user_id = %(uid)s AND s.is_active = TRUE
```

Vd3: "Tháng này tôi đi muộn mấy lần?" -- monthly_timesheets kỳ gần nhất, KHÔNG dùng CURRENT_DATE
```sql
SELECT mt.period_month, mt.period_year, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
```

Vd4: "Lương từng tháng trong năm nay?" -- payrolls: MAX subquery cho năm gần nhất, chọn period_year
```sql
SELECT p.period_month, p.period_year, p.base_salary, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = %(uid)s
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = %(uid)s)
ORDER BY p.period_year, p.period_month LIMIT 100
```

Vd5: "Tổng giờ làm năm nay?" -- SUM không GROUP BY: luôn 1 dòng, COALESCE tránh NULL
```sql
SELECT COALESCE(SUM(mt.actual_work_hours), 0) AS total_hours,
       COALESCE(SUM(mt.actual_worked_days), 0) AS total_days
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
```

Vd6: "Bảng chấm công hôm nay?" -- attendances: ngày gần nhất có dữ liệu, KHÔNG dùng CURRENT_DATE
```sql
SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = %(uid)s AND a.is_deleted = FALSE
  AND a.work_date = (SELECT MAX(work_date) FROM attendances WHERE user_id = %(uid)s AND is_deleted = FALSE)
```

Vd7: "Đi muộn/về sớm theo từng tháng" -- COUNT(*) FILTER + GROUP BY + năm gần nhất
```sql
SELECT EXTRACT(MONTH FROM work_date)::int AS month,
       COUNT(*) FILTER (WHERE status IN ('LATE','LATE_AND_EARLY')) AS late_count,
       COUNT(*) FILTER (WHERE status = 'EARLY') AS early_count
FROM attendances
WHERE user_id = %(uid)s AND is_deleted = FALSE
  AND EXTRACT(YEAR FROM work_date) = (SELECT MAX(EXTRACT(YEAR FROM work_date)::int) FROM attendances WHERE user_id = %(uid)s)
GROUP BY 1 ORDER BY 1
```

Vd8: "Nghỉ phép chi tiết" -- leave_requests: cột gắn user là requestor_id, LIMIT khi liệt kê
```sql
SELECT lr.from_date, lr.to_date, lr.reason, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.from_date DESC LIMIT 20
```

Vd9: "Nghỉ phép năm nay" -- SUM có FILTER status + năm gần nhất
```sql
SELECT COALESCE(SUM(lr.paid_leave_days), 0) AS total_paid_leave
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
  AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(EXTRACT(YEAR FROM from_date)::int) FROM leave_requests WHERE requestor_id = %(uid)s)
```

Vd10: "Tổng giờ OT năm nay" -- overtime_records: requestor_id, EXTRACT(EPOCH)/3600, ROUND
```sql
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600),0)::numeric, 2) AS total_ot_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
```

Vd11: "Giờ OT đêm/cuối tuần/ngày lễ" -- nhiều SUM ... FILTER trong 1 dòng
```sql
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_night_time = TRUE),0)::numeric, 2) AS night_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_weekend = TRUE),0)::numeric, 2) AS weekend_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_holiday = TRUE),0)::numeric, 2) AS holiday_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
```

Vd12: "Trưởng phòng của tôi" -- self-join users, loại trừ chính mình, LIMIT 1
```sql
SELECT m.first_name, m.last_name, m.email, j.title AS chuc_danh
FROM users me
JOIN users m ON m.department_id = me.department_id
LEFT JOIN jobs j ON j.job_id = m.job_id
WHERE me.user_id = %(uid)s AND m.user_id <> me.user_id
  AND m.is_active = TRUE AND j.title LIKE 'Department Head%' LIMIT 1
```

Vd13: "Ngày lễ toàn công ty" -- bảng global, KHÔNG gắn user, dùng %(year)s
```sql
SELECT h.date, h.description FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = %(year)s ORDER BY h.date
```

Vd14: "Tháng này vs tháng trước" -- 2 scalar subquery, OFFSET 1 lấy kỳ trước
```sql
SELECT
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1) AS this_month,
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1 OFFSET 1) AS last_month
```

Vd15: "Hợp đồng thử việc" -- user_contracts: lọc contract_type + tính thời hạn theo ngày
```sql
SELECT c.contract_type, c.contract_start_date, c.contract_end_date,
       (c.contract_end_date - c.contract_start_date) AS duration_days
FROM user_contracts c
WHERE c.user_id = %(uid)s AND c.contract_type = 'Probation'
ORDER BY c.contract_start_date DESC LIMIT 1
"""

def build_text2sql_prompt(question: str) -> str:
    system = TEXT2SQL_SYSTEM.replace("{SCHEMA}", describe_schema())
    # %(year)s is a placeholder the LLM must emit verbatim; do NOT replace it.
    return f"{system}\n{FEW_SHOTS}\nCâu hỏi: {question}\n```sql"


def build_text2sql_prompt_enhanced(question: str) -> str:
    """Enhanced prompt with Schema Linking, Concept Hints, Verified SQL Few-shots."""
    return build_enhanced_text2sql_prompt(question)


def extract_sql(text: str) -> str:
    """Lấy SQL trong khối ```sql, fallback lấy dòng SELECT/WITH đầu tiên (cắt trước ``` nếu có)."""
    m = re.search(r"```sql\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip().rstrip(";").strip()
    # Fallback: lấy từ SELECT/WITH đầu tiên, dừng trước ``` hoặc hết chuỗi
    m = re.search(r"(SELECT|WITH)\b.*?(?=\s*```|$)", text, re.DOTALL | re.IGNORECASE)
    return (m.group(0).strip().rstrip(";").strip() if m else "")