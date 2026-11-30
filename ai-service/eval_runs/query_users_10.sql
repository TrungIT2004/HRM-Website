SELECT u.employee_code, d.name AS department_name, s.name AS shift_name
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN work_shifts s ON s.shift_id = u.shift_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'