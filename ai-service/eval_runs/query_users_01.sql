SELECT annual_leave_days, used_leave_days,
       (annual_leave_days - used_leave_days) AS remaining_days
FROM users WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'