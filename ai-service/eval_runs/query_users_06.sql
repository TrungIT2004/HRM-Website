SELECT d.name AS department_name, j.title AS job_title
FROM users u
LEFT JOIN departments d ON d.department_id = u.department_id
LEFT JOIN jobs j ON j.job_id = u.job_id
WHERE u.user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'