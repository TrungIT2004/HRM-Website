"""
One-off backfill (chạy 1 lần sau khi deploy image AI mới):

Đẩy các tài liệu đang CHỈ có trên đĩa local (`uploads/documents/`) lên bucket
RustFS và ghi `s3_object_key`/`s3_bucket` vào knowledge_documents — tài liệu AI
chuyển sang bucket-primary. An toàn chạy lại nhiều lần: chỉ xử lý row còn thiếu
key, object trùng tên thì ghi đè bằng chính file local.

Chạy trong container backend EC2:
    docker exec -it hrm-ai-service python3 scripts/backfill_docs_to_s3.py
"""
import mimetypes
import os
import sys
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.storage.s3_storage import s3_storage  # noqa: E402


def main() -> int:
    if not s3_storage.is_s3_enabled():
        print("S3 chưa sẵn sàng (kiểm tra R2_ENDPOINT / R2_ACCESS_KEY_ID / R2_BUCKET_DOCS)")
        return 1

    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cursor = conn.cursor()
    uploaded = skipped = missing = 0

    try:
        cursor.execute(
            "SELECT id, file_name, file_path, s3_object_key "
            "FROM knowledge_documents ORDER BY created_at"
        )
        for doc_id, file_name, file_path, s3_key in cursor.fetchall():
            local_path = Path(file_path or "")
            if not local_path.exists():
                print(f"MISSING  {file_name} <- không thấy {file_path}")
                missing += 1
                continue

            key = s3_key or s3_storage.build_object_key(file_name)
            content_type = mimetypes.guess_type(file_name)[0] or "application/octet-stream"
            if not s3_storage.upload_file_from_path(local_path, key, content_type):
                print(f"FAILED   {key}")
                skipped += 1
                continue

            cursor.execute(
                "UPDATE knowledge_documents SET s3_object_key = %s, s3_bucket = %s WHERE id = %s",
                (key, s3_storage.bucket_name, doc_id),
            )
            conn.commit()
            print(f"{'UPDATED ' if s3_key else 'UPLOADED'} {key}")
            uploaded += 1

        print(f"\nuploaded={uploaded} skipped={skipped} missing_local={missing}")
    finally:
        cursor.close()
        conn.close()

    return 0 if missing == 0 and skipped == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
