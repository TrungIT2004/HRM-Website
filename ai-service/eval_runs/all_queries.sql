-- users_01
SELECT annual_leave_days, used_leave_days,
       (annual_leave_days - used_leave_days) AS remaining_days
FROM users WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_02
SELECT annual_leave_days, used_leave_days,
       (annual_leave_days - used_leave_days) AS remaining_days
FROM users WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_03
SELECT employee_code, joined_date
FROM users
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_04
SELECT joined_date,
       EXTRACT(YEAR FROM AGE(CURRENT_DATE, joined_date))::int AS years,
       EXTRACT(MONTH FROM AGE(CURRENT_DATE, joined_date))::int AS months
FROM users WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_05
SELECT email, first_name, last_name, employee_code
FROM users
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_06
SELECT d.name AS department_name, j.title AS job_title
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_07
SELECT u.is_active, u.email, u.employee_code
FROM users u
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_08
SELECT birth_date, gender
FROM users
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- users_10
SELECT u.employee_code, d.name AS department_name, s.name AS shift_name
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN work_shifts s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- attendances_01
SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE AND a.work_date = (SELECT MAX(work_date) FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE)
;

-- attendances_02
SELECT mt.period_month, mt.period_year, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
;

-- attendances_03
SELECT mt.period_month AS month,
       COALESCE(mt.late_count, 0) AS late_count,
       COALESCE(mt.early_departure_count, 0) AS early_departure_count
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY mt.period_month
;

-- attendances_04
WITH m AS (
    SELECT date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS cur,
           (date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) - INTERVAL '1 month')::date AS prev
)
SELECT (SELECT COALESCE(mt.late_count,0) FROM monthly_timesheets mt, m WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = EXTRACT(YEAR FROM m.cur)::int AND mt.period_month = EXTRACT(MONTH FROM m.cur)::int) AS this_month,
       (SELECT COALESCE(mt.late_count,0) FROM monthly_timesheets mt, m WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = EXTRACT(YEAR FROM m.prev)::int AND mt.period_month = EXTRACT(MONTH FROM m.prev)::int) AS last_month
;

-- attendances_05
SELECT ROUND(SUM(EXTRACT(EPOCH FROM (clock_out_time - clock_in_time))/3600)::numeric, 2) AS total_hours
FROM attendances
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE
  AND clock_in_time IS NOT NULL AND clock_out_time IS NOT NULL
  AND work_date >= date_trunc('week', (SELECT MAX(work_date) FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE))::date
;

-- attendances_06
SELECT a.work_date, a.status
FROM attendances a
WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE
  AND a.status = 'UNEXCUSED_ABSENCE'
  AND a.work_date >= date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'))
  AND a.work_date <= CURRENT_DATE
ORDER BY a.work_date DESC LIMIT 50
;

-- attendances_07
SELECT mt.period_month AS month, mt.late_count
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY mt.late_count DESC, mt.period_month LIMIT 1
;

-- attendances_08
SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE
ORDER BY a.work_date DESC LIMIT 10
;

-- monthly_timesheets_01
SELECT COALESCE(SUM(mt.actual_work_hours), 0) AS total_hours,
       COALESCE(SUM(mt.actual_worked_days), 0) AS total_days
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- monthly_timesheets_02
SELECT mt.period_month, mt.period_year, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
;

-- monthly_timesheets_03
SELECT mt.period_month, mt.period_year, mt.actual_work_hours, mt.actual_worked_days
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY mt.period_month LIMIT 100
;

-- monthly_timesheets_04
WITH y AS (SELECT (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') AS cur)
SELECT 
    (SELECT COALESCE(SUM(actual_work_hours),0) FROM monthly_timesheets, y WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND period_year = y.cur) AS gio_nam_nay,
    (SELECT COALESCE(SUM(actual_work_hours),0) FROM monthly_timesheets, y WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND period_year = y.cur - 1) AS gio_nam_ngoai,
    (SELECT COALESCE(SUM(actual_work_hours),0) FROM monthly_timesheets, y WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND period_year = y.cur) - 
    (SELECT COALESCE(SUM(actual_work_hours),0) FROM monthly_timesheets, y WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND period_year = y.cur - 1) AS chenh_lech_gio
;

-- monthly_timesheets_05
SELECT mt.period_month, mt.unpaid_leave_days
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY mt.unpaid_leave_days DESC, mt.period_month ASC
LIMIT 1
;

-- monthly_timesheets_06
SELECT COALESCE(SUM(mt.paid_leave_days), 0) AS paid_leave_days,
       COALESCE(SUM(mt.absent_days), 0) AS absent_days
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') 
  AND mt.period_month BETWEEN 1 AND 3
;

-- monthly_timesheets_07
SELECT mt.period_month, mt.period_year,
       mt.total_actual_ot_hours, mt.total_paid_ot_hours,
       (mt.total_actual_ot_hours - mt.total_paid_ot_hours) AS diff_hours
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 1
;

-- monthly_timesheets_08
SELECT mt.period_month, mt.late_count
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') AND mt.late_count > 3
ORDER BY mt.period_month
;

-- monthly_timesheets_10
SELECT mt.period_year, mt.period_month, mt.actual_work_hours, mt.late_count, mt.total_late_minutes
FROM monthly_timesheets mt
WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY mt.period_year DESC, mt.period_month DESC LIMIT 3
;

-- leave_requests_01
SELECT COALESCE(SUM(lr.paid_leave_days), 0) AS total_paid_leave
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND lr.status = 'accepted' 
  AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(EXTRACT(YEAR FROM from_date)::int) FROM leave_requests WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted')
;

-- leave_requests_02
SELECT lr.from_date, lr.to_date, lr.status, lr.reason
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY lr.created_at DESC LIMIT 1
;

-- leave_requests_03
SELECT lr.status, COUNT(*) AS cnt
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
GROUP BY lr.status
ORDER BY lr.status
;

-- leave_requests_04
SELECT EXTRACT(MONTH FROM lr.from_date)::int AS month, SUM(lr.paid_leave_days) AS total_days
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'accepted' AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(EXTRACT(YEAR FROM from_date)::int) FROM leave_requests WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted')
GROUP BY 1 ORDER BY total_days DESC LIMIT 1
;

-- leave_requests_05
SELECT lr.from_date, lr.to_date, lr.reason, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY lr.created_at DESC LIMIT 10
;

-- leave_requests_06
SELECT lr.from_date, lr.to_date, lr.reason, lr.rejection_reason
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'rejected'
ORDER BY lr.from_date DESC LIMIT 100
;

-- leave_requests_07
WITH q AS (SELECT (SELECT EXTRACT(QUARTER FROM make_date(period_year, period_month, 1))::int FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY period_year DESC, period_month DESC LIMIT 1) AS cur)
SELECT 
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr, q WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'accepted' AND EXTRACT(QUARTER FROM lr.from_date) = q.cur AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS this_quarter,
    (SELECT COALESCE(SUM(lr.paid_leave_days), 0) FROM leave_requests lr, q WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'accepted' AND EXTRACT(QUARTER FROM lr.from_date) = q.cur - 1 AND EXTRACT(YEAR FROM lr.from_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS last_quarter
;

-- leave_requests_08
SELECT lr.from_date, lr.to_date, lr.reason, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'pending'
ORDER BY lr.from_date DESC LIMIT 100
;

-- leave_requests_10
SELECT lr.approver_id, lr.from_date, lr.to_date, lr.status
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY lr.created_at DESC LIMIT 1
;

-- overtime_records_01
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600),0)::numeric, 2) AS total_ot_hours
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted')
;

-- overtime_records_02
SELECT EXTRACT(MONTH FROM o.approved_date)::int AS month,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours,
       COUNT(*) AS cnt
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
GROUP BY 1 ORDER BY 1
;

-- overtime_records_03
SELECT EXTRACT(MONTH FROM o.approved_date)::int AS month,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted')
GROUP BY 1 ORDER BY total_hours DESC LIMIT 1
;

-- overtime_records_04
WITH q AS (SELECT (SELECT EXTRACT(QUARTER FROM make_date(period_year, period_month, 1))::int FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY period_year DESC, period_month DESC LIMIT 1) AS cur)
SELECT 
    (SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600), 0)::numeric, 2) 
     FROM overtime_records o, q 
     WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' 
       AND EXTRACT(QUARTER FROM o.approved_date) = q.cur 
       AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS this_quarter_ot,
    (SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600), 0)::numeric, 2) 
     FROM overtime_records o, q 
     WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' 
       AND EXTRACT(QUARTER FROM o.approved_date) = q.cur - 1 
       AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS last_quarter_ot
;

-- overtime_records_05
SELECT ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_night_time = TRUE),0)::numeric, 2) AS night_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_weekend = TRUE),0)::numeric, 2) AS weekend_hours,
       ROUND(COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) FILTER (WHERE o.is_holiday = TRUE),0)::numeric, 2) AS holiday_hours
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted')
;

-- overtime_records_06
SELECT o.approved_date, o.approved_start_time, o.approved_end_time, o.reason, o.status, o.rejection_reason
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status IN ('pending', 'rejected')
ORDER BY o.approved_date DESC LIMIT 50
;

-- overtime_records_07
SELECT o.approved_date, o.approved_start_time, o.approved_end_time,
       ROUND(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600::numeric, 2) AS gio_ot,
       o.reason, o.status
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted'
ORDER BY o.approved_date DESC LIMIT 10
;

-- overtime_records_08
SELECT COUNT(*) AS total_accepted_requests,
       ROUND(AVG(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS avg_hours_per_request
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND o.status = 'accepted' 
  AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- overtime_records_10
SELECT date_trunc('week', o.approved_date)::date AS week,
       ROUND(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600)::numeric, 2) AS total_hours
FROM overtime_records o
WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
GROUP BY 1 ORDER BY total_hours DESC LIMIT 1
;

-- payrolls_01
SELECT p.period_month, p.period_year, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.period_year DESC, p.period_month DESC LIMIT 1
;

-- payrolls_02
SELECT COALESCE(SUM(p.net_pay), 0) AS total_net_pay
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- payrolls_03
SELECT p.period_month, p.period_year, p.base_salary, p.net_pay, p.status
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY p.period_month LIMIT 100
;

-- payrolls_04
SELECT p.period_month, p.period_year, p.insurance_deduction, p.tax_deduction, p.other_deduction, p.total_deduction, p.net_pay
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.period_year DESC, p.period_month DESC LIMIT 1
;

-- payrolls_05
SELECT p.period_month, p.period_year, p.net_pay, p.bonus_pay, p.base_salary, p.overtime_pay, p.allowance_pay
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY p.net_pay DESC
LIMIT 1
;

-- payrolls_06
WITH m AS (
    SELECT date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS cur,
           (date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) - INTERVAL '1 month')::date AS prev
),
curr_pay AS (
    SELECT p.net_pay 
    FROM payrolls p, m 
    WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
      AND p.period_year = EXTRACT(YEAR FROM m.cur)::int 
      AND p.period_month = EXTRACT(MONTH FROM m.cur)::int
    LIMIT 1
),
prev_pay AS (
    SELECT p.net_pay 
    FROM payrolls p, m 
    WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
      AND p.period_year = EXTRACT(YEAR FROM m.prev)::int 
      AND p.period_month = EXTRACT(MONTH FROM m.prev)::int
    LIMIT 1
)
SELECT 
    (SELECT net_pay FROM curr_pay) AS luong_thang_nay,
    (SELECT net_pay FROM prev_pay) AS luong_thang_truoc,
    COALESCE((SELECT net_pay FROM curr_pay), 0) - COALESCE((SELECT net_pay FROM prev_pay), 0) AS chenh_lech
;

-- payrolls_07
SELECT COALESCE(SUM(p.bonus_pay), 0) AS total_bonus,
       COALESCE(SUM(p.allowance_pay), 0) AS total_allowance,
       COALESCE(SUM(p.bonus_pay + p.allowance_pay), 0) AS total_bonus_and_allowance
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- payrolls_08
SELECT COALESCE(SUM(p.tax_deduction), 0) AS total_tax_deduction,
       COALESCE(SUM(p.insurance_deduction), 0) AS total_insurance_deduction
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- payrolls_10
SELECT ROUND(AVG(p.net_pay)::numeric, 2) AS avg_net_pay
FROM payrolls p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND p.status = 'PAID' 
  AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- salaries_01
SELECT s.base_salary, s.pay_frequency, s.start_date
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- salaries_02
SELECT s.base_salary, s.pay_frequency, s.work_days, s.start_date, s.end_date, s.is_active
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY s.start_date DESC LIMIT 100
;

-- salaries_03
WITH r AS (
    SELECT base_salary, start_date,
           LAG(base_salary) OVER (ORDER BY start_date) AS prev_pay
    FROM salaries WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
)
SELECT base_salary, prev_pay,
       (base_salary - prev_pay) AS diff_amount,
       ROUND(((base_salary - prev_pay) / NULLIF(prev_pay,0) * 100)::numeric, 1) AS diff_pct
FROM r ORDER BY start_date DESC LIMIT 1
;

-- salaries_04
SELECT s.pay_frequency
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
LIMIT 1
;

-- salaries_05
SELECT s.work_days
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- salaries_06
SELECT base_salary, start_date
FROM salaries
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY base_salary DESC
LIMIT 1
;

-- salaries_07
SELECT s.start_date, s.end_date
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- salaries_08
SELECT s.base_salary, s.pay_frequency, b.bank_name, b.account_number, b.account_holder_name
FROM salaries s
LEFT JOIN user_bank_accounts b ON b.user_id = s.user_id AND b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- salaries_10
SELECT ROUND(AVG(base_salary)::numeric, 2) AS avg_base_salary
FROM salaries
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_contracts_01
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.is_active = TRUE
LIMIT 1
;

-- user_contracts_02
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY c.contract_start_date DESC LIMIT 100
;

-- user_contracts_03
SELECT c.contract_type, c.contract_start_date, c.contract_end_date,
       (c.contract_end_date - (SELECT MAX(contract_end_date) FROM user_contracts WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_active = TRUE)) AS days_until_expiry
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.is_active = TRUE
ORDER BY c.contract_start_date DESC LIMIT 1
;

-- user_contracts_04
SELECT c.contract_type, COUNT(*) AS contract_count
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
GROUP BY c.contract_type
ORDER BY contract_count DESC
;

-- user_contracts_05
SELECT c.contract_type, c.contract_start_date, c.contract_end_date,
       (c.contract_end_date - c.contract_start_date) AS duration_days
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.contract_type = 'Probation'
ORDER BY c.contract_start_date DESC LIMIT 1
;

-- user_contracts_06
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND (c.is_active = FALSE OR c.contract_end_date < (SELECT MAX(contract_end_date) FROM user_contracts WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_active = TRUE))
ORDER BY c.contract_end_date DESC LIMIT 100
;

-- user_contracts_07
WITH c AS (
    SELECT contract_type, contract_start_date, contract_end_date,
           (contract_end_date - contract_start_date) AS duration_days,
           LAG(contract_end_date - contract_start_date) OVER (ORDER BY contract_start_date DESC) AS prev_duration_days,
           LAG(contract_type) OVER (ORDER BY contract_start_date DESC) AS prev_contract_type
    FROM user_contracts
    WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
)
SELECT contract_type, contract_start_date, contract_end_date, duration_days,
       prev_contract_type, prev_duration_days,
       (duration_days - prev_duration_days) AS diff_days
FROM c
ORDER BY contract_start_date DESC LIMIT 1
;

-- user_contracts_08
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.contract_type = 'Indefinite'
ORDER BY c.contract_start_date DESC LIMIT 1
;

-- user_contracts_10
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, c.is_active,
       (c.contract_end_date BETWEEN (SELECT MAX(contract_end_date) FROM user_contracts WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_active = TRUE) AND (SELECT MAX(contract_end_date) FROM user_contracts WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_active = TRUE) + INTERVAL '60 days') AS expires_in_60_days
FROM user_contracts c
WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.is_active = TRUE
ORDER BY c.contract_start_date DESC LIMIT 1
;

-- user_profiles_01
SELECT p.phone_number, p.personal_email
FROM user_profiles p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_02
SELECT p.emergency_contact_name, p.emergency_contact_phone
FROM user_profiles p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_03
SELECT place_of_birth, nationality, marital_status
FROM user_profiles
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_04
SELECT p.social_insurance_start_date
FROM user_profiles p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_05
SELECT 
    EXTRACT(YEAR FROM AGE((SELECT MAX(granted_at) FROM user_permission_grants WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'), p.social_insurance_start_date))::int AS years,
    EXTRACT(MONTH FROM AGE((SELECT MAX(granted_at) FROM user_permission_grants WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'), p.social_insurance_start_date))::int AS months
FROM user_profiles p 
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_06
SELECT 
    CASE WHEN p.phone_number IS NULL OR p.phone_number = '' THEN 'missing_phone' END AS missing_phone,
    CASE WHEN p.personal_email IS NULL OR p.personal_email = '' THEN 'missing_personal_email' END AS missing_personal_email,
    CASE WHEN p.place_of_birth IS NULL OR p.place_of_birth = '' THEN 'missing_place_of_birth' END AS missing_place_of_birth,
    CASE WHEN p.nationality IS NULL OR p.nationality = '' THEN 'missing_nationality' END AS missing_nationality,
    CASE WHEN p.marital_status IS NULL OR p.marital_status = '' THEN 'missing_marital_status' END AS missing_marital_status,
    CASE WHEN p.emergency_contact_name IS NULL OR p.emergency_contact_name = '' THEN 'missing_emergency_contact_name' END AS missing_emergency_contact_name,
    CASE WHEN p.emergency_contact_phone IS NULL OR p.emergency_contact_phone = '' THEN 'missing_emergency_contact_phone' END AS missing_emergency_contact_phone,
    CASE WHEN p.social_insurance_start_date IS NULL THEN 'missing_social_insurance_start_date' END AS missing_social_insurance_start_date
FROM user_profiles p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_07
SELECT u.first_name, u.last_name, u.birth_date, p.phone_number, p.personal_email
FROM users u
LEFT JOIN user_profiles p ON p.user_id = u.user_id AND p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_profiles_09
SELECT u.employee_code, u.first_name, u.last_name, u.email, u.gender, u.birth_date, u.joined_date,
       p.phone_number, p.personal_email, p.place_of_birth, p.nationality, p.marital_status,
       p.emergency_contact_name, p.emergency_contact_phone, p.social_insurance_start_date,
       d.name AS department_name, j.title AS job_title
FROM users u
LEFT JOIN user_profiles p ON p.user_id = u.user_id AND p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_bank_accounts_01
SELECT b.bank_name, b.account_number, b.account_holder_name
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE
;

-- user_bank_accounts_02
SELECT COUNT(*) AS total_bank_accounts
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_bank_accounts_03
SELECT b.bank_name, b.bank_code, b.account_number, b.account_holder_name, b.is_default
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY b.is_default DESC
;

-- user_bank_accounts_04
SELECT u.first_name, u.last_name, b.account_holder_name,
       CASE 
           WHEN CONCAT(u.first_name, ' ', u.last_name) = b.account_holder_name THEN TRUE
           ELSE FALSE
       END AS is_name_matched
FROM users u
LEFT JOIN user_bank_accounts b ON b.user_id = u.user_id AND b.is_default = TRUE
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_bank_accounts_05
SELECT b.bank_name, b.account_number, b.account_holder_name, b.is_default
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = FALSE
ORDER BY b.bank_name
;

-- user_bank_accounts_06
SELECT b.bank_code, b.bank_name, b.account_number, b.account_holder_name
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE
;

-- user_bank_accounts_07
SELECT s.base_salary, s.pay_frequency, b.bank_name, b.account_number, b.account_holder_name
FROM salaries s
LEFT JOIN user_bank_accounts b ON b.user_id = s.user_id AND b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- user_bank_accounts_08
SELECT b.bank_name, b.account_number, b.account_holder_name, b.bank_code, b.is_default
FROM user_bank_accounts b
WHERE b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY b.is_default DESC, b.account_number DESC LIMIT 1
;

-- user_permission_grants_01
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.granted_at DESC
;

-- user_permission_grants_02
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.permission ILIKE '%leave%'
;

-- user_permission_grants_03
SELECT COUNT(*) AS total_permissions
FROM user_permission_grants
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_permission_grants_04
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.granted_at DESC LIMIT 1
;

-- user_permission_grants_05
SELECT 
    SUM(CASE WHEN permission ILIKE '%approve%' THEN 1 ELSE 0 END) AS approve_count,
    SUM(CASE WHEN permission ILIKE '%view%' OR permission ILIKE '%read%' THEN 1 ELSE 0 END) AS view_count,
    SUM(CASE WHEN permission ILIKE '%manage%' OR permission ILIKE '%admin%' THEN 1 ELSE 0 END) AS manage_count,
    COUNT(*) AS total_permissions
FROM user_permission_grants
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- user_permission_grants_06
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.permission ILIKE '%salary%'
ORDER BY p.granted_at DESC
;

-- user_permission_grants_07
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND EXTRACT(YEAR FROM p.granted_at) = 2026
ORDER BY p.granted_at DESC
;

-- user_permission_grants_08
SELECT p.permission, p.granted_at
FROM user_permission_grants p
WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.granted_at DESC
;

-- user_permission_grants_10
SELECT 
    CASE WHEN COUNT(*) > 0 THEN TRUE ELSE FALSE END AS has_permission
FROM user_permission_grants
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND permission IN ('TIMESHEET_LOCK', 'GRANT_PERMISSION')
;

-- user_sessions_01
SELECT COUNT(*) AS active_sessions_count
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.revoked = FALSE
;

-- user_sessions_02
SELECT s.session_id, s.last_active_at, s.created_at, s.revoked
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY s.last_active_at DESC LIMIT 1
;

-- user_sessions_03
SELECT s.session_id, s.created_at, s.last_active_at, s.revoked
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY s.created_at DESC LIMIT 20
;

-- user_sessions_04
SELECT s.session_id, s.created_at, s.last_active_at, s.revoked
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.revoked = TRUE
ORDER BY s.created_at DESC
;

-- user_sessions_05
SELECT EXTRACT(MONTH FROM s.created_at)::int AS month,
       EXTRACT(YEAR FROM s.created_at)::int AS year,
       COUNT(*) AS session_count
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
  AND EXTRACT(YEAR FROM s.created_at) = 2026
GROUP BY 1, 2
ORDER BY 1
;

-- user_sessions_06
SELECT COUNT(*) AS login_count
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
  AND s.created_at >= date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'))
;

-- user_sessions_07
WITH m AS (
    SELECT date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) AS cur,
           (date_trunc('month', (SELECT MAX(created_at) FROM user_sessions WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) - INTERVAL '1 month')::date AS prev
)
SELECT 
    (SELECT COUNT(*) FROM user_sessions s, m WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.created_at >= m.cur AND s.created_at < m.cur + INTERVAL '1 month') AS this_month_sessions,
    (SELECT COUNT(*) FROM user_sessions s, m WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.created_at >= m.prev AND s.created_at < m.prev + INTERVAL '1 month') AS last_month_sessions
;

-- user_sessions_08
SELECT s.session_id, s.created_at, s.last_active_at, s.revoked
FROM user_sessions s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.revoked = FALSE
ORDER BY s.created_at ASC LIMIT 1
;

-- resignation_requests_01
SELECT r.resignation_id, r.reason, r.status, r.submitted_time, r.last_working_date
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY r.submitted_time DESC LIMIT 1
;

-- resignation_requests_02
SELECT COUNT(*) AS total_resignation_requests
FROM resignation_requests
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- resignation_requests_03
SELECT r.last_working_date
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND r.status IN ('APPROVED', 'MANAGER_APPROVED')
ORDER BY r.submitted_time DESC LIMIT 1
;

-- resignation_requests_04
SELECT r.resignation_id, r.submitted_time, r.status, r.last_working_date, r.manager_approved_at, r.hr_approved_at
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY r.submitted_time DESC LIMIT 1
;

-- resignation_requests_05
SELECT r.resignation_id, r.reason, r.status, r.submitted_time, r.last_working_date
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND r.status IN ('REJECTED', 'CANCELLED')
ORDER BY r.submitted_time DESC
;

-- resignation_requests_06
SELECT r.resignation_id, r.submitted_time, r.last_working_date,
       (r.last_working_date - r.submitted_time::date) AS notice_period_days
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY r.submitted_time DESC LIMIT 1
;

-- resignation_requests_07
SELECT lr.from_date, lr.to_date, lr.reason, lr.status, lr.created_at
FROM leave_requests lr
WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY lr.created_at DESC LIMIT 1
;

-- resignation_requests_08
SELECT r.resignation_id, r.reason, r.status, r.submitted_time, r.last_working_date
FROM resignation_requests r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY r.submitted_time DESC LIMIT 100
;

-- work_shifts_01
SELECT s.name AS shift_name,
       sch.day_of_week, sch.start_time, sch.end_time,
       sch.rest_start_time, sch.rest_end_time, sch.is_working
FROM users u
JOIN work_shifts s ON s.shift_id = u.shift_id
JOIN work_shift_schedules sch ON sch.shift_id = s.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
  AND sch.day_of_week = (SELECT EXTRACT(ISODOW FROM work_date)::int FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE ORDER BY work_date DESC LIMIT 1)
;

-- work_shifts_02
SELECT s.name AS shift_name, sch.start_time, sch.end_time, sch.day_of_week
FROM users u
JOIN work_shifts s ON s.shift_id = u.shift_id
JOIN work_shift_schedules sch ON sch.shift_id = s.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND sch.day_of_week = (SELECT EXTRACT(ISODOW FROM work_date)::int FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE ORDER BY work_date DESC LIMIT 1)
;

-- work_shifts_03
SELECT ws.name AS shift_name, wss.day_of_week, wss.rest_start_time, wss.rest_end_time
FROM users u
JOIN work_shifts ws ON ws.shift_id = u.shift_id
JOIN work_shift_schedules wss ON wss.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND wss.day_of_week = (SELECT EXTRACT(ISODOW FROM work_date)::int FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE ORDER BY work_date DESC LIMIT 1)
;

-- work_shifts_04
SELECT w.name AS shift_name, s.day_of_week, s.start_time, s.end_time, s.rest_start_time, s.rest_end_time, s.is_working
FROM users u
JOIN work_shifts w ON w.shift_id = u.shift_id
JOIN work_shift_schedules s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY s.day_of_week
;

-- work_shifts_05
SELECT s.day_of_week, s.start_time, s.end_time, s.is_working
FROM users u
JOIN work_shift_schedules s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_working = FALSE
ORDER BY s.day_of_week
;

-- work_shifts_06
SELECT my_schedule.day_of_week, my_schedule.start_time AS my_start_time, 
       other_schedule.start_time AS other_start_time, ws.name AS shift_name,
       other_schedule.shift_id
FROM users u
JOIN work_shift_schedules my_schedule ON my_schedule.shift_id = u.shift_id
JOIN work_shift_schedules other_schedule ON other_schedule.day_of_week = my_schedule.day_of_week
JOIN work_shifts ws ON ws.shift_id = other_schedule.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' 
  AND other_schedule.shift_id <> u.shift_id
  AND my_schedule.is_working = TRUE 
  AND other_schedule.is_working = TRUE
ORDER BY my_schedule.day_of_week, other_start_time LIMIT 100
;

-- work_shifts_07
SELECT ws.shift_id, ws.name AS shift_name,
       CASE WHEN ws.shift_id = u.shift_id THEN TRUE ELSE FALSE END AS is_my_shift
FROM work_shifts ws
LEFT JOIN users u ON u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- work_shifts_08
SELECT s.name AS shift_name, sch.day_of_week, sch.start_time, sch.end_time, sch.is_working
FROM users u
JOIN work_shifts s ON s.shift_id = u.shift_id
JOIN work_shift_schedules sch ON sch.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND sch.day_of_week IN (6, 7)
ORDER BY sch.day_of_week
;

-- work_shift_schedules_01
SELECT ws.name AS shift_name, s.day_of_week, s.start_time, s.end_time, s.rest_start_time, s.rest_end_time
FROM users u
JOIN work_shifts ws ON ws.shift_id = u.shift_id
JOIN work_shift_schedules s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_working = TRUE AND s.day_of_week BETWEEN 1 AND 5
ORDER BY s.day_of_week
;

-- work_shift_schedules_02
SELECT ws.name AS shift_name, wss.day_of_week, wss.start_time, wss.end_time, wss.is_working
FROM users u
JOIN work_shifts ws ON ws.shift_id = u.shift_id
JOIN work_shift_schedules wss ON wss.shift_id = ws.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND wss.day_of_week IN (6, 7)
ORDER BY wss.day_of_week
;

-- work_shift_schedules_03
SELECT a.work_date,
       ROUND(COALESCE(EXTRACT(EPOCH FROM (a.clock_out_time - a.clock_in_time))/3600, 0)::numeric, 2) AS total_hours,
       ROUND(COALESCE(
           (EXTRACT(EPOCH FROM (a.clock_out_time - a.clock_in_time))/3600) - 
           COALESCE((
               SELECT EXTRACT(EPOCH FROM (s.rest_end_time - s.rest_start_time))/3600 
               FROM work_shift_schedules s 
               WHERE s.shift_id = COALESCE(a.shift_id, u.shift_id) 
                 AND s.day_of_week = EXTRACT(ISODOW FROM a.work_date)::int
                 AND s.is_working = TRUE
           ), 0)
       , 0)::numeric, 2) AS net_work_hours
FROM attendances a
JOIN users u ON u.user_id = a.user_id AND u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE
  AND a.clock_in_time IS NOT NULL AND a.clock_out_time IS NOT NULL
ORDER BY a.work_date DESC LIMIT 30
;

-- work_shift_schedules_04
SELECT s.name AS shift_name,
       ROUND(SUM(EXTRACT(EPOCH FROM (sch.end_time - sch.start_time - COALESCE(sch.rest_end_time - sch.rest_start_time, INTERVAL '0 seconds')))/3600)::numeric, 2) AS total_standard_hours
FROM users u
JOIN work_shifts s ON s.shift_id = u.shift_id
JOIN work_shift_schedules sch ON sch.shift_id = s.shift_id AND sch.is_working = TRUE
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
GROUP BY s.name
;

-- work_shift_schedules_05
SELECT 
    wss.day_of_week, 
    wss.start_time, 
    wss.end_time
FROM users u
JOIN work_shift_schedules wss ON wss.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND wss.is_working = TRUE
ORDER BY wss.start_time ASC, wss.end_time DESC
LIMIT 1
;

-- work_shift_schedules_06
SELECT wss.day_of_week, wss.start_time, wss.end_time, wss.rest_start_time, wss.rest_end_time, wss.is_working
FROM users u
JOIN work_shift_schedules wss ON wss.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY wss.day_of_week
;

-- work_shift_schedules_07
SELECT 
    wss_mon.day_of_week AS monday_day,
    wss_mon.start_time AS monday_start,
    wss_mon.end_time AS monday_end,
    wss_mon.is_working AS monday_is_working,
    wss_sat.day_of_week AS saturday_day,
    wss_sat.start_time AS saturday_start,
    wss_sat.end_time AS saturday_end,
    wss_sat.is_working AS saturday_is_working
FROM users u
JOIN work_shift_schedules wss_mon ON wss_mon.shift_id = u.shift_id AND wss_mon.day_of_week = 1
JOIN work_shift_schedules wss_sat ON wss_sat.shift_id = u.shift_id AND wss_sat.day_of_week = 6
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- work_shift_schedules_08
SELECT ws.day_of_week, ws.start_time, ws.end_time, ws.is_working
FROM users u
JOIN work_shift_schedules ws ON ws.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND ws.is_working = FALSE
ORDER BY ws.day_of_week
;

-- departments_01
SELECT d.name AS department_name
FROM users u
JOIN departments d ON d.department_id = u.department_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- departments_02
SELECT u.employee_code, d.name AS department_name, j.title AS job_title
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- departments_03
SELECT u.employee_code, d.name AS department_name, s.name AS shift_name
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN work_shifts s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- departments_04
SELECT u.joined_date, d.name AS department_name
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- departments_05
SELECT 
    d.department_id, 
    d.name AS department_name,
    CASE WHEN d.department_id = u.department_id THEN TRUE ELSE FALSE END AS is_my_department
FROM departments d
CROSS JOIN users u
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY is_my_department DESC, d.name
;

-- departments_06
SELECT DISTINCT j.title AS job_title
FROM users me
JOIN users u ON u.department_id = me.department_id AND u.is_active = TRUE
JOIN jobs j ON j.job_id = u.job_id
WHERE me.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY job_title
;

-- departments_07
SELECT department_id
FROM users
WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- departments_08
SELECT u.employee_code, d.name AS department_name, j.title AS job_title
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- jobs_01
SELECT j.title AS chuc_danh
FROM users u
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- jobs_02
SELECT j.title AS job_title, d.name AS department_name
FROM users u
LEFT JOIN jobs j ON j.job_id = u.job_id
LEFT JOIN departments d ON d.department_id = u.department_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- jobs_03
SELECT DISTINCT j.title AS job_title
FROM users me
JOIN users u ON u.department_id = me.department_id
JOIN jobs j ON j.job_id = u.job_id
WHERE me.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND u.is_active = TRUE
ORDER BY job_title
;

-- jobs_04
SELECT u.employee_code, j.title AS job_title
FROM users u
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- jobs_05
SELECT j.job_id, j.title,
       CASE WHEN j.job_id = u.job_id THEN 'My Job' ELSE 'Other' END AS status
FROM jobs j
CROSS JOIN users u
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY j.title LIMIT 100
;

-- jobs_06
SELECT u.employee_code, j.title AS chuc_danh, d.name AS phong_ban
FROM users u
LEFT JOIN jobs j ON j.job_id = u.job_id
LEFT JOIN departments d ON d.department_id = u.department_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
;

-- jobs_07
SELECT s.base_salary, s.pay_frequency, s.start_date
FROM salaries s
WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE
;

-- jobs_08
SELECT j.title AS job_title, p.permission, p.granted_at
FROM users u
JOIN jobs j ON j.job_id = u.job_id
LEFT JOIN user_permission_grants p ON p.user_id = u.user_id AND p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY p.granted_at DESC
;

-- holidays_01
SELECT h.date, h.description
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
  AND EXTRACT(MONTH FROM h.date) = (SELECT EXTRACT(MONTH FROM date)::int FROM holidays ORDER BY date DESC LIMIT 1)
ORDER BY h.date
;

-- holidays_02
SELECT COUNT(*) AS total_holidays
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = 2026
;

-- holidays_03
SELECT h.date, h.description 
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = 2026 
ORDER BY h.date
;

-- holidays_04
SELECT h.date, h.description
FROM holidays h
WHERE h.date >= (SELECT MAX(date) FROM holidays)
ORDER BY h.date ASC
LIMIT 1
;

-- holidays_05
SELECT h.date, h.description
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = 2026
  AND EXTRACT(QUARTER FROM h.date) = 2
ORDER BY h.date
;

-- holidays_06
SELECT 
    COUNT(*) FILTER (WHERE EXTRACT(MONTH FROM h.date) BETWEEN 1 AND 6) AS first_half_holidays,
    COUNT(*) FILTER (WHERE EXTRACT(MONTH FROM h.date) BETWEEN 7 AND 12) AS second_half_holidays
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = 2026
;

-- holidays_07
SELECT EXTRACT(MONTH FROM h.date)::int AS month, COUNT(*) AS holiday_count
FROM holidays h
WHERE EXTRACT(YEAR FROM h.date) = 2026
GROUP BY 1
ORDER BY holiday_count DESC, month
LIMIT 1
;

-- holidays_08
SELECT h.date, h.description 
FROM holidays h
WHERE h.date BETWEEN make_date(2026, 4, 30) AND make_date(2026, 5, 1)
ORDER BY h.date
;

-- performance_reviews_01
SELECT pr.review_id, pr.period_year, pr.period_month, pr.period_type, 
       pr.avg_self, pr.avg_manager, pr.overall_summary, pr.next_goals, pr.status
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND pr.period_year = (SELECT MAX(period_year) FROM performance_reviews WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY pr.period_year DESC, pr.period_month DESC LIMIT 100
;

-- performance_reviews_02
SELECT pr.period_year, pr.period_month, pr.period_type, pr.avg_manager, pr.overall_summary
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC LIMIT 1
;

-- performance_reviews_03
SELECT r.period_year, r.period_month, r.avg_self, r.avg_manager,
       (r.avg_self - r.avg_manager) AS diff_score
FROM performance_reviews r
WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY r.period_year DESC, r.period_month DESC LIMIT 1
;

-- performance_reviews_04
SELECT pr.evaluator_id, pr.evaluator_name, pr.period_year, pr.period_month, pr.period_type, pr.status
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC, pr.created_at DESC LIMIT 1
;

-- performance_reviews_05
SELECT pr.period_year, pr.period_month, pr.overall_summary, pr.next_goals
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC LIMIT 1
;

-- performance_reviews_06
SELECT pr.period_year, pr.period_month, pr.period_type, pr.status, pr.leader_confirmed, pr.manager_at
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC LIMIT 1
;

-- performance_reviews_07
WITH ranked_reviews AS (
    SELECT period_year, period_month, avg_self, avg_manager,
           LAG(avg_self) OVER (ORDER BY period_year, period_month) AS prev_avg_self,
           LAG(avg_manager) OVER (ORDER BY period_year, period_month) AS prev_avg_manager
    FROM performance_reviews
    WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'APPROVED'
)
SELECT period_year, period_month, avg_self, prev_avg_self,
       (avg_self - prev_avg_self) AS self_diff,
       avg_manager, prev_avg_manager,
       (avg_manager - prev_avg_manager) AS manager_diff
FROM ranked_reviews
ORDER BY period_year DESC, period_month DESC LIMIT 1
;

-- performance_reviews_08
SELECT pr.period_year, pr.period_month, pr.overall_summary, pr.avg_manager, pr.status
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC LIMIT 1
;

-- performance_reviews_10
SELECT COUNT(*) AS total_reviews
FROM performance_reviews pr
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND pr.period_year = (SELECT MAX(period_year) FROM performance_reviews WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
;

-- performance_scores_01
SELECT pr.period_year, pr.period_month, pr.period_type, pr.status,
       ps.criterion_code, ps.criterion_text, ps.self_score, ps.manager_score, ps.note
FROM performance_scores ps
JOIN performance_reviews pr ON pr.review_id = ps.review_id
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY pr.period_year DESC, pr.period_month DESC, ps.sort_order LIMIT 100
;

-- performance_scores_02
SELECT ps.criterion_code, ps.criterion_text, ps.self_score, ps.manager_score, ps.note
FROM performance_scores ps
JOIN performance_reviews pr ON pr.review_id = ps.review_id AND pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
WHERE pr.period_year = (SELECT MAX(period_year) FROM performance_reviews WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY ps.manager_score ASC, ps.self_score DESC LIMIT 1
;

-- performance_scores_03
SELECT pr.period_year, pr.period_month, ps.criterion_code, ps.criterion_text,
       ps.self_score, ps.manager_score, (ps.self_score - ps.manager_score) AS diff
FROM performance_scores ps
JOIN performance_reviews pr ON pr.review_id = ps.review_id AND pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
WHERE ps.self_score IS NOT NULL AND ps.manager_score IS NOT NULL
ORDER BY diff DESC LIMIT 1
;

-- performance_scores_04
SELECT COUNT(*) AS total_criteria
FROM performance_scores ps
JOIN performance_reviews pr ON pr.review_id = ps.review_id
WHERE pr.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND pr.period_year = (SELECT MAX(period_year) FROM performance_reviews WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
  AND pr.period_month = (SELECT period_month FROM performance_reviews WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY period_year DESC, period_month DESC LIMIT 1)
;

-- asset_assignments_01
SELECT a.asset_code, ac.name AS category_name, a.name AS asset_name, aa.assigned_at, aa.condition_on_assign
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ac ON ac.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active'
ORDER BY aa.assigned_at DESC
;

-- asset_assignments_02
SELECT COUNT(*) AS total_assets
FROM asset_assignments aa
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active'
;

-- asset_assignments_03
SELECT a.asset_code, ast.name AS asset_name, aa.assigned_at, aa.condition_on_assign, aa.status
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND ast.name ILIKE '%Laptop%' AND aa.status = 'active'
ORDER BY aa.assigned_at DESC LIMIT 1
;

-- asset_assignments_04
SELECT a.asset_code, ast.name AS asset_name, aa.assigned_at, aa.returned_at, aa.condition_on_return
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'returned'
ORDER BY aa.returned_at DESC LIMIT 50
;

-- asset_assignments_05
SELECT a.asset_code, ast.name AS asset_name, aa.assigned_at, aa.expected_return_date, aa.status
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active'
ORDER BY aa.assigned_at DESC
;

-- asset_assignments_06
SELECT ar.approver_id, ar.created_at, ar.status
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY ar.created_at DESC LIMIT 1
;

-- asset_assignments_07
SELECT aa.notes, a.asset_code, ast.name AS asset_name, aa.assigned_at, aa.status
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.notes IS NOT NULL
ORDER BY aa.assigned_at DESC LIMIT 50
;

-- asset_requests_01
SELECT ar.request_id, ar.category_id, ar.status, ar.needed_by_date, ar.created_at
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY ar.created_at DESC LIMIT 1
;

-- asset_requests_02
SELECT ar.request_id, ar.category_id, ar.reason, ar.needed_by_date, ar.expected_return_date, ar.status, ar.created_at
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND EXTRACT(YEAR FROM ar.created_at) = 2026
ORDER BY ar.created_at DESC LIMIT 100
;

-- asset_requests_03
SELECT ar.request_id, ar.reason, ar.rejection_reason, ar.created_at
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND ar.status = 'rejected'
ORDER BY ar.created_at DESC LIMIT 50
;

-- asset_requests_04
SELECT COUNT(*) AS total_asset_requests
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND EXTRACT(YEAR FROM ar.created_at) = 2026
;

-- asset_requests_05
SELECT ar.request_id, ar.approver_id, ar.status, ar.created_at
FROM asset_requests ar
WHERE ar.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY ar.created_at DESC LIMIT 1
;

-- assets_01
SELECT a.asset_id, a.asset_code, a.name, ast.name AS category_name, aa.assigned_at, aa.condition_on_assign
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active' AND ast.code_prefix ILIKE '%LAPTOP%'
ORDER BY aa.assigned_at DESC LIMIT 1
;

-- assets_02
SELECT a.asset_code, ac.name AS category_name, a.name AS asset_name, a.warranty_until, aa.status AS assignment_status
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ac ON ac.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active'
  AND ac.code_prefix = 'LAP' OR ac.name ILIKE '%Laptop%'
ORDER BY a.warranty_until DESC LIMIT 10
;

-- assets_03
SELECT a.asset_code, ast.name AS asset_name, a.status AS asset_status, a.location, a.condition_note, aa.assigned_at, aa.condition_on_assign
FROM asset_assignments aa
JOIN assets a ON a.asset_id = aa.asset_id
JOIN asset_categories ast ON ast.category_id = a.category_id
WHERE aa.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND aa.status = 'active'
ORDER BY aa.assigned_at DESC
;

-- it_tickets_01
SELECT it.ticket_id, it.category, it.description, it.status, it.priority, it.created_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af'
ORDER BY it.created_at DESC LIMIT 1
;

-- it_tickets_02
SELECT it.ticket_id, it.category, it.description, it.status, it.priority, it.created_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND EXTRACT(YEAR FROM it.created_at) = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')
ORDER BY it.created_at DESC
LIMIT 100
;

-- it_tickets_03
SELECT COUNT(*) AS total_tickets
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND EXTRACT(YEAR FROM it.created_at) = 2026
;

-- it_tickets_04
SELECT it.ticket_id, it.device_info, it.category, it.description, it.status, it.resolve_note, it.resolved_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND it.category = 'PRINTER'
ORDER BY it.created_at DESC
LIMIT 10
;

-- it_tickets_05
SELECT it.ticket_id, it.category, it.description, it.status, it.assignee_id, it.created_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND it.category = 'NETWORK'
ORDER BY it.created_at DESC LIMIT 10
;

-- it_tickets_06
SELECT it.ticket_id, it.category, it.description, it.priority, it.created_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND it.status IN ('OPEN', 'IN_PROGRESS')
ORDER BY it.created_at DESC
;

-- it_tickets_07
SELECT it.ticket_id, it.category, it.description, it.status, it.priority, it.created_at
FROM it_tickets it
WHERE it.reporter_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND it.priority = 'HIGH'
ORDER BY it.created_at DESC
;

-- multi_01
SELECT 'Nghi tuan thu ' || wss.day_of_week::text AS ngay_nghi FROM users u JOIN work_shift_schedules wss ON wss.shift_id = u.shift_id WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND wss.is_working = FALSE UNION SELECT h.description || ' (' || h.date::text || ')' FROM holidays h WHERE EXTRACT(YEAR FROM h.date) = 2026 LIMIT 100
;

-- multi_02
SELECT u.first_name, u.last_name, d.name AS phong_ban, j.title AS chuc_danh FROM users u JOIN departments d ON d.department_id = u.department_id JOIN jobs j ON j.job_id = u.job_id WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' LIMIT 100
;

-- multi_03
SELECT s.base_salary, s.pay_frequency, b.bank_name, b.account_number, b.account_holder_name FROM salaries s LEFT JOIN user_bank_accounts b ON b.user_id = s.user_id AND b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE WHERE s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE LIMIT 100
;

-- multi_04
SELECT ws.name AS ten_ca, wss.day_of_week, wss.is_working, wss.start_time, wss.end_time, wss.rest_start_time, wss.rest_end_time FROM users u JOIN work_shifts ws ON ws.shift_id = u.shift_id JOIN work_shift_schedules wss ON wss.shift_id = ws.shift_id WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY wss.day_of_week LIMIT 100
;

-- multi_05
SELECT p.period_month, p.period_year, p.net_pay, p.total_deduction, mt.actual_worked_days, mt.actual_work_hours FROM payrolls p JOIN monthly_timesheets mt ON mt.user_id = p.user_id AND mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_month = p.period_month AND mt.period_year = p.period_year WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY p.period_year DESC, p.period_month DESC LIMIT 3
;

-- multi_06
SELECT a.work_date, a.clock_in_time, wss.start_time FROM attendances a JOIN work_shift_schedules wss ON wss.shift_id = a.shift_id AND wss.day_of_week = EXTRACT(ISODOW FROM a.work_date) WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE ORDER BY a.work_date DESC LIMIT 20
;

-- multi_07
WITH ot AS (SELECT EXTRACT(MONTH FROM o.approved_date)::int AS thang, COUNT(*) AS so_don, SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600) AS gio_chi_tiet FROM overtime_records o WHERE o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(YEAR FROM o.approved_date) = (SELECT MAX(EXTRACT(YEAR FROM approved_date)::int) FROM overtime_records WHERE requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND status = 'accepted') GROUP BY 1) SELECT ot.thang, ot.gio_chi_tiet, mt.total_actual_ot_hours AS gio_tong_hop FROM ot JOIN monthly_timesheets mt ON mt.period_month = ot.thang AND mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' WHERE mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') ORDER BY ot.thang LIMIT 100
;

-- multi_08
SELECT p.period_month, p.overtime_pay, COALESCE(SUM(EXTRACT(EPOCH FROM (o.clock_out_time - o.clock_in_time))/3600), 0) AS gio_ot FROM payrolls p LEFT JOIN overtime_records o ON o.requestor_id = p.user_id AND o.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND o.status = 'accepted' AND EXTRACT(MONTH FROM o.approved_date) = p.period_month AND EXTRACT(YEAR FROM o.approved_date) = p.period_year WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') GROUP BY p.period_month, p.overtime_pay ORDER BY p.period_month LIMIT 100
;

-- multi_09
WITH don AS (SELECT EXTRACT(MONTH FROM q.from_date)::int AS thang, COALESCE(SUM(q.paid_leave_days), 0) AS ngay_theo_don FROM leave_requests q WHERE q.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND q.status = 'accepted' AND EXTRACT(YEAR FROM q.from_date) = 2026 GROUP BY 1) SELECT don.thang, don.ngay_theo_don, mt.paid_leave_days AS ngay_tren_cong FROM don JOIN monthly_timesheets mt ON mt.period_month = don.thang AND mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' WHERE mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af') ORDER BY don.thang LIMIT 100
;

-- multi_10
SELECT 'Phep con lai: ' || (u.annual_leave_days - u.used_leave_days)::text AS thong_tin FROM users u WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' UNION ALL SELECT 'Don cho duyet: ' || lr.from_date::text || ' -> ' || lr.to_date::text FROM leave_requests lr WHERE lr.requestor_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND lr.status = 'pending' LIMIT 100
;

-- multi_11
SELECT c.contract_type, c.contract_start_date, c.contract_end_date, s.base_salary, s.pay_frequency FROM user_contracts c JOIN salaries s ON s.user_id = c.user_id AND s.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND s.is_active = TRUE WHERE c.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND c.is_active = TRUE LIMIT 100
;

-- multi_12
SELECT u.first_name, u.last_name, u.email, p.phone_number, p.personal_email, b.bank_name, b.account_number FROM users u JOIN user_profiles p ON p.user_id = u.user_id AND p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' LEFT JOIN user_bank_accounts b ON b.user_id = u.user_id AND b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' LIMIT 100
;

-- multi_13
SELECT a.work_date, a.status, h.description AS trung_ngay_le FROM attendances a LEFT JOIN holidays h ON h.date = a.work_date WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.status IN ('UNEXCUSED_ABSENCE', 'MISSING') AND a.is_deleted = FALSE ORDER BY a.work_date DESC LIMIT 100
;

-- multi_14
SELECT 'Chuc danh: ' || j.title || ' - Phong: ' || d.name AS thong_tin FROM users u JOIN jobs j ON j.job_id = u.job_id JOIN departments d ON d.department_id = u.department_id WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' UNION ALL SELECT 'Quyen: ' || g.permission FROM user_permission_grants g WHERE g.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' LIMIT 100
;

-- multi_15
SELECT r.status, r.reason, r.submitted_time, r.last_working_date, r.manager_approved_at, r.hr_approved_at, u.joined_date FROM resignation_requests r JOIN users u ON u.user_id = r.user_id AND u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' WHERE r.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY r.submitted_time DESC LIMIT 1
;

-- multi_16
SELECT p.period_month, p.period_year, p.net_pay, b.bank_name, b.account_number, b.account_holder_name FROM payrolls p JOIN user_bank_accounts b ON b.user_id = p.user_id AND b.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND b.is_default = TRUE WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' ORDER BY p.period_year DESC, p.period_month DESC LIMIT 1
;

-- multi_19
WITH luong AS (SELECT COALESCE(SUM(p.net_pay), 0) AS tong FROM payrolls p WHERE p.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND p.period_year = (SELECT MAX(period_year) FROM payrolls WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')), gio AS (SELECT COALESCE(SUM(mt.actual_work_hours), 0) AS tong FROM monthly_timesheets mt WHERE mt.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND mt.period_year = (SELECT MAX(period_year) FROM monthly_timesheets WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af')) SELECT luong.tong AS tong_thu_nhap, gio.tong AS tong_gio, luong.tong / NULLIF(gio.tong, 0) AS binh_quan_moi_gio FROM luong, gio LIMIT 100
;

