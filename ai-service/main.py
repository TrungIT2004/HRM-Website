import os
import sys
import hashlib
import threading
from pathlib import Path
from typing import List, Optional
import urllib.parse

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
from pydantic import BaseModel, Field
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks, Query, Header, Security
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from dotenv import load_dotenv
load_dotenv()

from src.pipeline import IngestionPipeline
from src.embeddings.local_embedder import LocalEmbedder
from src.chat.chat_service import ChatService
from src.db.session import get_db_connection
from src.storage.s3_storage import s3_storage

app = FastAPI(
    title="HRM AI RAG Service",
    description="Enterprise Document Ingestion, Management & Vector Search API",
    version="1.0.0"
)


@app.get("/health")
def health():
    return {"status": "ok"}

# Internal security secret shared between Spring Boot & FastAPI
INTERNAL_API_SECRET = os.getenv("INTERNAL_API_SECRET")

async def verify_internal_secret(x_internal_secret: Optional[str] = Header(None)):
    """
    Ensures the request comes from our trusted Spring Boot Gateway.
    Rejects direct untrusted external calls with 403 Forbidden.
    """
    if INTERNAL_API_SECRET:
        if not x_internal_secret or x_internal_secret != INTERNAL_API_SECRET:
            raise HTTPException(
                status_code=403,
                detail="Truy cập bị từ chối: Thiếu hoặc sai header 'X-Internal-Secret'. Chỉ Spring Boot backend mới có quyền gọi API này."
            )


def check_department_access(user_dept: Optional[str], allowed_departments) -> None:
    """PBAC: nếu có user_dept thì phải nằm trong allowed_departments (hoặc tài liệu mở cho ALL)."""
    if not user_dept or not user_dept.strip():
        return
    clean_dept = urllib.parse.unquote(user_dept).strip()
    while "%" in clean_dept:
        clean_dept = urllib.parse.unquote(clean_dept).strip()
    if "ALL" in allowed_departments or clean_dept in allowed_departments:
        return
    raise HTTPException(
        status_code=403,
        detail=f"Nhân viên phòng ban '{clean_dept}' không có quyền truy cập tài liệu này!"
    )

# Initialize AI components
pipeline = IngestionPipeline(enrich_with_llm=True)
embedder = LocalEmbedder()
chat_service = ChatService()

# Setup Local Storage for documents
BASE_UPLOAD_DIR = Path("uploads")
DOCS_STORAGE_DIR = BASE_UPLOAD_DIR / "documents"
DOCS_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# Disabled public static mount to protect confidential documents from unauthorized downloads.
# All document downloads must pass through Spring Boot Gateway with PBAC authorization.
# app.mount("/static", StaticFiles(directory=str(BASE_UPLOAD_DIR)), name="static")


# AI DB lưu allowed_departments bằng tên chuẩn, còn HRM DB/JWT dùng tên ngắn (vd "IT").
# Chuẩn hóa tại đây để chat và fallback đều khớp, kể cả khi gateway chưa normalize.
_DEPT_ALIASES = {"IT": "Information Technology"}


def normalize_department(name: str | None) -> str | None:
    """Map tên phòng ban ngắn về tên chuẩn dùng trong allowed_departments."""
    if not name or not name.strip():
        return None
    trimmed = name.strip()
    return _DEPT_ALIASES.get(trimmed.upper(), trimmed)


def get_hrm_user_department(user_id: str) -> str | None:
    """Fallback: lookup department name from HRM DB if gateway didn't send it."""
    if not user_id or user_id == "ANONYMOUS":
        return None
    try:
        conn = get_hrm_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT d.name
            FROM users u
            JOIN departments d ON d.department_id = u.department_id
            WHERE u.user_id = %s
        """, (user_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return normalize_department(row[0]) if row else None
    except Exception:
        return None


def get_unique_filename(directory: Path, original_filename: str, current_hash: str) -> str:
    """
    Giữ nguyên tên file gốc khi upload vào thư mục lưu trữ.
    Nếu file cùng tên đã tồn tại trên đĩa mà khác file_hash:
    Tự động gắn thêm hậu tố _v2, _v3,... trước đuôi file (extension).
    Nếu cùng tên và cùng hash: giữ nguyên để overwrite/tái sử dụng.
    """
    clean_name = Path(original_filename).name
    path_obj = Path(clean_name)
    stem = path_obj.stem
    suffix = path_obj.suffix

    candidate_name = clean_name
    target_path = directory / candidate_name

    # Nếu file chưa tồn tại trong thư mục, dùng tên gốc
    if not target_path.exists():
        return candidate_name

    # Nếu file đã tồn tại, kiểm tra xem có cùng nội dung (hash) không
    try:
        with open(target_path, "rb") as f:
            existing_hash = hashlib.sha256(f.read()).hexdigest()
        if existing_hash == current_hash:
            return candidate_name
    except Exception:
        pass

    # Nếu trùng tên nhưng khác nội dung (khác file_hash), tìm hậu tố _v2, _v3,...
    version = 2
    while True:
        candidate_name = f"{stem}_v{version}{suffix}"
        candidate_path = directory / candidate_name
        if not candidate_path.exists():
            return candidate_name
        try:
            with open(candidate_path, "rb") as f:
                cand_hash = hashlib.sha256(f.read()).hexdigest()
            if cand_hash == current_hash:
                return candidate_name
        except Exception:
            pass
        version += 1


def enrich_saved_chunks(document_id: str, chunks: List) -> None:
    """Bổ sung metadata SAU khi chunks đã lưu và đã search được.

    Gemini 503 giữ một request 15-20s. Nếu enrich trước khi lưu thì document nằm
    PROCESSING suốt thời gian đó mà nội dung vẫn chưa dùng được. Chạy sau khi lưu:
    tìm kiếm bằng content_vector có ngay, metadata vào DB muộn hơn nhưng chất lượng
    như cũ. Chunk nào LLM thất bại thì giữ nguyên (không ghi metadata rác của fallback).
    """
    if not pipeline.enricher:
        return
    try:
        enriched = pipeline.enricher.enrich_all(chunks)
        done = [c for c in enriched if c.enriched_by_llm]
        if not done:
            print(f"[Enricher] Không enrich được chunk nào cho {document_id} - giữ nguyên")
            return

        embedder.embed_chunks(done)  # dựng questions_vector từ câu hỏi thật

        rows = [
            (c.summary, c.keywords, c.hypothetical_questions, c.questions_vector,
             document_id, i + 1)
            for i, c in enumerate(enriched) if c.enriched_by_llm
        ]
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.executemany(
                    "UPDATE document_chunks SET summary=%s, keywords=%s, hypothetical_questions=%s, "
                    "questions_vector=%s WHERE document_id=%s AND chunk_index=%s;",
                    rows
                )
            conn.commit()
        finally:
            conn.close()
        print(f"[Enricher] Đã cập nhật metadata cho {len(rows)}/{len(chunks)} chunks của {document_id}")
    except Exception as e:
        print(f"[Enricher] Enrichment nền lỗi cho {document_id}: {e}")


def process_document_background(
    document_id: str,
    file_path: Path,
    filename: str,
    jobs: Optional[List[str]] = None,
    depts: Optional[List[str]] = None,
    old_file_path: Optional[str] = None,
    roles: Optional[List[str]] = None
):
    """
    Background worker:
    1. Cleans up old physical file if replacing
    2. Clears old chunks from database
    3. Runs Document Parser & Legal Chunker
    4. Runs Ollama Cloud for Summaries & Reverse HyDE Questions
    5. Runs Google Gemini for 768d Vector Embeddings
    6. Inserts new Chunks + Vectors into PostgreSQL
    7. Updates Document status to COMPLETED / FAILED
    """
    import time
    effective_jobs = jobs or roles or ["ALL"]
    effective_depts = depts or ["ALL"]

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        start_time = time.time()
        print(f"\n{'='*60}")
        print(f"[Worker] Starting background processing for: {filename} (ID: {document_id})")
        print(f"[Worker] File: {file_path}")
        print(f"[Worker] Jobs: {effective_jobs}, Depts: {effective_depts}")
        print(f"{'='*60}")

        # Step 1 & 2: Parse & chunk only. Enrichment chạy SAU khi lưu để 503 Gemini
        # không giữ document ở trạng thái PROCESSING.
        print(f"[Worker] Step 1/4: Parsing document with PDFParser...")
        parse_start = time.time()
        chunks = pipeline.process_file(
            file_path=file_path,
            allowed_jobs=effective_jobs,
            allowed_departments=effective_depts,
            enrich=False
        )
        parse_time = time.time() - parse_start
        print(f"[Worker] Step 1/4: Parsed & chunked in {parse_time:.2f}s - {len(chunks)} chunks created")
        if not chunks:
            raise RuntimeError(
                "Không trích xuất được nội dung từ file (PDF scan và OCR thất bại). "
                "Xem log [OCR] phía trên để biết lý do."
            )

        # Log chunk details (metadata rỗng ở bước này — enrich_saved_chunks điền sau khi lưu)
        for i, chunk in enumerate(chunks):
            print(f"  [Chunk {i+1}] Type: {chunk.chunk_type}, Page: {chunk.page_number}, "
                  f"Chars: {len(chunk.content)}, HasSummary: {bool(chunk.summary)}, "
                  f"HasKeywords: {bool(chunk.keywords)}, HasQuestions: {bool(chunk.hypothetical_questions)}")
            if chunk.hypothetical_questions:
                print(f"    Questions: {chunk.hypothetical_questions[:2]}...")
            if chunk.summary:
                print(f"    Summary: {chunk.summary[:100]}...")

        # Step 3 & 4: Embed with LocalEmbedder on GPU/CPU
        print(f"[Worker] Step 2/4: Generating local 768d vectors (Offline CUDA Batch mode)...")
        embed_start = time.time()
        chunks = embedder.embed_chunks(chunks, batch_size=32)
        embed_time = time.time() - embed_start
        print(f"[Worker] Step 2/4: Embedded {len(chunks)} chunks in {embed_time:.2f}s")

        # Verify vectors
        for i, chunk in enumerate(chunks):
            has_content_vec = chunk.content_vector is not None and len(chunk.content_vector) > 0
            has_question_vec = chunk.questions_vector is not None and len(chunk.questions_vector) > 0
            print(f"  [Chunk {i+1}] ContentVec: {has_content_vec} ({len(chunk.content_vector) if has_content_vec else 0}d), "
                  f"QuestionVec: {has_question_vec} ({len(chunk.questions_vector) if has_question_vec else 0}d)")

        # Step 5: Atomic Transaction - Save chunks
        print(f"[Worker] Step 3/4: Saving {len(chunks)} chunks to PostgreSQL...")
        save_start = time.time()
        cursor.execute("DELETE FROM document_chunks WHERE document_id = %s;", (document_id,))

        from psycopg2.extras import execute_values
        chunk_records = [
            (
                document_id, i + 1, chunk.chunk_type, chunk.breadcrumb, chunk.content, chunk.page_number,
                chunk.summary, chunk.keywords, chunk.hypothetical_questions,
                chunk.allowed_jobs, chunk.allowed_departments,
                chunk.content_vector, chunk.questions_vector
            )
            for i, chunk in enumerate(chunks)
        ]
        execute_values(
            cursor,
            """
            INSERT INTO document_chunks (
                document_id, chunk_index, chunk_type, breadcrumb, content, page_number,
                summary, keywords, hypothetical_questions, allowed_jobs, allowed_departments,
                content_vector, questions_vector
            ) VALUES %s;
            """,
            chunk_records
        )

        # Step 6: Update knowledge_documents to COMPLETED
        cursor.execute(
            "UPDATE knowledge_documents SET status = 'COMPLETED', error_message = NULL, updated_at = NOW() WHERE id = %s;",
            (document_id,)
        )
        conn.commit()
        save_time = time.time() - save_start

        total_time = time.time() - start_time
        print(f"[Worker] Step 4/4: Saved to DB in {save_time:.2f}s")
        print(f"{'='*60}")
        print(f"[Worker] COMPLETED: {filename} in {total_time:.2f}s total")
        print(f"  Parse: {parse_time:.2f}s | Embed: {embed_time:.2f}s | DB: {save_time:.2f}s")
        print(f"  Chunks: {len(chunks)} | Vectors: {sum(1 for c in chunks if c.content_vector)} content + "
              f"{sum(1 for c in chunks if c.questions_vector)} questions")
        print(f"{'='*60}\n")

        # Step 7: Dọn dẹp file vật lý cũ chỉ khi đã nạp thành công toàn bộ
        if old_file_path and os.path.exists(old_file_path) and old_file_path != str(file_path):
            try:
                os.remove(old_file_path)
                print(f"[Worker] Removed old physical file: {old_file_path}")
            except Exception as e:
                print(f"[Worker] Warning: could not remove old file {old_file_path}: {e}")

        print(f"[Worker] ✅ Successfully finished processing {filename} ({len(chunks)} chunks).")

        # Enrichment chạy nền sau khi document đã search được. Thread riêng để lỗi
        # enrichment không thể rơi vào except bên dưới và đánh FAILED một doc đã lưu.
        threading.Thread(
            target=enrich_saved_chunks,
            args=(document_id, chunks),
            daemon=True
        ).start()

    except Exception as e:
        conn.rollback()
        print(f"[Worker] ❌ Failed to process {filename}: {e}")
        cursor.execute(
            "UPDATE knowledge_documents SET status = 'FAILED', error_message = %s, updated_at = NOW() WHERE id = %s;",
            (str(e), document_id)
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


@app.on_event("startup")
async def resume_interrupted_documents():
    """
    On startup, inspect if any documents were left in 'PROCESSING' state
    (e.g., if the server was restarted or reloaded during an upload).
    Automatically finishes them in the background.
    """
    import threading, time
    def _recover():
        time.sleep(3)
        try:
            c = get_db_connection()
            cur = c.cursor()
            cur.execute("SELECT id, file_path, file_name, allowed_departments FROM knowledge_documents WHERE status = 'PROCESSING';")
            stuck_docs = cur.fetchall()
            cur.close()
            c.close()
            if stuck_docs:
                print(f"[AutoRecovery] Phát hiện {len(stuck_docs)} tài liệu chưa hoàn tất. Tự động tiếp tục xử lý ngầm...")
                for doc in stuck_docs:
                    d_id, f_path, f_name, depts = doc
                    if f_path and os.path.exists(f_path):
                        process_document_background(
                            document_id=str(d_id),
                            file_path=Path(f_path),
                            filename=f_name,
                            jobs=["ALL"],
                            depts=depts or ["ALL"]
                        )
                    else:
                        print(f"[AutoRecovery] File không tồn tại: {f_path}. Đánh dấu FAILED.")
                        c2 = get_db_connection()
                        cur2 = c2.cursor()
                        cur2.execute("UPDATE knowledge_documents SET status = 'FAILED', error_message = 'File không tồn tại trên ổ cứng' WHERE id = %s;", (d_id,))
                        c2.commit()
                        cur2.close()
                        c2.close()
        except Exception as err:
            print(f"[AutoRecovery] Lỗi khi kiểm tra khôi phục tài liệu: {err}")

    threading.Thread(target=_recover, daemon=True).start()


# ==========================================
# 1. DOCUMENT INGESTION (UPLOAD) API
# ==========================================
@app.post("/api/v1/documents/upload", dependencies=[Security(verify_internal_secret)])
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    allowed_jobs: Optional[str] = Form(None),
    allowed_roles: Optional[str] = Form(None),
    allowed_departments: str = Form("ALL"),
    uploaded_by: str = Form("ADMIN")
):
    """
    Receives file, stores it in S3 (tai-lieu-doanh-nghiep bucket), registers a DB record 
    with S3 object key, and dispatches the background worker.
    Falls back to local storage if S3 is unavailable.
    """
    contents = await file.read()
    file_size = len(contents)

    file_hash = hashlib.sha256(contents).hexdigest()

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 0. Kiểm tra trùng nội dung (SHA-256): nếu đã tồn tại -> không lưu file mới, trả về DUPLICATE
        cursor.execute(
            "SELECT id, file_name, file_path, file_size, s3_object_key, s3_bucket FROM knowledge_documents WHERE file_hash = %s;",
            (file_hash,)
        )
        existing = cursor.fetchone()
        if existing:
            return {
                "status": "DUPLICATE",
                "message": f"Nội dung file này đã được tải lên trước đó ('{existing[1]}').",
                "document_id": str(existing[0]),
                "file_name": existing[1],
                "file_path": existing[2],
                "file_size": existing[3],
                "file_hash": file_hash,
                "file_url": f"/api/ai/documents/{existing[0]}/download"
            }

        # 1. Danh sách phòng ban được phép đọc tài liệu (PBAC)
        depts = [d.strip() for d in allowed_departments.split(",") if d.strip()] or ["ALL"]

        # 2. Lưu local trước để lấy tên file duy nhất, rồi dùng chính tên đó làm S3 key
        #    (tránh 2 tài liệu khác nội dung nhưng trùng tên ghi đè nhau trên bucket).
        saved_filename = get_unique_filename(DOCS_STORAGE_DIR, file.filename, file_hash)
        saved_file_path = DOCS_STORAGE_DIR / saved_filename
        with open(saved_file_path, "wb") as f:
            f.write(contents)

        s3_object_key = s3_storage.build_object_key(saved_filename)

        # 3. Upload S3 (bucket-primary); local giữ lại làm fallback để ingest/parse
        import io
        file_obj = io.BytesIO(contents)
        s3_uploaded = s3_storage.upload_file(file_obj, s3_object_key, file.content_type or "application/octet-stream")

        file_type = saved_filename.split(".")[-1].lower() if "." in saved_filename else ""

        # 4. Insert into knowledge_documents with status PROCESSING
        # Store both local path (for processing) and S3 object key (for reference)
        cursor.execute(
            """
            INSERT INTO knowledge_documents (
                file_name, file_type, file_hash, file_path, file_size, uploaded_by, status,
                allowed_departments, s3_object_key, s3_bucket
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
            """,
            (saved_filename, file_type, file_hash, str(saved_file_path), file_size, uploaded_by, "PROCESSING", 
             depts, s3_object_key if s3_uploaded else None, s3_storage.bucket_name if s3_uploaded else None)
        )
        document_id = str(cursor.fetchone()[0])
        conn.commit()

        # 6. Dispatch background task
        background_tasks.add_task(
            process_document_background,
            document_id=document_id,
            file_path=saved_file_path,
            filename=saved_filename,
            jobs=["ALL"],
            depts=depts
        )

        return {
            "status": "PROCESSING",
            "message": "Tài liệu đã được tiếp nhận và đang được xử lý ngầm (Background Task).",
            "document_id": document_id,
            "file_name": saved_filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "file_url": f"/api/ai/documents/{document_id}/download",
            "s3_object_key": s3_object_key if s3_uploaded else None,
            "s3_bucket": s3_storage.bucket_name if s3_uploaded else None
        }

    finally:
        cursor.close()
        conn.close()


@app.put("/api/v1/documents/{document_id}", dependencies=[Security(verify_internal_secret)])
async def update_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    allowed_jobs: Optional[str] = Form(None),
    allowed_roles: Optional[str] = Form(None),
    allowed_departments: Optional[str] = Form(None),
    updated_by: Optional[str] = Form("ADMIN")
):
    """
    In-place update for an existing document (Cách 1):
    1. Kiểm tra tài liệu tồn tại trong CSDL.
    2. Đọc file mới và tính mã SHA-256.
    3. Nếu file giống 100% (SHA-256 không đổi) -> Báo UNCHANGED không cần chạy lại.
    4. Nếu nội dung mới:
       - Lưu file mới vào S3 và local fallback.
       - Cập nhật thông tin file_name, file_hash, file_path, status='PROCESSING', s3_object_key.
       - Chạy Background Task: Xóa file cũ, Xóa toàn bộ vector/chunk cũ, 
         chạy Ollama + Gemini nạp vector mới toanh.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id, file_name, file_hash, file_path, allowed_departments, s3_object_key, s3_bucket FROM knowledge_documents WHERE id = %s;",
            (document_id,)
        )
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu cần cập nhật!")

        _, old_file_name, old_hash, old_path, old_depts, old_s3_key, old_s3_bucket = existing

        contents = await file.read()
        file_size = len(contents)

        # 2. Tính mã SHA-256 mới
        hasher = hashlib.sha256()
        hasher.update(contents)
        new_hash = hasher.hexdigest()

        # 3. Kiểm tra xem nội dung có thay đổi không
        if new_hash == old_hash:
            return {
                "status": "UNCHANGED",
                "message": f"Nội dung file mới hoàn toàn trùng khớp với phiên bản hiện tại (SHA-256 không đổi). Không cần cập nhật!",
                "document_id": document_id,
                "file_name": old_file_name
            }

        # 4. Lưu local trước để lấy tên file duy nhất, rồi dùng chính tên đó làm S3 key
        saved_filename = get_unique_filename(DOCS_STORAGE_DIR, file.filename, new_hash)
        new_file_path = DOCS_STORAGE_DIR / saved_filename
        with open(new_file_path, "wb") as f:
            f.write(contents)

        depts = [d.strip() for d in allowed_departments.split(",") if d.strip()] if allowed_departments else (old_depts or ["ALL"])
        s3_object_key = s3_storage.build_object_key(saved_filename)

        # 5. Upload S3 (bucket-primary)
        import io
        file_obj = io.BytesIO(contents)
        s3_uploaded = s3_storage.upload_file(file_obj, s3_object_key, file.content_type or "application/octet-stream")

        file_type = saved_filename.split(".")[-1].lower() if "." in saved_filename else ""

        # 6. Cập nhật bản ghi knowledge_documents
        cursor.execute(
            """
            UPDATE knowledge_documents
            SET file_name = %s,
                file_type = %s,
                file_hash = %s,
                file_path = %s,
                file_size = %s,
                uploaded_by = %s,
                allowed_departments = %s,
                status = 'PROCESSING',
                error_message = NULL,
                updated_at = NOW(),
                s3_object_key = %s,
                s3_bucket = %s
            WHERE id = %s;
            """,
            (saved_filename, file_type, new_hash, str(new_file_path), file_size, updated_by or "ADMIN", depts, 
             s3_object_key if s3_uploaded else None, s3_storage.bucket_name if s3_uploaded else None, document_id)
        )
        conn.commit()

        # 8. Delete old S3 object only after the replacement was uploaded successfully
        if s3_uploaded and old_s3_key and old_s3_bucket and s3_storage.is_s3_enabled():
            try:
                s3_storage.delete_file(old_s3_key, old_s3_bucket)
            except Exception as e:
                logger.warning(f"Could not delete old S3 object {old_s3_key}: {e}")

        # 9. Kích hoạt Worker ngầm để dọn chunk cũ & nạp chunk mới
        background_tasks.add_task(
            process_document_background,
            document_id=document_id,
            file_path=new_file_path,
            filename=saved_filename,
            jobs=["ALL"],
            depts=depts,
            old_file_path=old_path if old_path != str(new_file_path) else None
        )

        return {
            "status": "PROCESSING",
            "message": f"Tài liệu '{saved_filename}' đang được thay thế và cập nhật lại toàn bộ vector ngầm.",
            "document_id": document_id,
            "old_file_name": old_file_name,
            "new_file_name": saved_filename,
            "new_file_size": file_size,
            "new_file_hash": new_hash,
            "new_file_url": f"/api/ai/documents/{document_id}/download"
        }

    finally:
        cursor.close()
        conn.close()


# ==========================================
# 2. DOCUMENT MANAGEMENT (CRUD) APIS
# ==========================================
@app.get("/api/v1/documents", dependencies=[Security(verify_internal_secret)])
async def list_documents(
    status: Optional[str] = Query(None, description="Filter by status (PROCESSING, COMPLETED, FAILED)"),
    search: Optional[str] = Query(None, description="Search by document name"),
    department: Optional[str] = Query(None, description="Filter by specific department"),
    user_dept: Optional[str] = Query(None, description="Current employee department for access control"),
    owner_name: Optional[str] = Query(None, description="Uploader full name: owner always sees own documents")
):
    """List all ingested documents with chunk counts, allowed departments, and download URLs."""
    def clean_param(val: Optional[str]) -> Optional[str]:
        if not val:
            return None
        v = str(val).strip()
        if not v:
            return None
        prev = None
        while prev != v and "%" in v:
            prev = v
            v = urllib.parse.unquote(v)
        return v.strip()

    status = clean_param(status)
    search = clean_param(search)
    department = clean_param(department)
    user_dept = clean_param(user_dept)
    owner_name = clean_param(owner_name)

    print(f"[DEBUG FASTAPI list_documents] status={status}, search={search}, department={department}, user_dept={user_dept}")
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        query = """
            SELECT 
                d.id, d.file_name, d.file_type, d.file_size, d.file_hash, 
                d.uploaded_by, d.status, d.file_path, d.error_message, 
                d.created_at, d.updated_at,
                COUNT(c.id) as chunk_count,
                d.allowed_departments
            FROM knowledge_documents d
            LEFT JOIN document_chunks c ON d.id = c.document_id
            WHERE 1=1
        """
        params = []
        if status:
            query += " AND d.status = %s"
            params.append(status.upper())
        if search:
            query += " AND d.file_name ILIKE %s"
            params.append(f"%{search}%")

        # Ràng buộc phân quyền PBAC: Nhân viên chỉ được xem tài liệu ALL hoặc phòng ban của mình.
        # Owner luôn thấy file của mình kể cả khi scope không chứa phòng mình.
        if user_dept and user_dept.strip():
            clean_user_dept = user_dept.strip()
            if owner_name and owner_name.strip():
                query += " AND (d.allowed_departments && %s::varchar[] OR 'ALL' = ANY(d.allowed_departments) OR d.uploaded_by ILIKE %s)"
                params.extend([[clean_user_dept, "ALL"], owner_name.strip()])
            else:
                query += " AND (d.allowed_departments && %s::varchar[] OR 'ALL' = ANY(d.allowed_departments))"
                params.append([clean_user_dept, "ALL"])

        # Bộ lọc tìm kiếm theo phòng ban do người dùng chọn trên UI (nếu là 'ALL' hoặc để trống -> xem tất cả tài liệu có quyền xem)
        if department and department.strip() and department.strip().upper() != "ALL":
            target_dept = department.strip()
            query += " AND (%s = ANY(d.allowed_departments))"
            params.append(target_dept)

        query += " GROUP BY d.id, d.allowed_departments ORDER BY d.created_at DESC;"

        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()

        docs = []
        for r in rows:
            docs.append({
                "id": str(r[0]),
                "file_name": r[1],
                "file_type": r[2],
                "file_size": r[3],
                "file_hash": r[4],
                "uploaded_by": r[5],
                "status": r[6],
                "file_url": f"/api/ai/documents/{r[0]}/download",
                "error_message": r[8],
                "created_at": r[9].isoformat() if r[9] else None,
                "updated_at": r[10].isoformat() if r[10] else None,
                "chunk_count": r[11],
                "allowed_departments": r[12] if r[12] else ["ALL"]
            })

        return {"total": len(docs), "documents": docs}
    finally:
        cursor.close()
        conn.close()


@app.get("/api/v1/documents/{document_id}", dependencies=[Security(verify_internal_secret)])
async def get_document_detail(document_id: str):
    """Get detail and processing status of a single document."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT 
                d.id, d.file_name, d.file_type, d.file_size, d.file_hash,
                d.uploaded_by, d.status, d.file_path, d.error_message, 
                d.created_at, d.updated_at,
                COUNT(c.id) as chunk_count,
                d.allowed_departments
            FROM knowledge_documents d
            LEFT JOIN document_chunks c ON d.id = c.document_id
            WHERE d.id = %s
            GROUP BY d.id, d.allowed_departments;
            """,
            (document_id,)
        )
        r = cursor.fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu!")

        return {
            "id": str(r[0]),
            "file_name": r[1],
            "file_type": r[2],
            "file_size": r[3],
            "file_hash": r[4],
            "uploaded_by": r[5],
            "status": r[6],
            "file_url": f"/api/ai/documents/{r[0]}/download",
            "error_message": r[8],
            "created_at": r[9].isoformat() if r[9] else None,
            "updated_at": r[10].isoformat() if r[10] else None,
            "chunk_count": r[11],
            "allowed_departments": r[12] if r[12] else ["ALL"]
        }
    finally:
        cursor.close()
        conn.close()


@app.get("/api/v1/documents/{document_id}/download")
async def download_document(
    document_id: str,
    user_dept: Optional[str] = Query(None, description="Employee department for PBAC authorization"),
    x_internal_secret: Optional[str] = Header(None)
):
    """
    Internal secure download API called ONLY by Spring Boot Gateway.
    Verifies internal secret and enforces PBAC before returning physical file.
    Tries S3 first, falls back to local storage.
    """
    await verify_internal_secret(x_internal_secret)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT file_path, file_name, file_type, allowed_departments, s3_object_key, s3_bucket FROM knowledge_documents WHERE id = %s;",
            (document_id,)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu!")

        file_path, file_name, file_type, allowed_departments, s3_object_key, s3_bucket = row[0], row[1], row[2], row[3] or ["ALL"], row[4], row[5]

        # Kiểm tra PBAC nếu có user_dept truyền vào
        check_department_access(user_dept, allowed_departments)

        # Try S3 first if available
        if s3_object_key and s3_bucket and s3_storage.is_s3_enabled():
            tmp_path = None
            try:
                import tempfile
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as tmp:
                    tmp_path = tmp.name
                if s3_storage.download_file(s3_object_key, Path(tmp_path)):
                    return FileResponse(
                        path=tmp_path,
                        filename=file_name,
                        media_type="application/octet-stream",
                        background=BackgroundTask(os.unlink, tmp_path),
                    )
                os.unlink(tmp_path)
            except Exception as e:
                if tmp_path and os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                logger.warning(f"S3 download failed, falling back to local: {e}")

        # Fallback to local file
        if not file_path or not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File vật lý không tồn tại trên hệ thống!")

        return FileResponse(
            path=file_path,
            filename=file_name,
            media_type="application/octet-stream"
        )
    finally:
        cursor.close()
        conn.close()


@app.get("/api/v1/documents/{document_id}/presigned-url")
async def get_document_presigned_url(
    document_id: str,
    expiration: int = Query(3600, description="URL expiration in seconds (default 1 hour, max 7 days)"),
    user_dept: Optional[str] = Query(None, description="Employee department for PBAC authorization"),
    x_internal_secret: Optional[str] = Header(None)
):
    """
    Generate presigned URL for document (for Google Doc Viewer, embedding, etc.)
    Returns a temporary URL that can be used to access the file directly from S3.
    """
    await verify_internal_secret(x_internal_secret)
    
    # Cap expiration at 7 days
    if expiration > 604800:
        expiration = 604800
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT file_name, file_type, allowed_departments, s3_object_key, s3_bucket FROM knowledge_documents WHERE id = %s;",
            (document_id,)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu!")

        file_name, file_type, allowed_departments, s3_object_key, s3_bucket = row[0], row[1], row[2] or ["ALL"], row[3], row[4]

        check_department_access(user_dept, allowed_departments)

        if not s3_object_key or not s3_bucket or not s3_storage.is_s3_enabled():
            raise HTTPException(status_code=400, detail="Presigned URL only available for S3-stored documents")

        presigned_url = s3_storage.generate_presigned_url(s3_object_key, expiration)
        if not presigned_url:
            raise HTTPException(status_code=500, detail="Failed to generate presigned URL")

        return {
            "presigned_url": presigned_url,
            "file_name": file_name,
            "file_type": file_type,
            "expires_in": expiration,
            "google_doc_viewer_url": f"https://docs.google.com/viewer?url={urllib.parse.quote(presigned_url)}&embedded=true"
        }
    finally:
        cursor.close()
        conn.close()


@app.get("/api/v1/documents/{document_id}/chunks", dependencies=[Security(verify_internal_secret)])
async def get_document_chunks(document_id: str):
    """Audit API: View all chunks, summaries, tables, and hypothetical questions for a document."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT 
                id, chunk_index, chunk_type, breadcrumb, content, page_number,
                summary, keywords, hypothetical_questions, allowed_jobs, allowed_departments
            FROM document_chunks
            WHERE document_id = %s
            ORDER BY chunk_index ASC;
            """,
            (document_id,)
        )
        rows = cursor.fetchall()
        chunks = []
        for r in rows:
            chunks.append({
                "id": str(r[0]),
                "chunk_index": r[1],
                "chunk_type": r[2],
                "breadcrumb": r[3],
                "content": r[4],
                "page_number": r[5],
                "summary": r[6],
                "keywords": r[7],
                "hypothetical_questions": r[8],
                "allowed_jobs": r[9],
                "allowed_roles": r[9],
                "allowed_departments": r[10]
            })

        return {
            "document_id": document_id,
            "total_chunks": len(chunks),
            "chunks": chunks
        }
    finally:
        cursor.close()
        conn.close()


@app.delete("/api/v1/documents/{document_id}", dependencies=[Security(verify_internal_secret)])
async def delete_document(document_id: str):
    """
    Deletes document record.
    PostgreSQL CASCADE automatically deletes all associated document_chunks and vectors!
    Also removes the physical file stored on disk and S3 object.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT file_path, file_name, s3_object_key, s3_bucket FROM knowledge_documents WHERE id = %s;", (document_id,))
        doc = cursor.fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu để xóa!")

        file_path, file_name, s3_object_key, s3_bucket = doc[0], doc[1], doc[2], doc[3]

        # Delete from DB (CASCADE cleans up chunks)
        cursor.execute("DELETE FROM knowledge_documents WHERE id = %s;", (document_id,))
        conn.commit()

        # Delete physical file on disk
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as err:
                print(f"[Warning] Could not remove physical file {file_path}: {err}")

        # Delete S3 object if exists
        if s3_object_key and s3_bucket and s3_storage.is_s3_enabled():
            try:
                s3_storage.delete_file(s3_object_key)
                print(f"[Info] Deleted S3 object: {s3_bucket}/{s3_object_key}")
            except Exception as err:
                print(f"[Warning] Could not remove S3 object {s3_object_key}: {err}")

        return {
            "status": "success",
            "message": f"Đã xóa vĩnh viễn tài liệu '{file_name}' và toàn bộ các vector liên quan khỏi CSDL!"
        }
    finally:
        cursor.close()
        conn.close()


# ==========================================
# 3. CHATBOT REASONING & CONVERSATIONAL MEMORY API
# ==========================================
class ChatQueryRequest(BaseModel):
    question: str = Field(..., description="Câu hỏi của nhân viên")
    conversation_id: Optional[str] = Field(None, description="ID cuộc trò chuyện (nếu có để tiếp tục ngữ cảnh)")
    user_id: Optional[str] = Field("ANONYMOUS", description="ID của nhân viên")
    user_jobs: Optional[List[str]] = Field(default_factory=lambda: ["ALL"], description="Danh sách chức danh của nhân viên (Job Titles)")
    user_roles: Optional[List[str]] = Field(None, description="Tương thích ngược với user_jobs")
    department: Optional[str] = Field(default="ALL")
    top_k: int = Field(default=3, ge=1, le=10)


@app.post("/api/v1/chat/query", dependencies=[Security(verify_internal_secret)])
async def chat_query(request: ChatQueryRequest, background_tasks: BackgroundTasks):
    """
    API Hỏi - Đáp Chatbot AI RAG (Chế độ Phản hồi một lần - Non-streaming):
    
    Quy trình xử lý:
    1. Xác thực bảo mật: Kiểm tra header X-Internal-Secret từ Spring Boot Gateway.
    2. Phòng thủ Prompt Injection: Quét Regex phát hiện và chặn đứng câu lệnh can thiệp trái phép. 
    3. Nạp bộ nhớ hội thoại: Lấy ngữ cảnh dài hạn (context_summary) và 6 tin nhắn gần nhất từ PostgreSQL.
    4. Tái tạo câu hỏi (Kỹ thuật 1 - Query Condensation): LLM viết lại câu hỏi phụ thuộc thành câu hỏi độc lập.
    5. Hybrid Search: Tìm kiếm kết hợp Vector (Gemini 768d) và Full-Text Search (tsvector tiếng Việt).
    6. Sinh câu trả lời (Kỹ thuật 2): Đóng gói câu hỏi trong thẻ XML <user_question> và yêu cầu LLM suy luận.
    7. Lưu vết: Lưu cả câu hỏi của người dùng và câu trả lời của AI vào bảng chat_messages.
    8. Tác vụ ngầm (BackgroundTasks): Tự động sinh tiêu đề thông minh ở câu hỏi đầu tiên và nén tóm tắt ngữ cảnh khi vượt mốc 12 tin nhắn.
    """
    try:
        # Chuẩn hóa chức danh và phòng ban của nhân viên phục vụ phân quyền dữ liệu (PBAC)
        jobs = request.user_jobs if (request.user_jobs and request.user_jobs != ["ALL"]) else (request.user_roles or request.user_jobs or ["ALL"])

        # DEPT FALLBACK: ưu tiên request.department, fallback lookup HRM DB nếu "ALL" hoặc rỗng
        dept = normalize_department(request.department)
        if dept and dept != "ALL":
            depts = [dept]
        else:
            fallback_dept = get_hrm_user_department(request.user_id or "ANONYMOUS")
            depts = [fallback_dept] if fallback_dept else ["ALL"]

        result = chat_service.answer_query(
            question=request.question,
            conversation_id=request.conversation_id,
            user_id=request.user_id or "ANONYMOUS",
            jobs=jobs,
            departments=depts,
            top_k=request.top_k,
            background_tasks=background_tasks
        )
        return result
    except Exception as e:
        print(f"[chat_query] Error: {e}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý câu hỏi: {str(e)}")


@app.post("/api/v1/chat/stream", dependencies=[Security(verify_internal_secret)])
async def chat_stream(request: ChatQueryRequest, background_tasks: BackgroundTasks):
    """
    API Hỏi - Đáp Chatbot AI RAG (Chế độ Truyền luồng thời gian thực - Server-Sent Events / SSE):
    
    Định dạng các gói tin sự kiện (SSE Events) bắn về phía client:
      1. Event 'start':
         data: {"type": "start", "conversation_id": "<uuid>", "title": "<tiêu đề tạm>"}
         -> Giúp giao diện khởi tạo khung chat ngay lập tức (First-Token Latency < 0.5s).
         
      2. Event 'token':
         data: {"type": "token", "content": "..."}
         -> Chứa từng từ/âm tiết do LLM Ollama 120B sinh ra theo thời gian thực.
         
      3. Event 'citations':
         data: {"type": "citations", "citations": [...], "confidence": "HIGH|MEDIUM|LOW", "rewritten_query": "..."}
         -> Chứa danh sách các điều khoản, trang và tài liệu tham khảo kèm độ tin cậy.
         
      4. Event 'done':
         data: {"type": "done"}
         -> Thông báo kết thúc luồng truyền dữ liệu thành công.
         
    * Ghi chú: Sau khi stream kết thúc, toàn bộ nội dung câu trả lời và trích dẫn được tự động lưu vào PostgreSQL.
    """
    try:
        # Chuẩn hóa chức danh và phòng ban của nhân viên phục vụ phân quyền dữ liệu (PBAC)
        jobs = request.user_jobs if (request.user_jobs and request.user_jobs != ["ALL"]) else (request.user_roles or request.user_jobs or ["ALL"])

        # DEPT FALLBACK: ưu tiên request.department, fallback lookup HRM DB nếu "ALL" hoặc rỗng
        dept = normalize_department(request.department)
        if dept and dept != "ALL":
            depts = [dept]
        else:
            fallback_dept = get_hrm_user_department(request.user_id or "ANONYMOUS")
            depts = [fallback_dept] if fallback_dept else ["ALL"]

        generator = chat_service.answer_query_stream(
            question=request.question,
            conversation_id=request.conversation_id,
            user_id=request.user_id or "ANONYMOUS",
            jobs=jobs,
            departments=depts,
            top_k=request.top_k,
            background_tasks=background_tasks
        )
        return StreamingResponse(generator, media_type="text/event-stream")
    except Exception as e:
        print(f"[chat_stream] Error: {e}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý streaming: {str(e)}")


@app.get("/api/v1/chat/conversations", dependencies=[Security(verify_internal_secret)])
async def list_conversations(user_id: str = Query(..., description="ID nhân viên")):
    """Lấy danh sách các cuộc trò chuyện của 1 nhân viên."""
    try:
        conversations = chat_service.list_conversations(user_id=user_id)
        return {"user_id": user_id, "conversations": conversations}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi lấy danh sách hội thoại: {str(e)}")


@app.get("/api/v1/chat/conversations/{conversation_id}", dependencies=[Security(verify_internal_secret)])
async def get_conversation_detail(conversation_id: str, user_id: Optional[str] = Query(None)):
    """Lấy chi tiết toàn bộ tin nhắn trong 1 cuộc trò chuyện."""
    try:
        conv = chat_service.get_conversation_detail(conversation_id=conversation_id, user_id=user_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện!")
        return conv
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi lấy chi tiết hội thoại: {str(e)}")


@app.delete("/api/v1/chat/conversations/{conversation_id}", dependencies=[Security(verify_internal_secret)])
async def delete_conversation(conversation_id: str, user_id: Optional[str] = Query(None)):
    """Xóa 1 cuộc trò chuyện."""
    try:
        deleted = chat_service.delete_conversation(conversation_id=conversation_id, user_id=user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện để xóa!")
        return {"status": "success", "message": "Đã xóa cuộc trò chuyện thành công!"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xóa hội thoại: {str(e)}")


class UpdateConversationTitleRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=150, description="Tiêu đề mới cho cuộc trò chuyện")
    user_id: Optional[str] = Field(None, description="ID nhân viên (để bảo mật)")


@app.put("/api/v1/chat/conversations/{conversation_id}", dependencies=[Security(verify_internal_secret)])
async def update_conversation_title(conversation_id: str, request: UpdateConversationTitleRequest):
    """Đổi tên cuộc hội thoại thủ công."""
    try:
        updated = chat_service.update_conversation_title(
            conversation_id=conversation_id,
            new_title=request.title,
            user_id=request.user_id
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện để đổi tên!")
        return {
            "status": "success",
            "conversation_id": conversation_id,
            "title": request.title,
            "message": "Đổi tên cuộc hội thoại thành công!"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi đổi tên hội thoại: {str(e)}")


@app.post("/api/v1/chat/conversations/{conversation_id}/generate-title", dependencies=[Security(verify_internal_secret)])
async def regenerate_conversation_title(conversation_id: str, user_id: Optional[str] = Query(None)):
    """Kích hoạt AI tự động sinh lại tiêu đề 3-5 từ cho cuộc trò chuyện dựa vào câu hỏi đầu tiên."""
    try:
        new_title = chat_service.regenerate_conversation_title(conversation_id=conversation_id, user_id=user_id)
        if not new_title:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc hội thoại hoặc chưa có tin nhắn nào từ nhân viên!")
        return {
            "status": "success",
            "conversation_id": conversation_id,
            "title": new_title,
            "message": "AI đã tạo tiêu đề thông minh thành công!"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi sinh lại tiêu đề: {str(e)}")


class PinConversationRequest(BaseModel):
    is_pinned: Optional[bool] = Field(None, description="Trạng thái ghim (True/False hoặc None để đảo ngược)")
    user_id: Optional[str] = Field(None, description="ID nhân viên")


@app.put("/api/v1/chat/conversations/{conversation_id}/pin", dependencies=[Security(verify_internal_secret)])
async def pin_conversation(conversation_id: str, request: Optional[PinConversationRequest] = None, user_id: Optional[str] = Query(None)):
    """Ghim hoặc bỏ ghim 1 cuộc trò chuyện."""
    try:
        eff_user_id = (request.user_id if request else None) or user_id
        eff_is_pinned = request.is_pinned if request else None
        new_pinned = chat_service.toggle_pin_conversation(
            conversation_id=conversation_id,
            user_id=eff_user_id,
            is_pinned=eff_is_pinned
        )
        if new_pinned is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện để ghim/bỏ ghim!")
        return {
            "status": "success",
            "conversation_id": conversation_id,
            "is_pinned": new_pinned,
            "message": "Đã ghim cuộc trò chuyện lên đầu danh sách!" if new_pinned else "Đã bỏ ghim cuộc trò chuyện!"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi ghim hội thoại: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

