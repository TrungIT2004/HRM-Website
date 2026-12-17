-- Bucket-primary cho tài liệu AI (2026-12): knowledge_documents phải nhớ object
-- nằm ở đâu trong RustFS, nếu không upload mới chỉ ghi đĩa local và bucket
-- vĩnh viễn lệch với danh sách trên web.
ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS s3_object_key VARCHAR(1024);
ALTER TABLE knowledge_documents ADD COLUMN IF NOT EXISTS s3_bucket VARCHAR(255);
