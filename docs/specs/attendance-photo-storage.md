# Spec — Lưu ảnh chấm công vào S3-compatible bucket (RustFS local → R2) + xem ảnh trên web

> Trạng thái: ready-for-agent (issue tracker chưa được cấu hình trong repo, nên spec được lưu tại đây).

## Problem Statement

Ảnh chấm công hiện chỉ tồn tại ở hai nơi không dùng được từ web:

- Bản local trong `Check Attendance/src/attendance_photos/{check_in,check_out,ot_in,ot_out}` — không có URL, không ai xem được.
- Bản upload lên Cloudflare R2 qua presigned PUT — nhưng backend **không lưu object key**, nên ảnh thành mồ côi và không thể liên kết với record `attendances` / `overtime_records`.

Vì vậy nhân viên, quản lý và HR không thể xem ảnh của một lượt chấm công vào/ra. Môi trường dev cũng chưa có S3-compatible storage nào, buộc phải dùng cloud thật để thử.

## Solution

Thêm một lớp lưu trữ ảnh duy nhất (`PhotoStorageService`) đứng sau hai endpoint upload mới — camera gửi JPEG trực tiếp cho backend, backend tự quyết định ghi vào bucket S3-compatible (RustFS ở local, R2 ở production) và fallback về đĩa local theo đúng cấu trúc `/uploads/**` hiện có.

Mỗi record `attendances` và `overtime_records` có thêm 2 cột tham chiếu ảnh (vào/ra). Response API trả URL xem được (URL public `/s3/<bucket>/<key>` khi có `app.public-domain`, nếu không thì presigned GET; path tương đối cho local). Trên web, mỗi dòng chấm công / tăng ca có nút "Chi tiết" mở dialog hiển thị ảnh vào, ảnh ra, giờ và trạng thái.

## User Stories

1. Là nhân viên, tôi muốn bấm "Chi tiết" trên một dòng chấm công của mình, để xem ảnh lúc tôi chấm công vào và ra.
2. Là nhân viên, tôi muốn thấy giờ vào/ra, ngày làm việc và trạng thái trong cùng dialog với ảnh, để không phải mở nhiều nơi.
3. Là nhân viên, tôi muốn bấm vào ảnh để xem ở kích thước đầy đủ, để kiểm tra rõ khuôn mặt/thời điểm.
4. Là nhân viên, tôi muốn thấy ghi chú "Không có ảnh chấm công vào/ra" khi record cũ chưa có ảnh, để không tưởng là lỗi.
5. Là nhân viên, tôi muốn xem ảnh vào/ra của các lượt tăng ca của mình ở trang tăng ca, để đối chiếu giờ công thực tế.
6. Là nhân viên, tôi muốn dialog dùng được trên điện thoại (ảnh xếp dọc, không tràn màn hình), để xem ngay trên máy cá nhân.
7. Là quản lý, tôi muốn xem ảnh chấm công của nhân viên trong phòng mình ở tab phê duyệt tăng ca, để kiểm tra trước khi duyệt.
8. Là HR/Executive, tôi muốn xem ảnh chấm công của bất kỳ nhân viên nào trong phạm vi công ty mà tôi đã có quyền xem record, để xử lý tranh chấp công.
9. Là HR, tôi muốn ảnh không xuất hiện ở nơi tôi không được xem record đó, để dữ liệu sinh trắc học không bị lộ.
10. Là thiết bị camera (kiosk), tôi muốn upload ảnh qua backend bằng multipart, để không cần cấu hình/thấy credentials bucket và không phải với tới bucket từ mạng ngoài.
11. Là thiết bị camera, tôi muốn upload ảnh chấm công vào/ra và ảnh tăng ca vào/ra bằng cùng một cơ chế, để không phải xử lý hai luồng khác nhau.
12. Là thiết bị camera, tôi muốn upload lỗi chỉ in cảnh báo và vẫn giữ bản copy local, để chấm công không bị chặn khi storage sập.
13. Là lập trình viên, tôi muốn chạy toàn bộ stack local (Postgres, Redis, RustFS) bằng Docker Compose, để thử luồng storage mà không cần tài khoản cloud.
14. Là lập trình viên, tôi muốn bucket local được tạo tự động khi `docker compose up`, để không phải nhớ bấm tay trong console.
15. Là lập trình viên, tôi muốn đổi từ RustFS sang R2/S3 chỉ bằng biến môi trường, để không phải sửa code khi lên production.
16. Là lập trình viên, tôi muốn object key do server sinh (không nhận từ client), để không ai upload được object tùy ý vào bucket.
17. Là lập trình viên, tôi muốn ảnh local được phục vụ qua `/uploads/**` như avatar, để frontend dùng lại helper `resolveImage` sẵn có.
18. Là lập trình viên, tôi muốn ảnh trên bucket được trả bằng URL public qua Nginx `/s3/` (fallback presigned GET khi chưa cấu hình domain), để trình duyệt ngoài Internet xem được ảnh.
19. Là lập trình viên, tôi muốn schema mới được Hibernate `ddl-auto=update` áp dụng như mọi thay đổi entity khác, để không phải thêm Flyway cho một thay đổi nhỏ.
20. Là lập trình viên, tôi muốn test tự động cho đúng một seam storage và contract của 2 endpoint ảnh, để biết fallback và mapping cột không bị vỡ.
21. Là quản trị hệ thống, tôi muốn ảnh 404/lỗi bucket không làm hỏng API danh sách chấm công, để UI vẫn tải được.
22. Là quản trị hệ thống, tôi muốn endpoint upload ảnh vẫn bypass JWT cho camera như endpoint chấm công, để kiosk chạy tự động.
23. Là nhân viên, tôi muốn dialog đóng được bằng nút X và phím Esc, để thao tác nhanh.
24. Là nhân viên, tôi muốn ảnh tải lazy, để danh sách chấm công vẫn mượt.

## Implementation Decisions

### Storage service (seam chính)

- Thay `R2PhotoService` bằng `PhotoStorageService` dùng chung cho attendance và overtime, gồm:
  - `store(file, prefix, baseName) -> reference`: validate content type (`image/jpeg|png|webp`) và kích thước ≤ 5 MB tại trust boundary; nếu bucket được cấu hình thì `putObject` và trả object key; nếu chưa cấu hình hoặc `putObject` ném lỗi thì ghi vào `{file.upload-dir}/attendance/...` và trả path tương đối `/uploads/attendance/...`.
  - `resolve(reference) -> url`: `null` → `null`; bắt đầu bằng `/uploads/` → trả nguyên; còn lại → URL public qua Nginx `/s3/<bucket>/<key>` khi có `app.public-domain`, nếu không có thì presigned GET 15 phút.
- Object key: `attendance/{yyyy}/{MM}/{dd}/{employeeCode}_{HHmmss}_{in|out}_{uuid8}.jpg`, prefix `overtime/` cho tăng ca.
- Nếu cả bucket và local đều lỗi: log warning, trả `null`, **không** làm fail request chấm công/upload.
- Bucket dùng path-style addressing cho cả RustFS và R2 để giữ một code path.
- `r2.endpoint` trở thành URL đầy đủ, override được bằng env; để trống = chỉ dùng local.

### Schema

- `attendances`: thêm `clock_in_photo_key`, `clock_out_photo_key` (varchar, nullable).
- `overtime_records`: thêm `clock_in_photo_key`, `clock_out_photo_key` (varchar, nullable).
- Cột lưu **reference bền** (object key hoặc path `/uploads/...`), không lưu presigned URL. Response API mới đặt tên `clockInPhotoUrl` / `clockOutPhotoUrl`.
- Không backfill record cũ; giá trị `null` hiển thị "Không có ảnh".

### API contract

- `POST /api/attendances/{userId}/photo` — multipart (`file`), query `action=in|out`. Xác định record theo `workDate = hôm nay`. Trả `{ "url": "<resolved>" }`. 400 nếu action/file không hợp lệ, 404 nếu chưa có record hôm nay.
- `POST /api/overtime/{userId}/photo` — cùng shape; xác định record OT `accepted` của hôm nay. 404 nếu không có.
- Xoá `PUT /api/attendances/{userId}/photo/presigned` và bỏ khỏi whitelist JWT; thêm 2 route POST ảnh vào cùng nhánh camera-bypass.
- DTO danh sách/summary của cả 3 scope (staff/manager/HR) thêm 2 field URL; OT staff/manager/HR cũng vậy.

### Camera (Python)

- Bỏ luồng presign + PUT trực tiếp; thay bằng multipart POST tới backend ngay sau khi chấm công thành công (attendance dùng `in|out`, overtime dùng `in|out`).
- Giữ nguyên bản copy local trong `src/attendance_photos/` làm bằng chứng offline.
- Bỏ `R2_*` khỏi `.env` của camera (không còn cần credentials bucket).

### Local infra

- Thêm service `rustfs` (`rustfs/rustfs:latest`, ports 9000/9001, volume `rustfs_data:/data`, env `RUSTFS_ACCESS_KEY`/`RUSTFS_SECRET_KEY`) vào `deploy/docker-compose.yml` (repo không có compose ở root).
- Thêm init container dùng S3 client (`minio/mc`) tạo bucket `hrm-attendance-photos` idempotent trước khi backend dùng.
- Dev: backend chạy trên host (`mvn spring-boot:run`) với `r2.endpoint=http://localhost:9000` và `app.public-domain` trống để URL presigned truy cập được từ browser và camera cùng máy.
- `.env.example` thêm các biến endpoint/credentials/bucket; giữ nguyên tên property `r2.*` để deploy R2 hiện tại không phải sửa.

### Web UI

- Một component dialog dùng chung (native `<dialog>` + `showModal()`, đóng bằng X/Esc), props: tiêu đề, nhân viên/ngày, ảnh vào, ảnh ra, giờ vào/ra, trạng thái.
- Ảnh dùng `<img loading="lazy" decoding="async">`, bấm để mở ảnh full-size; `null` → khối placeholder.
- Nút "Chi tiết" (icon Eye + aria-label) ở: bảng `attendance/daily`, bảng + card mobile của `attendance/overtime`, bảng OT của `management/requests`. Không thêm vào tab overview (không có bảng).
- Dùng lại helper `resolveImage` (API base + path tương đối) — không thêm `next/image`/`remotePatterns`.
- Tra Modern Web Guidance cho dialog và lazy image trước khi viết component.

### Security

- Object key do server sinh; client không truyền key.
- Ảnh chỉ xuất hiện trong response mà người gọi đã được phép đọc; không có endpoint xem ảnh riêng. Bucket `diem-danh-khuon-mat` hiện public-read qua Nginx `/s3/` (chấp nhận: presigned URL theo endpoint nội bộ `http://172.16.0.133:9000` không truy cập được từ trình duyệt ngoài Internet).
- Fallback: khi `app.public-domain` trống, presigned GET có hạn 15 phút.

## Testing Decisions

- Test chỉ external behavior: input → output quan sát được (reference trả về, file tồn tại, HTTP status, cột DB được set), không assert chi tiết implementation.
- **S1** `PhotoStorageServiceTest` (unit, Mockito + temp dir):
  - chưa cấu hình endpoint → ghi file local, reference bắt đầu `/uploads/attendance/`;
  - `putObject` thành công (mock) → reference là key, **không** ghi file local;
  - `putObject` ném lỗi → fallback local, không ném ra ngoài;
  - `resolve("/uploads/...")` trả nguyên; `resolve(key)` trả `/s3/<bucket>/<key>` khi có `public-domain`, ngược lại trả URL có signature;
  - từ chối file sai content type / quá 5 MB.
  - Prior art: `AiServiceClientTest` (Mockito unit).
- **S2** MockMvc `@WebMvcTest` cho endpoint ảnh attendance và overtime (mock service/storage):
  - 200 + response chứa URL, cột in/out được set đúng theo `action`;
  - 400 action sai; 404 khi không có record hôm nay.
  - Prior art: `NotificationControllerTest` (`@WebMvcTest` + `AutoConfigureMockMvc(addFilters=false)`).
- **S3** frontend: không có test tự động (repo chưa có test nào trong `src`). Verify tay: mở dialog, ảnh local, ảnh bucket, record không ảnh, mobile.

## Out of Scope

- Retention/cleanup ảnh cũ, job dọn object mồ côi.
- Backfill ảnh cho record đã tồn tại (kể cả các ảnh R2 mồ côi hiện có).
- Đổi sang R2/S3 production và kiểm thử tải thật.
- Nén/resize ảnh chấm công (giữ JPEG gốc từ camera).
- Ảnh đăng ký khuôn mặt (`register.py`) và avatar nhân viên.
- Xem ảnh trong báo cáo Excel export.

## Further Notes

- Whitelist camera hiện dùng regex; route presign cũ phải bị xoá khỏi whitelist để không còn đường upload với key do client chọn.
- `AGENTS.md` đã lệch thực tế ở vài điểm (không có compose ở root; face embedding hiện là 512-d ArcFace, không phải 128-d; `HRMDataContext`/MOCK data không còn). Không sửa trong spec này trừ khi được yêu cầu.
- `application.properties` đang chứa credentials thật và bị gitignore; không đưa giá trị thật vào tài liệu/commit.
