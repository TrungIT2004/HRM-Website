# HRM – Human Resource Management System

[![CI - Build & Test](https://github.com/TrungIT2004/HRM-Website/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/TrungIT2004/HRM-Website/actions/workflows/ci.yml)

**English** | [Tiếng Việt](#tiếng-việt)

---

## English

### Overview

HRM is a full-stack enterprise Human Resource Management platform covering the complete employee lifecycle: organization management, biometric attendance, leave and overtime, payroll, assets, IT helpdesk, KPI reviews, resignations, internal notifications, and an AI assistant for company policies and self-service HR queries.

The system is built as a multi-service architecture (Next.js + Spring Boot + FastAPI + Python face-recognition kiosk) backed by PostgreSQL 17 with pgvector, Redis 7, and S3-compatible object storage (RustFS / Cloudflare R2), and is deployed on AWS using a public/private VPC split.

### Why this project stands out

- **End-to-end product ownership** – database modeling, REST/SSE APIs, responsive web UI, AI microservice, computer-vision kiosk, Docker images, CI, and AWS deployment are all in one repository.
- **Production-minded AI** – RAG pipeline with hybrid Vietnamese search, cross-encoder reranking, semantic cache, document-level PBAC, and a Text-to-SQL branch restricted to the authenticated user's own data, with prompt-injection checks, relevance gating, and citation verification.
- **Real biometric attendance** – YuNet face detection, 512-d ArcFace embeddings, anti-spoofing ONNX model, multi-frame aggregation, audio feedback, and attendance photo evidence stored in S3-compatible storage.
- **Security and access control** – short-lived JWT access tokens with refresh cookie rotation, server-side session tracking with Redis blacklist, dynamic role derivation from department/job, granular permission grants, BCrypt hashing, and internal-secret protection between services.
- **Verified quality** – JUnit/Mockito backend tests running against real PostgreSQL + Redis services in GitHub Actions, Vitest frontend tests, AI unit tests, ESLint + production build checks, and face-recognition benchmark scripts.
- **Deployable architecture** – Dockerfiles per service, local full-stack Compose, separate backend/web Compose stacks for AWS EC2, Nginx reverse proxy with TLS and S3 proxying, n8n backup workflows, and architecture documentation.

### Architecture

```text
Next.js 16 (HRM Website) ──REST / WebSocket / SSE──> Spring Boot 4 API ──> PostgreSQL 17 + pgvector (hrm)
                                                           │                 Redis 7 (sessions, cache, limits)
                                                           │                 RustFS / R2 (attendance photos, documents,
                                                           │                         forms, avatars)
Check Attendance (Python) ──REST (camera endpoints)───────> Spring Boot API
        │
        └── reads/writes users.face_embedding (512-d ArcFace) directly in PostgreSQL

Spring Boot API ──REST / SSE (X-Internal-Secret)──> FastAPI AI Service
                                                          ├── Ingestion: PDF/DOCX/XLSX → chunk → enrich → embed
                                                          ├── RAG: semantic cache + hybrid search + rerank + LLM
                                                          └── Text-to-SQL (read-only HRM DB) + colleague directory
                                                                        │
                                                                        └──> PostgreSQL (hrm_ai, VECTOR(768))
```

| Component | Directory | Role |
|---|---|---|
| Backend API | `backend/` | Spring Boot 4.0.6 (Java 21) – business logic, auth, authorization, WebSocket notifications, AI gateway |
| Frontend | `HRM Website/` | Next.js 16.5 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| AI Service | `ai-service/` | FastAPI RAG pipeline: parse → chunk → embed → retrieve → rerank → LLM, plus Text-to-SQL |
| Check Attendance | `Check Attendance/` | Kiosk face-recognition clock-in/out (OpenCV, ONNX Runtime, pygame audio) |
| Infrastructure | `deploy/`, `init-db/`, `Nginx/`, `backups/`, `RustFS/` | Compose stacks, DB init/backup scripts, reverse proxy, n8n workflows |

### Tech Stack

| Service | Key technologies |
|---|---|
| **Backend** | Java 21, Spring Boot 4.0.6, Spring Security, Spring Data JPA/Hibernate, JJWT 0.11.5, Spring WebSocket (STOMP), Spring Mail, Apache POI (Excel), Thumbnailator + WebP, AWS SDK S3, Springdoc OpenAPI (Swagger UI), Bean Validation |
| **Frontend** | Next.js 16.5.0 (App Router), React 19.2.8, TypeScript 5, Tailwind CSS 4, Lucide React, SockJS/STOMP client, date-fns, Vitest + Testing Library |
| **AI Service** | Python 3.11+, FastAPI, Pydantic 2, psycopg2 + pgvector, `google/embeddinggemma-300m` (768-d local embeddings), Hybrid Dense + Vietnamese full-text search (tsvector/GIN), Cross-Encoder reranker (`AITeamVN/Vietnamese_Reranker`), Gemini / NVIDIA NIM / OpenAI / Ollama providers, PyMuPDF / python-docx / openpyxl |
| **Check Attendance** | Python 3.11+, OpenCV, ONNX Runtime, YuNet face detector, ArcFace `w600k_r50` (512-d, cosine distance), `anti_spoof.onnx` liveness model, psycopg2, pygame, requests |
| **Data & Infra** | PostgreSQL 17 + pgvector + pg_trgm, Redis 7, RustFS (S3-compatible) / Cloudflare R2, Nginx, Docker Compose, n8n, GitHub Actions |

### Core Features

| Domain | Capabilities |
|---|---|
| **Organization & employees** | Employee profiles, contracts, salary records, bank accounts, departments, jobs, organization structure, employee detail pages |
| **Attendance & work shifts** | Manual or face-recognition clock-in/out, work shifts and schedules, late/early calculation, daily and monthly timesheets, manager/HR views, daily cron jobs (01:00 generate, 23:59 close), attendance photos viewable from the web |
| **Leave & overtime** | Leave requests with multi-level approval and annual leave deduction; overtime registration, approval, holiday calendar, actual OT calculation, photo evidence |
| **Payroll** | Monthly payroll generated from timesheets, 10.5% employee insurance deduction, 11M personal tax allowance, progressive PIT calculation, staff/company views, Excel export |
| **Assets** | Asset catalog, categories, assignment and return, maintenance, inventory logs, asset requests, reminders, storage management, company forms |
| **IT helpdesk** | IT support tickets with create, assign, queues, processing, and completion views |
| **Performance** | KPI / performance reviews by period and department, employee self-review and management views, history |
| **Resignation** | Resignation requests with two-level approval, asset handover, and a scheduler that locks accounts and revokes all sessions when the last working day passes |
| **Onboarding & admin** | Pending-account approval, lock/unlock accounts, password reset, session revocation, granular permission grants, permission management screens |
| **Notifications** | Real-time notifications over WebSocket/STOMP, notification bell, approval workflow events, unread badge |
| **AI assistant (RAG)** | Streamed SSE chat, multi-turn conversational memory and auto-generated titles, conversation history/pinning, citations, document upload/management (PDF, DOCX, XLSX), department/job PBAC, semantic cache, hybrid retrieval + reranking, self-service Text-to-SQL, public colleague directory lookup, prompt-injection and input-safety guards |
| **Dashboards & reporting** | Role-aware dashboards for employees, managers, HR, and executives; management overview/summary pages |
| **Backup & monitoring** | n8n workflows for PostgreSQL backup, restore, and container health monitoring |

### Security & Engineering Highlights

- **Authentication flow** – 15-minute JWT access tokens, 7-day refresh token in an HttpOnly cookie, server-side `user_sessions`, automatic token refresh on 401, Web Locks to serialize auto-login across browser tabs.
- **Session control** – password changes and admin lock actions revoke sessions in PostgreSQL and add entries to the Redis blacklist; untrusted-device warnings by email.
- **Authorization** – roles are derived dynamically from `department` + `job` (Employee, Manager, HR, HR Head, System Admin, Executive, Accounting) rather than stored on users, complemented by `user_permission_grants` for fine-grained permissions.
- **Service isolation** – FastAPI endpoints require `X-Internal-Secret` from Spring Boot; document downloads go through the backend gateway so PBAC is enforced; only camera kiosk routes are whitelisted from JWT.
- **AI guardrails** – input-injection and semantic safety checks, self-data isolation for SQL queries, a 100-row listing cap (documented in an ADR), document-level PBAC in retrieval, and deterministic citation verification.
- **Biometric pipeline** – YuNet detection, 5-point alignment, normalized 512-d ArcFace embeddings with cosine distance threshold, multi-frame aggregation (min 3/5 valid frames), anti-spoofing for consecutive frames, and server-side photo storage with local fallback.
- **Testing & CI** – `.github/workflows/ci.yml` runs backend tests against PostgreSQL 17 + pgvector and Redis services and builds/lints the Next.js app. Backend includes 12 test classes (services, controllers, AI client, photo endpoints), frontend has 4 Vitest suites, and AI has retrieval, semantic-layer, retry, and storage tests.
- **Documentation** – API reference, AWS architecture/VPC topology, ADR for row listing cap, attendance photo storage spec, chatbot guardrail glossary, and service-specific deployment notes.

### Repository Structure

```text
HRM/
├── backend/                       # Spring Boot API (Java 21)
│   ├── src/main/java/com/minhtrung/hrm/
│   │   ├── admin, ai, asset, attendance, auth, dashboard, documents,
│   │   ├── employees, itticket, leave, notifications, overtime, payroll,
│   │   └── performance, permissions, resignation, configs, filters, services
│   └── src/test/                  # JUnit / Mockito tests
├── HRM Website/                   # Next.js frontend (src/app, src/components, src/services...)
├── ai-service/                    # FastAPI AI service
│   ├── main.py                    # Document, chat, conversation endpoints
│   ├── src/                       # parsers, chunkers, embeddings, retrievers, rerankers, cache, sql, storage
│   ├── sql/                       # AI database migrations (pgvector, tsvector, semantic cache, readonly role)
│   └── tests/                     # AI unit tests
├── Check Attendance/              # Face-recognition kiosk (src/attendance.py, register.py, face_utils.py)
├── deploy/                        # Docker Compose for local stack and AWS EC2 backend/web stacks
├── init-db/                       # Local DB init notes + Postman collections + testing docs
├── Nginx/                         # Reverse proxy configurations (local + AWS)
├── RustFS/                        # S3-compatible storage configuration
├── backups/                       # n8n backup / restore / monitoring workflows
├── docs/                          # API reference, AWS architecture, ADR, specs, prompt audits
├── .github/workflows/ci.yml       # CI: backend tests, frontend build + lint
├── dev.ps1                        # Windows helper to start backend, AI service, frontend
└── GLOSSARY.md, AGENTS.md         # Domain/guardrail glossary and codebase conventions
```

### Quick Start with Docker Compose

Requirements: Docker Desktop / Docker Engine with Compose.

```bash
cp .env.example .env
# Fill in real values (DB password, JWT secrets, AI_SERVICE_SECRET, LLM keys, ...)

docker compose -f deploy/docker-compose.yml --project-directory . up -d --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8080 |
| Swagger UI | http://localhost:8080/swagger-ui/index.html |
| AI Service | http://localhost:8001 (host) → 8000 (container) |
| n8n | http://localhost:5678 |
| RustFS API / Console | http://localhost:9000 / http://localhost:9001 |

Notes:

- `.sql` dumps in `init-db/` are git-ignored. On a fresh volume, Hibernate (`ddl-auto=update`) creates the `hrm` schema from an empty database; for sample data, place a dump in `init-db/` before the first start (see `init-db/README.md`).
- AI service uses a separate `hrm_ai` database. Create it with `vector` and `pg_trgm` extensions, then run the scripts in `ai-service/sql/` (`init_db.sql`, `create_semantic_cache.sql`, `add_tsv_column.sql`, `add_s3_columns.sql`, `create_verified_sql.sql`, `readonly_role.sql`).
- The AI embedding model `google/embeddinggemma-300m` is gated on Hugging Face; building the AI image requires `--secret id=hf_token,src=.hf_token` as configured in `ai-service/Dockerfile`.
- Never commit `.env`, `application.properties`, SQL dumps, or `uploads/`.

### Run Services Individually (Development)

#### 1. Backend (Spring Boot)

Requirements: JDK 21, Maven 3.9+ (wrapper included), PostgreSQL 17 with pgvector, Redis 7.

```bash
cd backend
cp src/main/resources/application.properties.example src/main/resources/application.properties
# Edit datasource, Redis, JWT secrets, mail, AI service URL/secret

./mvnw spring-boot:run        # http://localhost:8080
./mvnw test                   # JUnit / Mockito tests
./mvnw clean package -DskipTests
```

#### 2. Frontend (Next.js)

Requirements: Node.js 20+.

```bash
cd "HRM Website"
npm install
```

Create `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8080
INTERNAL_BACKEND_URL=http://localhost:8080
```

```bash
npm run dev          # http://localhost:3000
npm run build        # production build
npm run lint         # ESLint
npm run test         # Vitest
```

#### 3. AI Service (FastAPI)

Requirements: Python 3.11+, PostgreSQL with `vector` extension.

```bash
cd ai-service
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # DATABASE_URL, HRM_DATABASE_URL, INTERNAL_API_SECRET, LLM_PROVIDER, ...
uvicorn main:app --reload --port 8000
pytest
```

#### 4. Check Attendance (Face Kiosk)

```bash
cd "Check Attendance"
pip install -r requirements.txt
# Configure .env: DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD (DB_SSLMODE=require by default),
# BACKEND_BASE_URL (e.g. http://localhost:8080), ANTI_SPOOF_ENABLED, RECOGNITION settings...
python src/register.py            # register face → users.face_embedding
python src/attendance.py          # open webcam kiosk (regular / overtime modes)
```

The kiosk calls `PUT /api/attendances/{userId}` and `PUT /api/overtime/{userId}` and uploads photos via `POST /api/attendances/{userId}/photo` / `POST /api/overtime/{userId}/photo`; these camera endpoints bypass JWT for autonomous operation.

### Environment Variables (Key Ones)

| File | Important variables |
|---|---|
| `.env` (Docker Compose) | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `AI_SERVICE_SECRET`, `LLM_PROVIDER`, `GEMINI_API_KEY_*`, `NVIDIA_*`, `OLLAMA_*`, `RUSTFS_ACCESS_KEY`, `RUSTFS_SECRET_KEY`, `R2_BUCKET_*`, `APP_PUBLIC_DOMAIN` |
| `backend/src/main/resources/application.properties` | `spring.datasource.*`, `spring.data.redis.*`, `jwt.secret.access`, `jwt.secret.refresh`, `ai.service.base-url`, `ai.service.internal-secret`, `file.upload-dir`, `cors.allowed-origins`, `cookie.secure`, `cookie.same-site` |
| `ai-service/.env` | `DATABASE_URL` (`hrm_ai`), `HRM_DATABASE_URL` (read-only `hrm`), `INTERNAL_API_SECRET`, `LLM_PROVIDER`, `LOCAL_EMBEDDING_MODEL`, `USE_RERANKER`, `RERANKER_MODEL` |
| `Check Attendance/.env` | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`, `BACKEND_BASE_URL`, `ANTI_SPOOF_ENABLED`, `ANTI_SPOOF_THRESHOLD`, `NUM_FRAMES_AGGREGATE`, `MIN_VALID_FRAMES` |
| `HRM Website/.env.local` | `NEXT_PUBLIC_API_URL`, `INTERNAL_BACKEND_URL` |

See `.env.example`, `backend/src/main/resources/application.properties.example`, and `ai-service/.env.example` for full templates.

### Dynamic Role Mapping

Roles are derived from `department` and `job` rather than stored in the user table:

| Role | Condition |
|---|---|
| Employee | Any authenticated user |
| Manager | `job` starts with `Department Head` |
| HR | `department = Human Resources` |
| HR Head | `job` contains `Head`, `Chief`, or `Manager` within HR |
| System Admin | `department = Information Technology` + `job` contains `System Administrator` / `Admin` |
| Executive | `department = Executive Leadership` |
| Accounting | Finance / accounting department or job |

Additional per-user permissions can be granted through `user_permission_grants`.

### Documentation

| Document | Link |
|---|---|
| API reference | [docs/api-reference.md](./docs/api-reference.md) |
| AWS architecture & VPC | [docs/aws-architecture.md](./docs/aws-architecture.md) |
| ADR – DB row listing cap | [docs/adr/0001-db-row-listing-cap.md](./docs/adr/0001-db-row-listing-cap.md) |
| Spec – attendance photo storage | [docs/specs/attendance-photo-storage.md](./docs/specs/attendance-photo-storage.md) |
| Chatbot prompt audits | [docs/chatbot-prompts-audit.md](./docs/chatbot-prompts-audit.md), [docs/chatbot-prompts-baseline.md](./docs/chatbot-prompts-baseline.md) |
| AI guardrail glossary | [GLOSSARY.md](./GLOSSARY.md) |
| Backend config template | [application.properties.example](./backend/src/main/resources/application.properties.example) |
| AI config template | [ai-service/.env.example](./ai-service/.env.example) |
| Postman collections | [init-db/Postman Collections](./init-db/Postman%20Collections) |
| Codebase conventions & context | [AGENTS.md](./AGENTS.md) |

### Operational Notes

- Camera endpoints (`PUT /api/attendances/{userId}`, `PUT /api/overtime/{userId}`, and their `/photo` upload endpoints) bypass JWT; expose only on a trusted internal network.
- `spring.jpa.hibernate.ddl-auto=update` is suitable for development/demo; production should use explicit migrations.
- Production AWS deployment uses `deploy/docker-compose.backend.yml` (Spring Boot + FastAPI on backend EC2) and `deploy/docker-compose.web.yml` (Next.js on web EC2), with an Nginx public EC2 terminating TLS and proxying `/s3/` public object URLs.
- Logs go to console and `logs/myapp.log`; package `com.minhtrung.hrm` runs at DEBUG in the sample config.
- Ứng dụng dùng múi giờ `Asia/Ho_Chi_Minh` trong các Docker Compose stack.

---

## Tiếng Việt

### Giới thiệu

HRM là hệ thống quản trị nhân sự toàn diện cho doanh nghiệp, bao phủ toàn bộ vòng đời nhân viên: quản lý tổ chức, chấm công sinh trắc học, nghỉ phép và tăng ca, tính lương, tài sản, IT helpdesk, đánh giá KPI, thôi việc, thông báo nội bộ và trợ lý AI tra cứu quy chế / dữ liệu cá nhân của chính người dùng.

Dự án được xây dựng theo kiến trúc đa dịch vụ (Next.js + Spring Boot + FastAPI + kiosk nhận diện khuôn mặt bằng Python), lưu trữ trên PostgreSQL 17 kèm pgvector, Redis 7 và object storage tương thích S3 (RustFS / Cloudflare R2), triển khai trên AWS với VPC tách public/private subnet.

### Điểm nổi bật của dự án

- **Sở hữu sản phẩm đầu-cuối** – thiết kế database, REST/SSE API, giao diện web responsive, AI microservice, kiosk thị giác máy tính, Docker image, CI và hạ tầng AWS đều nằm trong cùng một repository.
- **AI theo hướng production** – pipeline RAG với tìm kiếm hybrid tiếng Việt, cross-encoder reranking, semantic cache, phân quyền tài liệu theo phòng ban/chức danh (PBAC); nhánh Text-to-SQL chỉ truy vấn dữ liệu của chính người dùng, kèm kiểm tra prompt injection, lọc độ liên quan và xác minh trích dẫn.
- **Chấm công sinh trắc học thực tế** – phát hiện khuôn mặt bằng YuNet, embedding ArcFace 512 chiều, model chống giả mạo (anti-spoofing) ONNX, tổng hợp đa frame, phản hồi bằng âm thanh và lưu ảnh chấm công vào S3 tương thích.
- **Bảo mật và phân quyền** – JWT access token ngắn hạn kèm refresh cookie xoay vòng, quản lý session trên server với Redis blacklist, phân vai trò động theo phòng ban/chức danh, cấp quyền bổ sung chi tiết, băm mật khẩu BCrypt và secret nội bộ giữa các dịch vụ.
- **Chất lượng được kiểm chứng** – test backend JUnit/Mockito chạy với PostgreSQL + Redis thật trên GitHub Actions, test frontend bằng Vitest, test đơn vị cho AI, kiểm tra ESLint + build production, và có bộ script benchmark nhận diện khuôn mặt.
- **Kiến trúc có thể triển khai thật** – Dockerfile cho từng service, Compose full-stack cho local, Compose riêng cho backend/web trên AWS EC2, Nginx reverse proxy kèm TLS và proxy S3, workflow backup bằng n8n, tài liệu kiến trúc đầy đủ.

### Kiến trúc

```text
Next.js 16 (HRM Website) ──REST / WebSocket / SSE──> Spring Boot 4 API ──> PostgreSQL 17 + pgvector (hrm)
                                                           │                 Redis 7 (session, cache, rate limit)
                                                           │                 RustFS / R2 (ảnh chấm công, tài liệu,
                                                           │                         biểu mẫu, ảnh đại diện)
Check Attendance (Python) ──REST (camera endpoints)───────> Spring Boot API
        │
        └── đọc/ghi users.face_embedding (ArcFace 512 chiều) trực tiếp trong PostgreSQL

Spring Boot API ──REST / SSE (X-Internal-Secret)──> FastAPI AI Service
                                                          ├── Ingestion: PDF/DOCX/XLSX → chunk → enrich → embed
                                                          ├── RAG: semantic cache + hybrid search + rerank + LLM
                                                          └── Text-to-SQL (DB HRM read-only) + danh bạ nội bộ
                                                                        │
                                                                        └──> PostgreSQL (hrm_ai, VECTOR(768))
```

| Thành phần | Thư mục | Vai trò |
|---|---|---|
| Backend API | `backend/` | Spring Boot 4.0.6 (Java 21) – nghiệp vụ, xác thực, phân quyền, thông báo WebSocket, gateway cho AI |
| Frontend | `HRM Website/` | Next.js 16.5 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| AI Service | `ai-service/` | FastAPI RAG: parse → chunk → embed → retrieve → rerank → LLM, kèm Text-to-SQL |
| Check Attendance | `Check Attendance/` | Kiosk chấm công khuôn mặt (OpenCV, ONNX Runtime, âm thanh pygame) |
| Hạ tầng | `deploy/`, `init-db/`, `Nginx/`, `backups/`, `RustFS/` | Compose stack, khởi tạo/backup DB, reverse proxy, workflow n8n |

### Công nghệ sử dụng

| Dịch vụ | Công nghệ chính |
|---|---|
| **Backend** | Java 21, Spring Boot 4.0.6, Spring Security, Spring Data JPA/Hibernate, JJWT 0.11.5, Spring WebSocket (STOMP), Spring Mail, Apache POI (Excel), Thumbnailator + WebP, AWS SDK S3, Springdoc OpenAPI (Swagger UI), Bean Validation |
| **Frontend** | Next.js 16.5.0 (App Router), React 19.2.8, TypeScript 5, Tailwind CSS 4, Lucide React, SockJS/STOMP client, date-fns, Vitest + Testing Library |
| **AI Service** | Python 3.11+, FastAPI, Pydantic 2, psycopg2 + pgvector, embedding local `google/embeddinggemma-300m` (768 chiều), Hybrid Dense + full-text tiếng Việt (tsvector/GIN), Cross-Encoder reranker (`AITeamVN/Vietnamese_Reranker`), nhà cung cấp LLM Gemini / NVIDIA NIM / OpenAI / Ollama, PyMuPDF / python-docx / openpyxl |
| **Check Attendance** | Python 3.11+, OpenCV, ONNX Runtime, YuNet, ArcFace `w600k_r50` (512 chiều, cosine distance), model anti-spoof `anti_spoof.onnx`, psycopg2, pygame, requests |
| **Dữ liệu & Hạ tầng** | PostgreSQL 17 + pgvector + pg_trgm, Redis 7, RustFS (tương thích S3) / Cloudflare R2, Nginx, Docker Compose, n8n, GitHub Actions |

### Tính năng chính

| Nghiệp vụ | Chức năng |
|---|---|
| **Tổ chức & nhân viên** | Hồ sơ nhân viên, hợp đồng, bảng lương, tài khoản ngân hàng, phòng ban, chức vụ, sơ đồ tổ chức, trang chi tiết nhân viên |
| **Chấm công & ca làm** | Chấm công thủ công hoặc khuôn mặt, ca làm và lịch ca, tính đi muộn/về sớm, bảng công ngày/tháng, góc nhìn quản lý/HR, cron job hằng ngày (01:00 khởi tạo, 23:59 chốt công), xem ảnh chấm công trên web |
| **Nghỉ phép & tăng ca** | Đơn nghỉ phép duyệt nhiều cấp, trừ phép năm; đăng ký tăng ca, phê duyệt, quản lý ngày lễ, tính giờ OT thực tế, ảnh minh chứng |
| **Tính lương** | Bảng lương tháng từ bảng công, bảo hiểm người lao động 10.5%, giảm trừ bản thân 11 triệu, tính thuế TNCN lũy tiến, xem theo nhân viên/toàn công ty, xuất Excel |
| **Tài sản** | Danh mục tài sản, loại tài sản, cấp phát/thu hồi, bảo trì, kiểm kê, yêu cầu tài sản, nhắc nhở, quản lý kho, biểu mẫu công ty |
| **IT helpdesk** | Tạo và xử lý ticket hỗ trợ với màn hình danh sách, hàng đợi, theo dõi và hoàn tất |
| **Hiệu suất / KPI** | Phiếu đánh giá theo kỳ và phòng ban, nhân viên tự đánh giá, quản lý xem/duyệt, lịch sử đánh giá |
| **Thôi việc** | Đơn thôi việc duyệt 2 cấp, bàn giao tài sản, scheduler tự khóa tài khoản và thu hồi toàn bộ session khi qua ngày làm việc cuối |
| **Onboarding & quản trị** | Duyệt tài khoản chờ, khóa/mở khóa, reset mật khẩu, thu hồi phiên, cấp quyền chi tiết và màn hình quản lý quyền |
| **Thông báo** | Thông báo realtime qua WebSocket/STOMP, chuông thông báo, sự kiện duyệt đơn, badge chưa đọc |
| **Trợ lý AI (RAG)** | Chat streaming SSE, ghi nhớ hội thoại nhiều lượt và tự tạo tiêu đề, lịch sử/ghim hội thoại, trích dẫn, quản lý tài liệu (PDF, DOCX, XLSX), PBAC theo phòng ban/chức danh, semantic cache, hybrid retrieval + rerank, Text-to-SQL dữ liệu của chính mình, tra cứu danh bạ nội bộ, chống prompt injection và kiểm tra an toàn đầu vào |
| **Dashboard & báo cáo** | Dashboard theo vai trò nhân viên, quản lý, HR, ban giám đốc; các màn hình tổng quan/tổng hợp cho quản lý |
| **Backup & giám sát** | Workflow n8n sao lưu PostgreSQL, khôi phục và giám sát tình trạng container |

### Điểm nhấn bảo mật & kỹ thuật

- **Luồng xác thực** – JWT access token 15 phút, refresh token 7 ngày trong cookie HttpOnly, lưu `user_sessions` trên server, tự động refresh khi gặp 401, dùng Web Locks để tuần tự hóa auto-login giữa nhiều tab trình duyệt.
- **Kiểm soát phiên** – đổi mật khẩu hoặc admin khóa tài khoản sẽ thu hồi session trong PostgreSQL và ghi blacklist vào Redis; cảnh báo thiết bị lạ qua email.
- **Phân quyền** – vai trò được suy ra động từ `department` + `job` (Nhân viên, Quản lý, HR, HR Head, System Admin, Executive, Accounting) thay vì lưu cứng trên bảng user, kết hợp bảng `user_permission_grants` để cấp quyền chi tiết.
- **Cô lập dịch vụ** – FastAPI yêu cầu header `X-Internal-Secret` từ Spring Boot; tài liệu chỉ tải qua gateway backend để đảm bảo PBAC; chỉ các route camera của kiosk được miễn JWT.
- **Guardrail AI** – kiểm tra prompt injection và an toàn ngữ nghĩa, cô lập dữ liệu cá nhân trong câu lệnh SQL, giới hạn 100 dòng khi liệt kê (có ADR), lọc tài liệu theo PBAC khi truy xuất, xác minh trích dẫn tự động.
- **Pipeline sinh trắc học** – phát hiện YuNet, căn chỉnh 5 điểm, embedding ArcFace 512 chiều chuẩn hóa với ngưỡng cosine, tổng hợp nhiều frame (tối thiểu 3/5 frame hợp lệ), chống giả mạo nhiều frame liên tiếp, lưu ảnh phía server có fallback local.
- **Kiểm thử & CI** – `.github/workflows/ci.yml` chạy test backend với PostgreSQL 17 + pgvector và Redis, build + lint frontend Next.js. Backend có 12 lớp test (service, controller, AI client, endpoint ảnh), frontend có 4 bộ test Vitest, AI có test retrieval, semantic layer, retry và storage.
- **Tài liệu** – API reference, kiến trúc AWS/VPC, ADR giới hạn liệt kê dòng, spec lưu ảnh chấm công, glossary guardrail chatbot và ghi chú triển khai từng service.

### Cấu trúc repository

```text
HRM/
├── backend/                       # Spring Boot API (Java 21)
│   ├── src/main/java/com/minhtrung/hrm/
│   │   ├── admin, ai, asset, attendance, auth, dashboard, documents,
│   │   ├── employees, itticket, leave, notifications, overtime, payroll,
│   │   └── performance, permissions, resignation, configs, filters, services
│   └── src/test/                  # Test JUnit / Mockito
├── HRM Website/                   # Frontend Next.js (src/app, src/components, src/services...)
├── ai-service/                    # Dịch vụ AI FastAPI
│   ├── main.py                    # Endpoint tài liệu, chat, hội thoại
│   ├── src/                       # parsers, chunkers, embeddings, retrievers, rerankers, cache, sql, storage
│   ├── sql/                       # Migration DB AI (pgvector, tsvector, semantic cache, readonly role)
│   └── tests/                     # Test đơn vị AI
├── Check Attendance/              # Kiosk nhận diện khuôn mặt (src/attendance.py, register.py, face_utils.py)
├── deploy/                        # Docker Compose cho local và stack backend/web trên AWS EC2
├── init-db/                       # Hướng dẫn khởi tạo DB local + Postman collections + tài liệu test
├── Nginx/                         # Cấu hình reverse proxy (local + AWS)
├── RustFS/                        # Cấu hình object storage tương thích S3
├── backups/                       # Workflow n8n backup / restore / monitoring
├── docs/                          # API reference, kiến trúc AWS, ADR, specs, prompt audit
├── .github/workflows/ci.yml       # CI: test backend, build + lint frontend
├── dev.ps1                        # Script Windows khởi động backend, AI service, frontend
└── GLOSSARY.md, AGENTS.md         # Glossary nghiệp vụ/guardrail và quy ước codebase
```

### Chạy nhanh bằng Docker Compose

Yêu cầu: Docker Desktop / Docker Engine có Compose.

```bash
cp .env.example .env
# Điền giá trị thật (mật khẩu DB, JWT secrets, AI_SERVICE_SECRET, khóa LLM, ...)

docker compose -f deploy/docker-compose.yml --project-directory . up -d --build
```

| Dịch vụ | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8080 |
| Swagger UI | http://localhost:8080/swagger-ui/index.html |
| AI Service | http://localhost:8001 (host) → 8000 (container) |
| n8n | http://localhost:5678 |
| RustFS API / Console | http://localhost:9000 / http://localhost:9001 |

Lưu ý:

- Các file `.sql` trong `init-db/` bị git ignore. Trên volume mới, Hibernate (`ddl-auto=update`) sẽ tạo schema `hrm` từ database trống; nếu cần dữ liệu mẫu, đặt dump vào `init-db/` trước lần khởi động đầu tiên (xem `init-db/README.md`).
- AI service dùng database riêng `hrm_ai`. Tạo DB kèm extension `vector`, `pg_trgm`, sau đó chạy các script trong `ai-service/sql/` (`init_db.sql`, `create_semantic_cache.sql`, `add_tsv_column.sql`, `add_s3_columns.sql`, `create_verified_sql.sql`, `readonly_role.sql`).
- Model embedding `google/embeddinggemma-300m` là model gated trên Hugging Face; build image AI cần `--secret id=hf_token,src=.hf_token` như cấu hình trong `ai-service/Dockerfile`.
- Không commit `.env`, `application.properties`, dump SQL hay thư mục `uploads/`.

### Chạy từng service (môi trường dev)

#### 1. Backend (Spring Boot)

Yêu cầu: JDK 21, Maven 3.9+ (đã kèm wrapper), PostgreSQL 17 có pgvector, Redis 7.

```bash
cd backend
cp src/main/resources/application.properties.example src/main/resources/application.properties
# Chỉnh datasource, Redis, JWT secrets, mail, URL/secret AI service

./mvnw spring-boot:run        # http://localhost:8080
./mvnw test                   # Test JUnit / Mockito
./mvnw clean package -DskipTests
```

#### 2. Frontend (Next.js)

Yêu cầu: Node.js 20+.

```bash
cd "HRM Website"
npm install
```

Tạo `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8080
INTERNAL_BACKEND_URL=http://localhost:8080
```

```bash
npm run dev          # http://localhost:3000
npm run build        # build production
npm run lint         # ESLint
npm run test         # Vitest
```

#### 3. AI Service (FastAPI)

Yêu cầu: Python 3.11+, PostgreSQL đã bật extension `vector`.

```bash
cd ai-service
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # DATABASE_URL, HRM_DATABASE_URL, INTERNAL_API_SECRET, LLM_PROVIDER, ...
uvicorn main:app --reload --port 8000
pytest
```

#### 4. Check Attendance (Kiosk khuôn mặt)

```bash
cd "Check Attendance"
pip install -r requirements.txt
# Cấu hình .env: DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD (mặc định DB_SSLMODE=require),
# BACKEND_BASE_URL (vd http://localhost:8080), ANTI_SPOOF_ENABLED, các tham số nhận diện...
python src/register.py            # đăng ký khuôn mặt → users.face_embedding
python src/attendance.py          # mở webcam chấm công (ca thường / tăng ca)
```

Kiosk gọi `PUT /api/attendances/{userId}`, `PUT /api/overtime/{userId}` và upload ảnh qua `POST /api/attendances/{userId}/photo`, `POST /api/overtime/{userId}/photo`; các endpoint camera này bỏ qua JWT để kiosk hoạt động tự động.

### Biến môi trường (chính)

| File | Biến quan trọng |
|---|---|
| `.env` (Docker Compose) | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `AI_SERVICE_SECRET`, `LLM_PROVIDER`, `GEMINI_API_KEY_*`, `NVIDIA_*`, `OLLAMA_*`, `RUSTFS_ACCESS_KEY`, `RUSTFS_SECRET_KEY`, `R2_BUCKET_*`, `APP_PUBLIC_DOMAIN` |
| `backend/src/main/resources/application.properties` | `spring.datasource.*`, `spring.data.redis.*`, `jwt.secret.access`, `jwt.secret.refresh`, `ai.service.base-url`, `ai.service.internal-secret`, `file.upload-dir`, `cors.allowed-origins`, `cookie.secure`, `cookie.same-site` |
| `ai-service/.env` | `DATABASE_URL` (`hrm_ai`), `HRM_DATABASE_URL` (`hrm` read-only), `INTERNAL_API_SECRET`, `LLM_PROVIDER`, `LOCAL_EMBEDDING_MODEL`, `USE_RERANKER`, `RERANKER_MODEL` |
| `Check Attendance/.env` | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`, `BACKEND_BASE_URL`, `ANTI_SPOOF_ENABLED`, `ANTI_SPOOF_THRESHOLD`, `NUM_FRAMES_AGGREGATE`, `MIN_VALID_FRAMES` |
| `HRM Website/.env.local` | `NEXT_PUBLIC_API_URL`, `INTERNAL_BACKEND_URL` |

Xem đầy đủ tại `.env.example`, `backend/src/main/resources/application.properties.example` và `ai-service/.env.example`.

### Phân quyền động

Vai trò được suy ra từ `department` và `job`, không lưu cứng trên bảng user:

| Vai trò | Điều kiện |
|---|---|
| Nhân viên | Mọi user đã đăng nhập |
| Manager | `job` bắt đầu bằng `Department Head` |
| HR | `department = Human Resources` |
| HR Head | `job` chứa `Head`, `Chief` hoặc `Manager` trong khối HR |
| System Admin | `department = Information Technology` + `job` chứa `System Administrator` / `Admin` |
| Executive | `department = Executive Leadership` |
| Accounting | Phòng ban hoặc chức danh thuộc kế toán – tài chính |

Ngoài ra có thể cấp quyền bổ sung theo từng user qua bảng `user_permission_grants`.

### Tài liệu

| Tài liệu | Link |
|---|---|
| API Reference | [docs/api-reference.md](./docs/api-reference.md) |
| Kiến trúc & VPC AWS | [docs/aws-architecture.md](./docs/aws-architecture.md) |
| ADR – giới hạn liệt kê dòng DB | [docs/adr/0001-db-row-listing-cap.md](./docs/adr/0001-db-row-listing-cap.md) |
| Spec – lưu ảnh chấm công | [docs/specs/attendance-photo-storage.md](./docs/specs/attendance-photo-storage.md) |
| Prompt audit chatbot | [docs/chatbot-prompts-audit.md](./docs/chatbot-prompts-audit.md), [docs/chatbot-prompts-baseline.md](./docs/chatbot-prompts-baseline.md) |
| Glossary guardrail AI | [GLOSSARY.md](./GLOSSARY.md) |
| Cấu hình mẫu backend | [application.properties.example](./backend/src/main/resources/application.properties.example) |
| Cấu hình mẫu AI | [ai-service/.env.example](./ai-service/.env.example) |
| Postman collections | [init-db/Postman Collections](./init-db/Postman%20Collections) |
| Quy ước & ngữ cảnh codebase | [AGENTS.md](./AGENTS.md) |

### Lưu ý vận hành

- Endpoint camera (`PUT /api/attendances/{userId}`, `PUT /api/overtime/{userId}` và các endpoint upload `/photo`) bỏ qua JWT; chỉ expose trong mạng nội bộ tin cậy.
- `spring.jpa.hibernate.ddl-auto=update` phù hợp dev/demo; production nên dùng migration rõ ràng.
- Triển khai production trên AWS dùng `deploy/docker-compose.backend.yml` (Spring Boot + FastAPI trên backend EC2) và `deploy/docker-compose.web.yml` (Next.js trên web EC2), với Nginx trên EC2 public kết thúc TLS và proxy `/s3/` cho URL object công khai.
- Log ghi ra console và `logs/myapp.log`; package `com.minhtrung.hrm` ở mức DEBUG trong cấu hình mẫu.
- Ứng dụng dùng múi giờ `Asia/Ho_Chi_Minh` trong các Docker Compose stack.
