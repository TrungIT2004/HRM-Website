-- 4 mẫu đơn trong bảng documents ghi object key lệch hoa/thường so với object thật
-- trên bucket don-cong-ty ("Bien" vs "bien") -> GET /s3/don-cong-ty/<key> trả 404.
-- S3 phân biệt hoa/thường, nên sửa DB theo đúng tên object đang có (không di chuyển file).
-- Kết quả mong đợi: UPDATE 4.
BEGIN;

CREATE TEMP TABLE _fix_form_key (old_key VARCHAR(500), new_key VARCHAR(500)) ON COMMIT DROP;
INSERT INTO _fix_form_key (old_key, new_key) VALUES
    ('MEETING/2. Mau Bien ban cuoc hop co dong.docx',   'MEETING/2. Mau bien ban cuoc hop co dong.docx'),
    ('MEETING/3. Mau Bien ban cuoc hop chi bo.docx',    'MEETING/3. Mau bien ban cuoc hop chi bo.docx'),
    ('MEETING/4. Mau Bien ban cuoc hop giao ban.docx',  'MEETING/4. Mau bien ban cuoc hop giao ban.docx'),
    ('MEETING/7. Mau Bien ban cuoc hop tieng Anh.docx', 'MEETING/7. Mau bien ban cuoc hop tieng Anh.docx');

UPDATE documents d
SET s3_object_key = f.new_key,
    file_path     = f.new_key,
    file_url      = '/s3/don-cong-ty/' || replace(f.new_key, ' ', '%20'),
    updated_at    = now()
FROM _fix_form_key f
WHERE d.s3_object_key = f.old_key;

COMMIT;
