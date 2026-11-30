SELECT a.work_date, a.clock_in_time, a.clock_out_time, a.status
FROM attendances a
WHERE a.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND a.is_deleted = FALSE AND a.work_date = (SELECT MAX(work_date) FROM attendances WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af' AND is_deleted = FALSE)