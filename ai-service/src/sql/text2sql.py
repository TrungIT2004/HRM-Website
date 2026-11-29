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
Vd1: "Tôi còn bao nhiêu ngày phép?" -- users, chỉ select
```sql
SELECT annual_leave_days, used_leave_days,
       (annual_leave_days - used_leave_days) AS remaining_days
FROM users WHERE user_id = %(uid)s
```

Vd2: "Năm nay tôi làm tổng cộng bao nhiêu giờ?" -- monthly_timesheets + SUM + MAX subquery for latest year
```sql
SELECT COALESCE(SUM(mt.actual_work_hours), 0) AS total_hours,
       COALESCE(SUM(mt.actual_worked_days), 0) AS total_days
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
```

Vd3: "Tháng này tôi đi muộn mấy lần?" -- monthly_timesheets lấy kỳ gần nhất, KHÔNG dùng CURRENT_DATE
```sql
SELECT mt.period_month, mt.period_year, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
```

Vd4: "Lương và ngân hàng của tôi?" -- JOIN thẳng, LEFT JOIN cho bảng có thể thiếu (có user_id = %(uid)s ở ON)
```sql
SELECT s.base_salary, s.pay_frequency, b.bank_name, b.account_number, b.account_holder_name
FROM salaries s
LEFT JOIN user_bank_accounts b ON b.user_id = s.user_id AND b.user_id = %(uid)s AND b.is_default = TRUE
WHERE s.user_id = %(uid)s AND s.is_active = TRUE
```

Vd5: "Lương từng tháng trong năm nay?" -- payrolls, MAX subquery for latest year, SELECT period_year
```sql
SELECT p.period_month, p.period_year, p.base_salary, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = %(uid)s
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = %(uid)s)
ORDER BY p.period_year, p.period_month LIMIT 100
```

Vd6: "Tổng lương năm nay?" -- SUM/COUNT, MAX subquery for latest year, không GROUP BY, luôn trả 1 dòng
```sql
SELECT COALESCE(SUM(p.net_pay), 0) AS tong_thuc_nhan, COUNT(*) AS so_phieu
FROM payrolls p
WHERE p.user_id = %(uid)s
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = %(uid)s)
```

Vd7: "So sánh năm nay vs năm trước an toàn khi thiếu dữ liệu" -- scalar subquery + MAX subquery for latest year
```sql
SELECT
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)) AS gio_nam_nay,
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s) - 1) AS gio_nam_truoc
```

Vd8: "Phiếu lương kỳ gần nhất" -- ORDER BY DESC LIMIT 1, KHÔNG lọc tháng/năm hiện tại
```sql
SELECT p.period_month, p.period_year, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = %(uid)s
ORDER BY p.period_year DESC, p.period_month DESC LIMIT 1
```

Vd9: "Nghỉ phép chi tiết" -- leave_requests, requestor_id, LIMIT
```sql
SELECT lr.from_date, lr.to_date, lr.reason, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.from_date DESC LIMIT 20
```

Vd10: "Tăng ca chi tiết" -- overtime_records, requestor_id, approved_date/approved_start_time/approved_end_time, EXTRACT(EPOCH)/3600, LIMIT
```sql
SELECT o.approved_date, o.approved_start_time, o.approved_end_time, o.reason, o.status,
       EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600 AS gio_ot
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
ORDER BY o.approved_date DESC LIMIT 20
```

Vd11: "Trưởng phòng của tôi" -- self-join users, loại trừ chính mình, LIMIT 1
```sql
SELECT m.first_name, m.last_name, m.email, j.title AS chuc_danh
FROM users me
JOIN users m ON m.department_id = me.department_id
LEFT JOIN jobs j ON j.job_id = m.job_id
WHERE me.user_id = %(uid)s AND m.user_id <> me.user_id
  AND m.is_active = TRUE AND j.title LIKE 'Department Head%' LIMIT 1
```

Vd12: "So sánh 2 mức lương liên tiếp" -- LAG + ROUND casting đúng
```sql
WITH r AS (
    SELECT base_salary, start_date,
           LAG(base_salary) OVER (ORDER BY start_date) AS prev_pay
    FROM salaries WHERE user_id = %(uid)s
)
SELECT base_salary, prev_pay,
       (base_salary - prev_pay) AS diff_amount,
       ROUND(((base_salary - prev_pay) / NULLIF(prev_pay,0) * 100)::numeric, 1) AS diff_pct
FROM r ORDER BY start_date DESC LIMIT 1
```

Vd13: "Người duyệt đơn nghỉ gần nhất" -- leave_requests, requestor_id
```sql
SELECT lr.approver_id, lr.from_date, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.created_at DESC LIMIT 1
```

Vd12: "Ngày lễ toàn công ty" -- bảng global, không gắn user
```sql
SELECT h.date, h.description FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = %(year)s ORDER BY h.date
```

Vd13: "Thâm niên năm tháng" -- EXTRACT(YEAR/MONTH FROM AGE)::int
```sql
SELECT joined_date,
       EXTRACT(YEAR FROM AGE(CURRENT_DATE, joined_date))::int AS years,
       EXTRACT(MONTH FROM AGE(CURRENT_DATE, joined_date))::int AS months
FROM users WHERE user_id = %(uid)s
```

Vd14: "Tính % phép đã dùng" -- ROUND, ::numeric, NULLIF tránh chia 0
```sql
SELECT annual_leave_days, used_leave_days,
       ROUND(used_leave_days::numeric / NULLIF(annual_leave_days, 0) * 100, 1) AS used_pct
FROM users WHERE user_id = %(uid)s
```

Vd15: "So sánh tháng này vs tháng trước" -- monthly_timesheets, ORDER BY DESC LIMIT 1 for latest period
```sql
SELECT
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1) AS this_month,
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1 OFFSET 1) AS last_month
```

Vd16: "So sánh quý này vs quý trước" -- leave_requests, ORDER BY from_date DESC for latest period
```sql
SELECT
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
     AND EXTRACT(QUARTER FROM lr.from_date) = (SELECT EXTRACT(QUARTER FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)
     AND EXTRACT(YEAR FROM lr.from_date) = (SELECT EXTRACT(YEAR FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)) AS this_quarter,
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
     AND EXTRACT(QUARTER FROM lr.from_date) = (SELECT EXTRACT(QUARTER FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s) - 1
     AND EXTRACT(YEAR FROM lr.from_date) = (SELECT EXTRACT(YEAR FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)) AS last_quarter
```

Vd17: "So sánh năm nay vs năm ngoái" -- monthly_timesheets, MAX subquery for latest year
```sql
SELECT
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)) AS this_year,
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s) - 1) AS last_year
```

Vd18: "Tháng này vs tháng trước (giờ làm)" -- monthly_timesheets, ORDER BY DESC LIMIT 1 for latest period
```sql
SELECT
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1) AS this_month,
    (SELECT COALESCE(SUM(mt.actual_work_hours), 0) FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1 OFFSET 1) AS last_month
```

Vd19: "Phân nhóm theo tháng + FILTER" -- COUNT FILTER cho late/early (attendances), MAX subquery for latest year
```sql
SELECT EXTRACT(MONTH FROM work_date)::int AS month,
       COUNT(*) FILTER (WHERE status IN ('LATE','LATE_AND_EARLY')) AS late_count,
       COUNT(*) FILTER (WHERE status = 'EARLY') AS early_count
FROM attendances
WHERE user_id = %(uid)s AND is_deleted = FALSE
  AND EXTRACT(YEAR FROM work_date) = (SELECT MAX(EXTRACT(YEAR FROM work_date)::int) FROM attendances WHERE user_id = %(uid)s)
GROUP BY 1 ORDER BY 1
```

Vd20: "Tháng nào đi muộn nhiều nhất" -- monthly_timesheets, MAX subquery for latest year, GROUP BY + ORDER BY
```sql
SELECT mt.period_month AS month, mt.late_count
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
ORDER BY mt.late_count DESC, mt.period_month LIMIT 1
```

Vd21: "Tháng nào đi muộn nhất" -- attendances, MAX subquery for latest year, GROUP BY + ORDER BY
```sql
SELECT EXTRACT(MONTH FROM work_date)::int AS month, COUNT(*) AS late_count
FROM attendances
WHERE user_id = %(uid)s AND is_deleted = FALSE AND status IN ('LATE','LATE_AND_EARLY')
  AND EXTRACT(YEAR FROM work_date) = (SELECT MAX(EXTRACT(YEAR FROM work_date)::int) FROM attendances WHERE user_id = %(uid)s)
GROUP BY 1 ORDER BY late_count DESC LIMIT 1
```

Vd22: "Tổng giờ làm tuần này" -- attendances, latest week via MAX subquery
```sql
SELECT ROUND(SUM(EXTRACT(EPOCH FROM (clock_out_time - clock_in_time))/3600)::numeric, 2) AS total_hours
FROM attendances
WHERE user_id = %(uid)s AND is_deleted = FALSE
  AND clock_in_time IS NOT NULL AND clock_out_time IS NOT NULL
  AND work_date >= date_trunc('week', (SELECT MAX(work_date) FROM attendances WHERE user_id = %(uid)s AND is_deleted = FALSE))::date
```

Vd23: "Giờ OT đêm/cuối tuần/ngày lễ" -- FILTER (WHERE is_night_time/is_weekend/is_holiday), MAX subquery for latest year
```sql
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_night_time = TRUE),0)::numeric, 2) AS night_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_weekend = TRUE),0)::numeric, 2) AS weekend_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_holiday = TRUE),0)::numeric, 2) AS holiday_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
```

Vd24: "Tổng giờ OT năm nay" -- ROUND, ::numeric, COALESCE, MAX subquery for latest year
```sql
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600),0)::numeric, 2) AS total_ot_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
```

Vd25: "OT theo tháng" -- EXTRACT(MONTH)::int, ROUND, GROUP BY, MAX subquery for latest year
```sql
SELECT EXTRACT(MONTH FROM o.approved_date)::int AS month,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours,
       COUNT(*) AS cnt
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
GROUP BY 1 ORDER BY 1
```

Vd26: "Tháng OT nhiều nhất" -- GROUP BY + ORDER BY SUM DESC LIMIT 1, MAX subquery for latest year
```sql
SELECT EXTRACT(MONTH FROM o.approved_date)::int AS month,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
GROUP BY 1 ORDER BY total_hours DESC LIMIT 1
```

Vd27: "Tuần OT nhiều nhất" -- date_trunc week + GROUP BY, MAX subquery for latest year
```sql
SELECT date_trunc('week', o.approved_date)::date AS week,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
GROUP BY 1 ORDER BY total_hours DESC LIMIT 1
```

Vd28: "COUNT + AVG" -- COUNT(*) + AVG(EXTRACT EPOCH), MAX subquery for latest year
```sql
SELECT COUNT(*) AS cnt, ROUND(AVG(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS avg_hours
FROM overtime_records o
WHERE o.requestor_id = %(uid)s AND o.status = 'accepted'
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = %(uid)s)
```

Vd29: "Lương tháng này" -- ORDER BY DESC LIMIT 1 (KHÔNG lọc tháng hiện tại)
```sql
SELECT p.period_month, p.period_year, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = %(uid)s
ORDER BY p.period_year DESC, p.period_month DESC LIMIT 1
```

Vd30: "Tổng lương năm nay" -- SUM net_pay, MAX subquery for latest year
```sql
SELECT COALESCE(SUM(p.net_pay), 0) AS total_net
FROM payrolls p
WHERE p.user_id = %(uid)s
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = %(uid)s)
```

Vd31: "Lương từng tháng" -- period_year trong SELECT và WHERE, MAX subquery for latest year
```sql
SELECT p.period_month, p.period_year, p.base_salary, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = %(uid)s
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = %(uid)s)
ORDER BY p.period_month
```

Vd32: "Nghỉ phép năm nay" -- SUM paid_leave_days + status accepted, MAX subquery for latest year
```sql
SELECT COALESCE(SUM(lr.paid_leave_days), 0) AS total_paid_leave
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
  AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(EXTRACT(YEAR FROM from_date)::int) FROM leave_requests WHERE requestor_id = %(uid)s)
```

Vd33: "Đơn nghỉ gần nhất" -- ORDER BY created_at DESC LIMIT 1
```sql
SELECT lr.from_date, lr.to_date, lr.status, lr.reason
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.created_at DESC LIMIT 1
```

Vd34: "Thống kê đơn theo status" -- GROUP BY status + COUNT
```sql
SELECT lr.status, COUNT(*) AS cnt
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
GROUP BY lr.status ORDER BY lr.status
```

Vd35: "Tháng nghỉ nhiều nhất" -- GROUP BY month + SUM + ORDER BY DESC LIMIT 1, MAX subquery for latest year
```sql
SELECT EXTRACT(MONTH FROM lr.from_date)::int AS month, SUM(lr.paid_leave_days) AS total_days
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
  AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(EXTRACT(YEAR FROM from_date)::int) FROM leave_requests WHERE requestor_id = %(uid)s)
GROUP BY 1 ORDER BY total_days DESC LIMIT 1
```

Vd36: "Liệt kê đơn nghỉ" -- LIMIT 10, đầy đủ cột
```sql
SELECT lr.from_date, lr.to_date, lr.reason, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.from_date DESC LIMIT 10
```

Vd37: "Đơn bị từ chối" -- status rejected + rejection_reason
```sql
SELECT lr.from_date, lr.to_date, lr.status, lr.rejection_reason
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s AND lr.status = 'rejected' ORDER BY lr.from_date DESC
```

Vd38: "So sánh quý này vs quý trước (phép)" -- leave_requests, ORDER BY from_date DESC for latest period
```sql
SELECT
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
     AND EXTRACT(QUARTER FROM lr.from_date) = (SELECT EXTRACT(QUARTER FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)
     AND EXTRACT(YEAR FROM lr.from_date) = (SELECT EXTRACT(YEAR FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)) AS this_quarter,
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr WHERE lr.requestor_id = %(uid)s AND lr.status = 'accepted'
     AND EXTRACT(QUARTER FROM lr.from_date) = (SELECT EXTRACT(QUARTER FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s) - 1
     AND EXTRACT(YEAR FROM lr.from_date) = (SELECT EXTRACT(YEAR FROM MAX(from_date)) FROM leave_requests WHERE requestor_id = %(uid)s)) AS last_quarter
```

Vd39: "Đơn chờ duyệt" -- status pending
```sql
SELECT lr.from_date, lr.to_date, lr.status, lr.reason
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s AND lr.status = 'pending' ORDER BY lr.from_date
```

Vd40: "Người duyệt đơn gần nhất" -- approver_id + ORDER BY created_at
```sql
SELECT lr.approver_id, lr.from_date, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = %(uid)s
ORDER BY lr.created_at DESC LIMIT 1
```

Vd41: "Bảng chấm công hôm nay" -- latest available date (not CURRENT_DATE), with is_deleted
```sql
SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = %(uid)s AND a.is_deleted = FALSE
  AND a.work_date = (SELECT MAX(work_date) FROM attendances WHERE user_id = %(uid)s AND is_deleted = FALSE)
```

Vd42: "Ngày vắng không phép" -- UNEXCUSED_ABSENCE, MAX subquery for latest year
```sql
SELECT a.work_date, a.status
FROM attendances a
WHERE a.user_id = %(uid)s AND a.is_deleted = FALSE
  AND a.status = 'UNEXCUSED_ABSENCE'
  AND EXTRACT(YEAR FROM a.work_date) = (SELECT MAX(EXTRACT(YEAR FROM work_date)::int) FROM attendances WHERE user_id = %(uid)s AND is_deleted = FALSE)
ORDER BY a.work_date LIMIT 20
```

Vd43: "Lịch sử chấm công 10 ngày" -- ORDER BY DESC LIMIT 10
```sql
SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = %(uid)s AND a.is_deleted = FALSE
ORDER BY a.work_date DESC LIMIT 10
```

Vd44: "Tháng này vs tháng trước (late_count từ monthly_timesheets)" -- monthly_timesheets, ORDER BY DESC LIMIT 1 for latest period
```sql
SELECT
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1) AS this_month,
    (SELECT mt.late_count FROM monthly_timesheets mt WHERE mt.user_id = %(uid)s
     ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1 OFFSET 1) AS last_month
```

Vd45: "Tháng nào nghỉ không lương nhiều nhất" -- monthly_timesheets, MAX subquery for latest year
```sql
SELECT mt.period_month, mt.unpaid_leave_days
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
ORDER BY mt.unpaid_leave_days DESC LIMIT 1
```

Vd46: "Quý 1: nghỉ phép + vắng mặt" -- BETWEEN 1 AND 3, MAX subquery for latest year
```sql
SELECT COALESCE(SUM(mt.paid_leave_days),0) AS paid_leave_days,
       COALESCE(SUM(mt.absent_days),0) AS absent_days
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
  AND mt.period_month BETWEEN 1 AND 3
```

Vd47: "OT thực tế vs OT được trả" -- monthly_timesheets, ORDER BY DESC LIMIT 1 for latest period
```sql
SELECT mt.period_month, mt.period_year, mt.total_actual_ot_hours, mt.total_paid_ot_hours,
       (mt.total_actual_ot_hours - mt.total_paid_ot_hours) AS diff_hours
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
```

Vd48: "Tháng late_count > 3" -- HAVING, MAX subquery for latest year
```sql
SELECT mt.period_month, mt.late_count
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = %(uid)s)
  AND mt.late_count > 3
ORDER BY mt.period_month
```

Vd49: "Bảng công 3 tháng gần nhất" -- ORDER BY DESC LIMIT 3
```sql
SELECT mt.period_year, mt.period_month, mt.actual_work_hours, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = %(uid)s
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 3
```

Vd51: "Phòng ban, chức danh, ca làm" -- 3 LEFT JOIN
```sql
SELECT u.employee_code, d.name AS department, j.title AS job, s.name AS shift
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
LEFT JOIN work_shifts s ON s.shift_id = u.shift_id
WHERE u.user_id = %(uid)s
```

Vd52: "Hợp đồng thử việc" -- contract_type = 'Probation' + duration
```sql
SELECT c.contract_type, c.contract_start_date, c.contract_end_date,
       (c.contract_end_date - c.contract_start_date) AS duration_days
FROM user_contracts c
WHERE c.user_id = %(uid)s AND c.contract_type = 'Probation'
ORDER BY c.contract_start_date DESC LIMIT 1
```

Vd53: "Hợp đồng sắp hết hạn 60 ngày" -- BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL (CURRENT_DATE OK for explicit date range)
```sql
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = %(uid)s AND c.is_active = TRUE
  AND c.contract_end_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '60 days'
```

Vd54: "Thông tin ngân hàng mặc định" -- is_default = TRUE
```sql
SELECT b.bank_name, b.account_number, b.account_holder_name
FROM user_bank_accounts b
WHERE b.user_id = %(uid)s AND b.is_default = TRUE
```

Vd55: "Kiểm tra NULL profile" -- CASE WHEN IS NULL
```sql
SELECT CASE WHEN p.phone_number IS NULL THEN 'missing_phone' END AS missing_phone,
       CASE WHEN p.personal_email IS NULL THEN 'missing_email' END AS missing_email,
       CASE WHEN p.emergency_contact_name IS NULL THEN 'missing_emergency_name' END AS missing_emergency_name,
       CASE WHEN p.emergency_contact_phone IS NULL THEN 'missing_emergency_phone' END AS missing_emergency_phone
FROM user_profiles p WHERE p.user_id = %(uid)s
```

Vd56: "Tài sản đang giữ" -- asset_assignments status active
```sql
SELECT a.asset_id, ast.name AS asset_name, aa.assigned_at, aa.condition_on_assign
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = %(uid)s AND aa.status = 'active'
ORDER BY aa.assigned_at DESC
```

Vd57: "Yêu cầu tài sản pending" -- asset_requests status pending
```sql
SELECT ar.request_id, ar.category_id, ar.reason, ar.needed_by_date, ar.status
FROM asset_requests ar
WHERE ar.requestor_id = %(uid)s AND ar.status = 'pending'
ORDER BY ar.created_at DESC
```

Vd58: "Ticket IT của tôi" -- it_tickets reporter_id
```sql
SELECT it.ticket_id, it.category, it.description, it.status, it.priority, it.created_at
FROM it_tickets it
WHERE it.reporter_id = %(uid)s
ORDER BY it.created_at DESC
```

Vd59: "Quyền của tôi" -- user_permission_grants
```sql
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = %(uid)s
ORDER BY p.granted_at DESC
```

Vd60: "Phiên đăng nhập hôm nay" -- user_sessions hôm nay (CURRENT_DATE OK for explicit "today")
```sql
SELECT s.session_id, s.created_at, s.last_active_at, s.revoked
FROM user_sessions s
WHERE s.user_id = %(uid)s AND s.created_at >= CURRENT_DATE
ORDER BY s.created_at DESC
```

Vd61: "Đơn từ chối việc" -- resignation_requests status rejected
```sql
SELECT r.resignation_id, r.reason, r.status, r.submitted_time, r.last_working_date
FROM resignation_requests r
WHERE r.user_id = %(uid)s AND r.status IN ('rejected','cancelled')
ORDER BY r.submitted_time DESC
```

Vd62: "Hợp đồng không xác định thời hạn" -- contract_type Indefinite
```sql
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = %(uid)s AND c.contract_type = 'Indefinite'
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