SELECT joined_date,
       EXTRACT(YEAR FROM AGE(CURRENT_DATE, joined_date))::int AS years,
       EXTRACT(MONTH FROM AGE(CURRENT_DATE, joined_date))::int AS months
FROM users WHERE user_id = '35337165-e0d0-4dd1-9c67-cc48180363af'