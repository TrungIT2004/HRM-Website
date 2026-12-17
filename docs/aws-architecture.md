# AWS Architecture Summary

## Overview
This document summarizes the current AWS infrastructure deployment for the HRM system.

---

## Network Topology

### VPC
- **CIDR**: `172.16.0.0/24`
- **Region**: (specify region if known)

### Subnets

| Subnet | CIDR | Type | Purpose |
|--------|------|------|---------|
| Public Subnet | `172.16.0.0/28` | Public | Nginx Reverse Proxy (1 EC2, Public IP) |
| Private Subnet | `172.16.0.128/28` | Private | Application workloads (3 EC2 + RDS) |

### Subnet IP Allocation

**Public Subnet (172.16.0.0/28)** — 16 IPs (14 usable)
- `172.16.0.1` — VPC Router
- `172.16.0.2` — Reserved (AWS)
- `172.16.0.3` — Reserved (AWS)
- `172.16.0.14` — **Nginx EC2** (Public IP attached: `3.106.94.252`)
- `172.16.0.5-13` — Available

**Private Subnet (172.16.0.128/28)** — 16 IPs (14 usable)
- `172.16.0.129` — VPC Router
- `172.16.0.130` — Reserved (AWS)
- `172.16.0.131` — Reserved (AWS)
- `172.16.0.132` — **Backend Server EC2** (Spring Boot + FastAPI)
- `172.16.0.133` — **RustFS EC2** (S3-compatible object storage, API `:9000`, console `:9001`, không có public IP)
- `172.16.0.136` — **Web Server EC2** (Next.js frontend)
- `172.16.0.139` — **RDS PostgreSQL** (Private IP, always in private subnet `172.16.0.128/28`)
- `172.16.0.140` — **Redis EC2**
- `172.16.0.134-135, 137-138, 141-142` — Available

### Route Tables

| Property | Public Route Table | Private Route Table |
|----------|-------------------|---------------------|
| Route Table ID | `rtb-0ad7a5d2f6bc0f0ee` | `rtb-0e351702ec2ba45b4` |
| Name | `project-rtb-public` | `project-rtb-private1-ap-southeast-2a` |
| Associated Subnet | Public Subnet (`172.16.0.0/28`) | Private Subnet (`172.16.0.128/28`) |

#### Public Route Table — `rtb-0ad7a5d2f6bc0f0ee`

| Destination | Target | Status | Propagated | Route Origin |
|-------------|--------|--------|------------|--------------|
| `172.16.0.0/24` | local | Active | No | CreateRouteTable |
| `0.0.0.0/0` | Internet Gateway | Active | No | CreateRoute |

#### Private Route Table — `rtb-0e351702ec2ba45b4`

| Destination | Target | Status | Propagated | Route Origin |
|-------------|--------|--------|------------|--------------|
| `172.16.0.0/24` | local | Active | No | CreateRouteTable |
| `0.0.0.0/0` | Internet Gateway | Active | No | CreateRoute |

> **Note**: Private subnet currently routes `0.0.0.0/0` to the Internet Gateway. For production, this should typically point to a NAT Gateway (in the public subnet) so private instances can reach the Internet without being directly reachable from the Internet.

---

## Compute Resources

### Public Tier
| Instance | Role | Instance ID | Type | State | Private IP | Public IP |
|----------|------|-------------|------|-------|------------|-----------|
| Nginx EC2 | Reverse Proxy / TLS Termination | `i-0ea0b9f72148be220` | t8i.small | Stopped | `172.16.0.14` | `3.106.94.252` |

#### Nginx EC2 Access

SSH from `C:\Users\ad\Desktop`:

```powershell
cd C:\Users\ad\Desktop
ssh -i "hrm-ec2.pem" ubuntu@3.106.94.252
```

Nginx config lives at `/Nginx/aws-nginx.conf` on the EC2 instance and terminates TLS for `workapp.com.vn`.

### Private Tier
| Instance | Role | Instance ID | Type | State | Private IP |
|----------|------|-------------|------|-------|------------|
| Backend Server EC2 | API Gateway + AI | `i-0a7371719da6b94a9` | m7i-flex.large | Stopped | `172.16.0.132` |
| Web Server EC2 | Frontend Hosting | `i-096311b5aa2439ad2` | t8i.small | Stopped | `172.16.0.136` |
| Redis EC2 | Cache / Session Store | `i-0d97d85aad2cbda82` | t3.micro | Stopped | `172.16.0.140` |
| RustFS EC2 | Object storage (S3 API) | `i-07f6df20e9f0ab618` | t3.small | Running | `172.16.0.133` |

### Managed Services
| Service | Engine | Instance ID | State | Private IP | Region & AZ | Purpose |
|---------|--------|-------------|-------|------------|-------------|---------|
| RDS PostgreSQL | PostgreSQL | `hrm-postgresql-01` | Stopped | `172.16.0.139` | ap-southeast-2a | Primary DB (hrm + hrm_ai databases) |

### EC2 Deployment (Docker)

Both EC2 application instances run Docker + Docker Compose:

| Instance | Docker | Compose file | Compose path |
|----------|--------|--------------|--------------|
| Web Server EC2 (`172.16.0.136`) | Yes | `docker-compose.web.yml` | `/deploy/docker-compose.web.yml` |
| Backend Server EC2 (`172.16.0.132`) | Yes | `docker-compose.backend.yml` | `/deploy/docker-compose.backend.yml` |

- **Web Server EC2**: Next.js frontend, started with `docker compose -f /deploy/docker-compose.web.yml up -d`
- **Backend Server EC2**: Spring Boot API + FastAPI AI service, started with `docker compose -f /deploy/docker-compose.backend.yml up -d`

---

## Connectivity & Security

### NACL Details

| Property | Private Subnet NACL | Public Subnet NACL |
|----------|---------------------|--------------------|
| Network ACL ID | `acl-0dbcc9772d3d8d66c` | `acl-0fc65513643df1cec` |
| Associated Subnet | `subnet-047e0b171fdeacef5` (`subnet-private1-ap-southeast-2a`) | `subnet-0d1916c7aaf8a093a` (`subnet-public1-ap-southeast-2a`) |
| VPC ID | `vpc-0e2a42d5913d15687` (`project-vpc`) | `vpc-0e2a42d5913d15687` (`project-vpc`) |
| Owner | `304043129233` | `304043129233` |
| Default | No | No |

#### Private Subnet NACL — Inbound Rules (`acl-0dbcc9772d3d8d66c`)

| Rule # | Type | Protocol | Port Range | Source | Allow/Deny |
|--------|------|----------|------------|--------|------------|
| 100 | Custom TCP | TCP (6) | 1024 - 65535 | 172.16.0.2/32 | Allow |
| 110 | Custom TCP | TCP (6) | 3000 | 172.16.0.14/32 | Allow |
| 115 | HTTP* (8080) | TCP (6) | 8080 | 172.16.0.14/32 | Allow |
| 120 | Custom TCP | TCP (6) | 8000 | 172.16.0.14/32 | Allow |
| 130 | Custom TCP | TCP (6) | 1024 - 65535 | 0.0.0.0/0 | Allow |
| 200 | SSH (22) | TCP (6) | 22 | 113.173.240.188/32 | Allow |
| * | All traffic | All | All | 0.0.0.0/0 | Deny |

#### Private Subnet NACL — Outbound Rules (`acl-0dbcc9772d3d8d66c`)

| Rule # | Type | Protocol | Port Range | Destination | Allow/Deny |
|--------|------|----------|------------|-------------|------------|
| 100 | DNS (UDP 53) | UDP (17) | 53 | 172.16.0.2/32 | Allow |
| 110 | HTTPS (443) | TCP (6) | 443 | 0.0.0.0/0 | Allow |
| 120 | Custom TCP | TCP (6) | 587 | 0.0.0.0/0 | Allow |
| 130 | Custom TCP | TCP (6) | 1024 - 65535 | 172.16.0.0/28 | Allow |
| 200 | Custom TCP | TCP (6) | 1024 - 65535 | 113.173.240.188/32 | Allow |
| * | All traffic | All | All | 0.0.0.0/0 | Deny |

#### Public Subnet NACL — Inbound Rules (`acl-0fc65513643df1cec`)

| Rule # | Type | Protocol | Port Range | Source | Allow/Deny |
|--------|------|----------|------------|--------|------------|
| 110 | HTTP (80) | TCP (6) | 80 | 0.0.0.0/0 | Allow |
| 120 | HTTPS (443) | TCP (6) | 443 | 0.0.0.0/0 | Allow |
| 130 | Custom TCP | TCP (6) | 1024 - 65535 | 172.16.0.128/28 | Allow |
| 140 | Custom TCP | TCP (6) | 1024 - 65535 | 0.0.0.0/0 | Allow |
| 200 | SSH (22) | TCP (6) | 22 | 113.173.232.145/32 | Allow |
| * | All traffic | All | All | 0.0.0.0/0 | Deny |

#### Public Subnet NACL — Outbound Rules (`acl-0fc65513643df1cec`)

| Rule # | Type | Protocol | Port Range | Destination | Allow/Deny |
|--------|------|----------|------------|-------------|------------|
| 110 | HTTP (80) | TCP (6) | 80 | 172.16.0.128/28 | Allow |
| 120 | HTTPS (443) | TCP (6) | 443 | 172.16.0.128/28 | Allow |
| 125 | HTTPS (443) | TCP (6) | 443 | 0.0.0.0/0 | Allow |
| 130 | Custom TCP | TCP (6) | 3000 | 172.16.0.128/28 | Allow |
| 135 | HTTP* (8080) | TCP (6) | 8080 | 172.16.0.128/28 | Allow |
| 140 | Custom TCP | TCP (6) | 8000 | 172.16.0.128/28 | Allow |
| 150 | Custom TCP | TCP (6) | 1024 - 65535 | 0.0.0.0/0 | Allow |
| 160 | Custom TCP | TCP (6) | 1024 - 65535 | 172.16.0.128/28 | Allow |
| 170 | DNS (UDP 53) | UDP (17) | 53 | 172.16.0.2/32 | Allow |
| 200 | SSH (22) | TCP (6) | 22 | 172.16.0.128/28 | Allow |
| * | All traffic | All | All | 0.0.0.0/0 | Deny |

### Security Groups (Actual)

| Name | SG ID | VPC ID | Description |
|------|-------|--------|-------------|
| HRM - AI | `sg-023f954cdd3da78a1` | `vpc-0e2a42d5913d15687` | Backend → Google AI (Gemini) outbound |
| HRM - Databases - SG | `sg-0ebc96d5b4f1de504` | `vpc-0e2a42d5913d15687` | Receives requests |
| HRM - SSH - SG | `sg-06bdfc0220fcbda5f` | `vpc-0e2a42d5913d15687` | Allow SSH access |
| launch-wizard-1 | `sg-0479bf5dafaadfae9` | `vpc-0e2a42d5913d15687` | launch-wizard-1 |
| HRM - Internet Access - SG | `sg-085b3791fc3d06956` | `vpc-0e2a42d5913d15687` | Allow instances |
| HRM - Reverse Proxy | `sg-070873d9c6ef95718` | `vpc-0e2a42d5913d15687` | Allow all API requests |
| HRM - Servers - SG | `sg-0dd734d4e20bc90db` | `vpc-0e2a42d5913d15687` | Receives API requests (Web + Backend EC2) |

#### `sg-070873d9c6ef95718` — HRM - Reverse Proxy (applied to Nginx EC2)

**Inbound rules (2)**

| Rule ID | IP Version | Type | Protocol | Port Range | Source |
|---------|------------|------|----------|------------|--------|
| `sgr-0363aff2787fb8c77` | IPv4 | HTTPS | TCP | 443 | 0.0.0.0/0 |
| `sgr-035c9398a2017c4b9` | IPv4 | HTTP | TCP | 80 | 0.0.0.0/0 |

**Outbound rules (3)**

| Rule ID | IP Version | Type | Protocol | Port Range | Destination |
|---------|------------|------|----------|------------|-------------|
| `sgr-095c7be73f2eb907a` | — | Custom TCP | TCP | 8000 | — |
| `sgr-0aafd7c9177f4c18f` | — | Custom TCP | TCP | 8080 | — |
| `sgr-07e8b52318760453a` | — | Custom TCP | TCP | 3000 | — |

#### `sg-0dd734d4e20bc90db` — HRM - Servers - SG (applied to Web Server + Backend Server EC2)

**Inbound rules (3)**

| Rule ID | IP Version | Type | Protocol | Port Range | Source |
|---------|------------|------|----------|------------|--------|
| `sgr-0367482b50c090091` | — | Custom TCP | TCP | 8000 | — |
| `sgr-00077914b59145f32` | — | Custom TCP | TCP | 3000 | — |
| `sgr-0a946c7c0dcfd1488` | — | Custom TCP | TCP | 8080 | — |

**Outbound rules (4)**

| Rule ID | IP Version | Type | Protocol | Port Range | Destination |
|---------|------------|------|----------|------------|-------------|
| `sgr-0d8497fc663897fc5` | — | Custom TCP | TCP | 6379 | — |
| `sgr-010d6016bf375d858` | IPv4 | HTTPS | TCP | 443 | — |
| `sgr-067df23d4cbbf0f0cc` | IPv4 | Custom TCP | TCP | 587 | — |
| `sgr-0a7df65aa3c600c2e` | — | PostgreSQL | TCP | 5432 | — |

> **Note**: Port 443 outbound is used by the Backend EC2 to call Google AI (Gemini 3.5 Flash Lite) cloud API for the chatbot feature.

#### `sg-023f954cdd3da78a1` — HRM - AI

**Outbound rules (3)**

| Rule ID | IP Version | Type | Protocol | Port Range | Destination |
|---------|------------|------|----------|------------|-------------|
| `sgr-026720146c9059853` | IPv4 | DNS (UDP) | UDP | 53 | — |
| `sgr-04c79589b163cb008` | IPv4 | HTTPS | TCP | 443 | — |
| `sgr-061b8ff11f2f83a3` | IPv4 | Custom TCP | TCP | 587 | — |

#### `sg-0ebc96d5b4f1de504` — HRM - Databases - SG (applied to RDS PostgreSQL + Redis EC2)

**Inbound rules (3)**

| Rule ID | IP Version | Type | Protocol | Port Range | Source |
|---------|------------|------|----------|------------|--------|
| `sgr-0549955468785b6e6` | — | Custom TCP | TCP | 6379 | — |
| `sgr-08c75a26a041c12a8` | IPv4 | PostgreSQL | TCP | 5432 | — |
| `sgr-04blab29a0d3a51a5` | — | PostgreSQL | TCP | 5432 | — |

> **Note**: The source column is not fully specified in the console screenshot (shown as `—`). These rules open Redis (6379) and PostgreSQL (5432) to the database tier.

#### `sg-06bdfc0220fcbda5f` — HRM - SSH - SG (applied to EC2 instances)

**Inbound rules (2)**

| Rule ID | IP Version | Type | Protocol | Port Range | Source | Description |
|---------|------------|------|----------|------------|--------|-------------|
| — | IPv4 | SSH | TCP | 22 | 113.173.240.188/32 | — |
| — | IPv4 | SSH | TCP | 22 | 172.16.0.0/28 | Nginx EC2 SSH into Private Subnet |

#### `sg-085b3791fc3d06956` — HRM - Internet Access - SG (applied to EC2 instances)

**Outbound rules (3)**

| Rule ID | IP Version | Type | Protocol | Port Range | Destination |
|---------|------------|------|----------|------------|-------------|
| `sgr-01de043bce66a5543` | IPv4 | DNS (UDP) | UDP | 53 | 0.0.0.0/0 |
| `sgr-09c480681fb122418` | IPv4 | HTTPS | TCP | 443 | 0.0.0.0/0 |
| `sgr-09856737442019f94` | IPv4 | HTTP | TCP | 80 | 0.0.0.0/0 |

> **Note**: Outbound 80/443/53 to `0.0.0.0/0` is what lets instances run `sudo apt update` and `sudo apt install` for OS updates and package installs.

> **Note**: Detailed rules for `launch-wizard-1` are not visible in the console screenshots — only its name and ID are listed.

### Network Flow
```
Internet
    │
    ▼
[Nginx EC2] (Public Subnet, Public IP)
    │  ── HTTPS/HTTP ──►
    ▼
[Private Subnet 172.16.0.128/28]
    ├─► [Web Server EC2] ──► Next.js (3000)
    ├─► [Backend EC2] ──► Spring Boot (8080) + FastAPI (8000)
    ├─► [Redis EC2] ──► Redis (6379)
    └─► [RDS PostgreSQL] ──► PostgreSQL (5432)
```

---

## Application Architecture Mapping

| Component | Deployment Target | Notes |
|-----------|-------------------|-------|
| Next.js Frontend | Web Server EC2 | Built with `npm run build`, served via PM2/systemd |
| Spring Boot API | Backend EC2 | Port 8080, connects to RDS (hrm DB) |
| FastAPI AI Service | Backend EC2 (same instance) | Port 8000, connects to RDS (hrm_ai DB + pgvector) |
| Redis | Redis EC2 | Session cache, rate limiting, semantic cache |
| PostgreSQL (hrm) | RDS | Main business data |
| PostgreSQL (hrm_ai) | RDS (same instance, diff DB) | RAG knowledge base + pgvector |

### Object Storage Routing (RustFS `172.16.0.133:9000`)

Mọi file đều nằm trên RustFS, truy cập công khai qua nginx `location /s3/`
(bỏ prefix `/s3/`, forward nguyên path-style `/<bucket>/<key>` sang RustFS).

| Bucket | Bảng nguồn | Object key |
|---|---|---|
| `tai-lieu-doanh-nghiep` | `hrm_ai.knowledge_documents` (s3_object_key/s3_bucket) | `documents/<tên file bỏ dấu>` |
| `don-cong-ty` | `hrm.documents` (s3_object_key/s3_bucket) | `{CATEGORY}/<tên file>` |
| `avatar` | `hrm.users` (avatar_s3_key/avatar_s3_bucket) | `<employeeCode>_<full-name>.webp` |
| `diem-danh-khuon-mat` | `hrm.attendances` + `hrm.overtime_records` (photo_key) | `ngay-lam-viec/` hoặc `ngay-tang-ca/` + `nam_YYYY/thang_MM/thu_X_ngay_D/EMPxxx_<name>/vao|ra_HH_MM_SS.jpg` |

Trừ tài liệu AI: xem nhanh trên web **không** đi qua bucket mà qua
`/doc/<documentId>.<ext>` → Spring Boot `/api/ai/public/documents/{id}/download`
→ AI service đọc file local `uploads/documents/`. Bucket là nơi lưu bền (primary),
local chỉ là fallback cho bước parse/ingest.

---

## Operational Notes

- **NAT Gateway**: Required in Public Subnet for private instances to reach Internet (model downloads, npm, apt)
- **NACLs are stateless**: Unlike Security Groups, NACLs do not track connection state. Return traffic requires explicit ephemeral-port rules (1024–65535) on both inbound and outbound of each subnet NACL — see rules 100/130 (private inbound), 130/160 (private outbound → public), and 130/140/150/160 (public rules).
- **Default deny**: Both NACLs end with a catch-all `*` rule (Deny all traffic from/to 0.0.0.0/0), so only explicitly allowed rules pass.
- **RDS Subnet Group**: Should span multiple AZs for Multi-AZ deployment (currently single AZ per CIDR layout)
- **Backup**: RDS automated backups enabled (retention: specify)
- **Monitoring**: CloudWatch agents on EC2 instances; RDS Enhanced Monitoring
- **Secrets**: Database passwords, JWT secrets, API keys stored in AWS Secrets Manager or SSM Parameter Store

---

## Known Limitations / Future Improvements

1. **Single AZ**: Current CIDR layout uses single AZ; consider expanding to multi-AZ for HA
2. **Backend Colocation**: Spring Boot + FastAPI on same EC2 — consider separating for independent scaling
3. **Redis on EC2**: Consider ElastiCache for managed Redis with replication
4. **No ALB**: Nginx on EC2 handles TLS; consider Application Load Balancer for managed TLS + health checks
5. **Auto Scaling**: No ASG configured; all instances are fixed capacity

---

## Diagram (Mermaid)

```mermaid
graph TB
    subgraph VPC[VPC 172.16.0.0/24]
        subgraph Public[Public Subnet 172.16.0.0/28]
            Nginx[Nginx EC2\nPublic IP]
        end
        
        subgraph Private[Private Subnet 172.16.0.128/28]
            Web[Web Server EC2\nNext.js :3000]
            Backend[Backend EC2\nSpring Boot :8080\nFastAPI :8000]
            Redis[Redis EC2\n:6379]
        end
        
        RDS[(RDS PostgreSQL 17\nhrm + hrm_ai\npgvector)]
    end
    
    Internet((Internet)) --> Nginx
    Nginx --> Web
    Nginx --> Backend
    Web --> RDS
    Web --> Redis
    Backend --> RDS
    Backend --> Redis
```

---

*Last updated: 2026-12-12*
*Generated from user specification*