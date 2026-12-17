package com.minhtrung.hrm.ai.controllers;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.beans.factory.annotation.Value;

import com.minhtrung.hrm.employees.enums.DepartmentName;
import com.minhtrung.hrm.permissions.enums.PermissionKey;
import com.minhtrung.hrm.permissions.services.PermissionService;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.servlet.mvc.method.annotation.ResponseBodyEmitter;

import com.minhtrung.hrm.ai.dtos.requests.ChatQueryRequest;
import com.minhtrung.hrm.ai.dtos.requests.UpdateConversationTitleRequest;
import com.minhtrung.hrm.ai.dtos.responses.ChatQueryResponse;
import com.minhtrung.hrm.ai.services.AiServiceClient;
import com.minhtrung.hrm.auth.dtos.internals.TokenPayload;
import com.minhtrung.hrm.common.context.RequestContextHolder;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@RestController
@RequestMapping("/api/ai")
@RequiredArgsConstructor
@Slf4j
public class AiController {

    private static final long PREVIEW_TOKEN_TTL_SECONDS = 600;

    private final AiServiceClient aiServiceClient;
    private final PermissionService permissionService;

    @Value("${jwt.secret.access}")
    private String previewTokenSecret;

    /**
     * Nhân viên hỏi đáp với Chatbot RAG (hỗ trợ lưu lịch sử & Multi-turn Memory).
     * POST /api/ai/chat
     */
    @PostMapping("/chat")
    public ResponseEntity<ChatQueryResponse> chatWithBot(@Valid @RequestBody ChatQueryRequest request) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        log.info("User {} ({}) đặt câu hỏi cho AI RAG (ConvId: {})",
                currentUser.getUserId(), currentUser.getFullName(), request.getConversationId());

        ChatQueryResponse response = aiServiceClient.queryChatbot(
                request.getQuestion(),
                request.getConversationId(),
                request.getTopK(),
                currentUser
        );
        return ResponseEntity.ok(response);
    }

    /**
     * Nhân viên hỏi đáp với Chatbot RAG ở chế độ Streaming (Server-Sent Events - SSE).
     * 
     * Endpoint: POST /api/ai/chat/stream
     * Content-Type: application/json
     * Produces: text/event-stream;charset=UTF-8
     * 
     * Luồng hoạt động:
     * - Trích xuất thông tin nhân viên (User ID, Vai trò, Phòng ban) từ JWT Token thông qua RequestContextHolder.
     * - Khởi tạo ResponseBodyEmitter với thời gian chờ (timeout) 3 phút.
     * - Chuyển tiếp request sang AI Service (FastAPI) bất đồng bộ và truyền từng dòng token SSE về cho giao diện người dùng.
     * 
     * @param request DTO chứa câu hỏi (question), ID cuộc trò chuyện (conversationId) và topK
     * @return ResponseBodyEmitter truyền luồng dữ liệu thời gian thực
     */
    @PostMapping(value = "/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseBodyEmitter streamChatWithBot(@Valid @RequestBody ChatQueryRequest request) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        log.info("User {} ({}) đặt câu hỏi streaming cho AI RAG (ConvId: {})",
                currentUser.getUserId(), currentUser.getFullName(), request.getConversationId());

        ResponseBodyEmitter emitter = new ResponseBodyEmitter(180_000L); // 3 phút timeout
        aiServiceClient.streamChatbot(
                request.getQuestion(),
                request.getConversationId(),
                request.getTopK(),
                currentUser,
                emitter
        );
        return emitter;
    }

    /**
     * Lấy danh sách các cuộc hội thoại của nhân viên hiện tại.
     * GET /api/ai/conversations
     */
    @GetMapping("/conversations")
    public ResponseEntity<Object> listMyConversations() {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        return ResponseEntity.ok(aiServiceClient.listConversations(userId));
    }

    /**
     * Lấy chi tiết toàn bộ tin nhắn trong một cuộc hội thoại.
     * GET /api/ai/conversations/{conversationId}/messages
     */
    @GetMapping("/conversations/{conversationId}/messages")
    public ResponseEntity<Object> getConversationMessages(@PathVariable String conversationId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        return ResponseEntity.ok(aiServiceClient.getConversationMessages(conversationId, userId));
    }

    /**
     * Xóa một cuộc trò chuyện.
     * DELETE /api/ai/conversations/{conversationId}
     */
    @DeleteMapping("/conversations/{conversationId}")
    public ResponseEntity<Object> deleteMyConversation(@PathVariable String conversationId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        return ResponseEntity.ok(aiServiceClient.deleteConversation(conversationId, userId));
    }

    /**
     * Đổi tên tiêu đề cuộc trò chuyện thủ công.
     * PUT /api/ai/conversations/{conversationId}
     */
    @PutMapping("/conversations/{conversationId}")
    public ResponseEntity<Object> updateMyConversationTitle(
            @PathVariable String conversationId,
            @Valid @RequestBody UpdateConversationTitleRequest request
    ) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        return ResponseEntity.ok(aiServiceClient.updateConversationTitle(conversationId, request.getTitle(), userId));
    }

    /**
     * Kích hoạt AI tự động sinh lại tiêu đề 3-5 từ cho cuộc trò chuyện.
     * POST /api/ai/conversations/{conversationId}/generate-title
     */
    @PostMapping("/conversations/{conversationId}/generate-title")
    public ResponseEntity<Object> regenerateMyConversationTitle(@PathVariable String conversationId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        return ResponseEntity.ok(aiServiceClient.regenerateConversationTitle(conversationId, userId));
    }

    /**
     * Ghim hoặc bỏ ghim một cuộc hội thoại.
     * PUT /api/ai/conversations/{conversationId}/pin
     */
    @PutMapping("/conversations/{conversationId}/pin")
    public ResponseEntity<Object> pinConversation(
            @PathVariable String conversationId,
            @RequestBody(required = false) java.util.Map<String, Object> body
    ) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userId = currentUser.getUserId() != null ? currentUser.getUserId().toString() : "ANONYMOUS";
        Boolean isPinned = null;
        if (body != null) {
            if (body.containsKey("isPinned")) {
                Object val = body.get("isPinned");
                if (val instanceof Boolean) isPinned = (Boolean) val;
            } else if (body.containsKey("is_pinned")) {
                Object val = body.get("is_pinned");
                if (val instanceof Boolean) isPinned = (Boolean) val;
            }
        }
        return ResponseEntity.ok(aiServiceClient.pinConversation(conversationId, userId, isPinned));
    }

    /**
     * Lấy danh sách tài liệu công ty đã nạp.
     * Áp dụng phân quyền:
     * - Ban Giám Đốc (Executive Leadership): Có thể xem tất cả tài liệu hoặc lọc theo bất kỳ phòng ban nào.
     * - Admin: như nhân viên thường (chỉ ALL + phòng mình); vẫn giữ quyền upload/xóa/chunks.
     * - Trưởng phòng & Nhân viên: Chỉ có thể xem tài liệu toàn công ty ('ALL') hoặc tài liệu thuộc phòng ban của mình.
     * GET /api/ai/documents
     */
    @GetMapping("/documents")
    public ResponseEntity<Object> listDocuments(
            @RequestParam(value = "status", required = false) String status,
            @RequestParam(value = "search", required = false) String search,
            @RequestParam(value = "department", required = false) String department
    ) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String userDept = currentUser != null ? currentUser.getDepartment() : null;

        // Admin là nhân viên thường + quyền /admin: chỉ xem docs ALL + phòng mình (không bypass PBAC như Executive)
        boolean isExecutive = currentUser != null && (
                "Executive Leadership".equalsIgnoreCase(currentUser.getDepartment())
                || (currentUser.getJob() != null && (currentUser.getJob().contains("CEO") || currentUser.getJob().contains("Director") || currentUser.getJob().contains("Chairman")))
        );

        // Chỉ Ban Giám Đốc không bị giới hạn phòng ban truy cập (Admin bị giới hạn như nhân viên thường)
        // ponytail: chuẩn hóa "IT" -> "Information Technology" để khớp mảng allowed_departments trong AI DB
        String enforcementUserDept = isExecutive ? null : normalizeDept(userDept);

        // Chuẩn hóa bộ lọc department nếu người dùng truyền lên (nếu là "ALL" hoặc để trống -> xem tất cả tài liệu có quyền xem)
        String filterDepartment = null;
        if (department != null && !department.isBlank() && !department.equalsIgnoreCase("ALL")) {
            if (!DepartmentName.isValid(department)) {
                throw new IllegalArgumentException("Phòng ban lọc không hợp lệ: " + department);
            }
            filterDepartment = DepartmentName.fromString(department);
        }

        // Owner luôn thấy file của mình: truyền fullName để AI service bypass PBAC cho file do chính mình đăng.
        String ownerName = currentUser != null ? currentUser.getFullName() : null;

        return ResponseEntity.ok(aiServiceClient.listDocuments(status, search, filterDepartment, enforcementUserDept, ownerName));
    }

    /**
     * Tải xuống tài liệu gốc qua Spring Boot Gateway (áp dụng kiểm tra phân quyền PBAC).
     * GET /api/ai/documents/{documentId}/download
     */
    @GetMapping("/documents/{documentId}/download")
    public ResponseEntity<byte[]> downloadDocument(@PathVariable String documentId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String enforcementUserDept = effectiveDownloadDept(documentId, currentUser);

        try {
            ResponseEntity<byte[]> response = aiServiceClient.downloadDocument(documentId, enforcementUserDept);

            HttpHeaders responseHeaders = new HttpHeaders();
            if (response.getHeaders().getContentType() != null) {
                responseHeaders.setContentType(response.getHeaders().getContentType());
            } else {
                responseHeaders.setContentType(MediaType.APPLICATION_OCTET_STREAM);
            }
            if (response.getHeaders().getContentDisposition() != null) {
                responseHeaders.setContentDisposition(response.getHeaders().getContentDisposition());
            }

            return new ResponseEntity<>(response.getBody(), responseHeaders, response.getStatusCode());
        } catch (org.springframework.web.client.HttpStatusCodeException ex) {
            return ResponseEntity.status(ex.getStatusCode()).body(ex.getResponseBodyAsByteArray());
        }
    }

    /**
     * Xem các chunk và câu hỏi giả định của 1 tài liệu.
     * GET /api/ai/documents/{documentId}/chunks
     */
    @GetMapping("/documents/{documentId}/chunks")
    public ResponseEntity<Object> getDocumentChunks(@PathVariable String documentId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        checkDocumentManagePermission(currentUser);
        return ResponseEntity.ok(aiServiceClient.getDocumentChunks(documentId));
    }

    /**
     * Lấy presigned URL cho tài liệu (cho Google Doc Viewer, embed, v.v.)
     * GET /api/ai/documents/{documentId}/presigned-url
     */
    @GetMapping("/documents/{documentId}/presigned-url")
    public ResponseEntity<Object> getDocumentPresignedUrl(
            @PathVariable String documentId,
            @RequestParam(value = "expiration", defaultValue = "3600") int expiration) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        if (currentUser == null || currentUser.getUserId() == null) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(Map.of("error", "Yêu cầu đăng nhập"));
        }
        // Cap expiration at 7 days
        if (expiration > 604800) {
            expiration = 604800;
        }
        // Cùng rule PBAC/owner như download để user không lấy URL S3 của tài liệu phòng khác
        String enforcementUserDept = effectiveDownloadDept(documentId, currentUser);
        return ResponseEntity.ok(aiServiceClient.getDocumentPresignedUrl(documentId, expiration, enforcementUserDept));
    }

    /**
     * Cấp token ngắn hạn để Google Doc Viewer (không có JWT) tải tài liệu qua endpoint public.
     * Rule PBAC/owner được quyết định ở đây, token ký HMAC bằng jwt.secret.access.
     * GET /api/ai/documents/{documentId}/preview-token
     */
    @GetMapping("/documents/{documentId}/preview-token")
    public ResponseEntity<Map<String, Object>> getDocumentPreviewToken(@PathVariable String documentId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        if (currentUser == null || currentUser.getUserId() == null) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(Map.of("error", "Yêu cầu đăng nhập"));
        }
        String enforcementUserDept = effectiveDownloadDept(documentId, currentUser);
        long expiresAt = System.currentTimeMillis() / 1000 + PREVIEW_TOKEN_TTL_SECONDS;
        String token = signPreviewToken(documentId, enforcementUserDept, expiresAt);
        return ResponseEntity.ok(Map.of(
                "token", token,
                "expiresIn", PREVIEW_TOKEN_TTL_SECONDS,
                "downloadUrl", "/api/ai/public/documents/" + documentId + "/download?token=" + token
        ));
    }

    /**
     * Public download endpoint for Google Doc Viewer (no JWT required).
     * Google Doc Viewer fetches files from its server, so no auth header available.
     * Requires a short-lived HMAC token issued by getDocumentPreviewToken for a logged-in,
     * authorized user; the token carries the PBAC decision (department or owner/executive bypass).
     * GET /api/ai/public/documents/{documentId}/download?token=...
     */
    @GetMapping("/public/documents/{documentId}/download")
    public ResponseEntity<byte[]> publicDownloadDocument(
            @PathVariable String documentId,
            @RequestParam(value = "token", required = false) String token) {
        String enforcementUserDept = verifyPreviewToken(documentId, token);
        try {
            ResponseEntity<byte[]> response = aiServiceClient.downloadDocument(documentId, enforcementUserDept);

            HttpHeaders responseHeaders = new HttpHeaders();
            if (response.getHeaders().getContentType() != null) {
                responseHeaders.setContentType(response.getHeaders().getContentType());
            } else {
                responseHeaders.setContentType(MediaType.APPLICATION_OCTET_STREAM);
            }
            if (response.getHeaders().getContentDisposition() != null) {
                responseHeaders.setContentDisposition(response.getHeaders().getContentDisposition());
            }

            return new ResponseEntity<>(response.getBody(), responseHeaders, response.getStatusCode());
        } catch (org.springframework.web.client.HttpStatusCodeException ex) {
            return ResponseEntity.status(ex.getStatusCode()).body(ex.getResponseBodyAsByteArray());
        }
    }

    /**
     * PBAC/owner decision shared by download, presigned-url and preview-token.
     * null = unrestricted (Executive hoặc owner của chính tài liệu); ngược lại là phòng ban cần kiểm tra.
     */
    private String effectiveDownloadDept(String documentId, TokenPayload currentUser) {
        if (currentUser == null || currentUser.getUserId() == null) {
            throw new AccessDeniedException("Yêu cầu đăng nhập trước khi thực hiện thao tác!");
        }
        // Admin là nhân viên thường + quyền /admin: chỉ xem docs ALL + phòng mình (không bypass PBAC như Executive)
        boolean isExecutive = "Executive Leadership".equalsIgnoreCase(currentUser.getDepartment())
                || (currentUser.getJob() != null && (currentUser.getJob().contains("CEO") || currentUser.getJob().contains("Director") || currentUser.getJob().contains("Chairman")));
        // ponytail: chuẩn hóa "IT" -> "Information Technology" để khớp mảng allowed_departments trong AI DB
        String enforcementUserDept = isExecutive ? null : normalizeDept(currentUser.getDepartment());
        // Owner luôn tải được file của mình kể cả khi scope không chứa phòng mình.
        if (enforcementUserDept != null && isDocumentOwner(documentId, currentUser)) {
            return null;
        }
        return enforcementUserDept;
    }

    private String signPreviewToken(String documentId, String enforcementDept, long expiresAt) {
        String payload = documentId + "|" + expiresAt + "|" + (enforcementDept == null ? "" : enforcementDept);
        String encodedPayload = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(payload.getBytes(StandardCharsets.UTF_8));
        return encodedPayload + "." + hmacSha256(encodedPayload);
    }

    private String verifyPreviewToken(String documentId, String token) {
        if (token == null || token.isBlank()) {
            throw new AccessDeniedException("Thiếu mã xem tài liệu");
        }
        String[] parts = token.split("\\.", -1);
        if (parts.length != 2) {
            throw new AccessDeniedException("Mã xem tài liệu không hợp lệ");
        }
        String expected = hmacSha256(parts[0]);
        if (!MessageDigest.isEqual(expected.getBytes(StandardCharsets.UTF_8), parts[1].getBytes(StandardCharsets.UTF_8))) {
            throw new AccessDeniedException("Mã xem tài liệu không hợp lệ");
        }
        try {
            String payload = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
            String[] fields = payload.split("\\|", -1);
            if (fields.length != 3 || !fields[0].equals(documentId)) {
                throw new AccessDeniedException("Mã xem tài liệu không khớp tài liệu");
            }
            long expiresAt = Long.parseLong(fields[1]);
            if (System.currentTimeMillis() / 1000 > expiresAt) {
                throw new AccessDeniedException("Mã xem tài liệu đã hết hạn");
            }
            return fields[2].isEmpty() ? null : fields[2];
        } catch (IllegalArgumentException e) {
            throw new AccessDeniedException("Mã xem tài liệu không hợp lệ");
        }
    }

    private String hmacSha256(String data) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(previewTokenSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            return Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(mac.doFinal(data.getBytes(StandardCharsets.UTF_8)));
        } catch (Exception e) {
            throw new IllegalStateException("Không thể ký mã xem tài liệu", e);
        }
    }

    /**
     * Tải lên tài liệu mới (Word, PDF, Excel).
     * Phân quyền:
     * - Ban Giám Đốc (Executive Leadership) / Admin / Phòng Nhân Sự (Human Resources): Toàn quyền (upload cho ALL hoặc đa phòng ban).
     * - Trưởng phòng chức năng: CHỈ được upload tài liệu cho chính phòng ban của mình.
     * - Nhân viên thường: Không có quyền upload.
     * POST /api/ai/documents/upload
     */
    @PostMapping(value = "/documents/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<Object> uploadDocument(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "allowedDepartments", required = false) String allowedDepartments
    ) throws IOException {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String effectiveDepartments = validateAndAuthorizeDepartmentScope(currentUser, allowedDepartments);

        log.info("User {} ({}) đang upload tài liệu: {} (Phòng ban áp dụng: {})",
                currentUser.getUserId(), currentUser.getFullName(), file.getOriginalFilename(), effectiveDepartments);

        ResponseEntity<Object> result = aiServiceClient.uploadDocument(
                file,
                effectiveDepartments,
                currentUser
        );
        return result;
    }

    /**
     * Cập nhật / Thay thế file tài liệu cũ (In-Place Replacement).
     * Chỉ người đăng gốc (hoặc Executive / SysAdmin cứu hộ) được sửa.
     * PUT /api/ai/documents/{documentId}
     */
    @PutMapping(value = "/documents/{documentId}", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<Object> updateDocument(
            @PathVariable String documentId,
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "allowedDepartments", required = false) String allowedDepartments
    ) throws IOException {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        String effectiveDepartments = validateAndAuthorizeDepartmentScope(currentUser, allowedDepartments);
        checkDocumentOwnership(documentId, currentUser);

        log.info("User {} ({}) đang cập nhật tài liệu ID: {} (Phòng ban áp dụng: {})",
                currentUser.getUserId(), currentUser.getFullName(), documentId, effectiveDepartments);

        Object result = aiServiceClient.updateDocument(
                documentId,
                file,
                effectiveDepartments,
                currentUser
        );
        return ResponseEntity.ok(result);
    }

    /**
     * Xóa tài liệu khỏi hệ thống và CSDL Vector.
     * Chỉ người đăng gốc (hoặc Executive / SysAdmin cứu hộ) được xóa.
     * DELETE /api/ai/documents/{documentId}
     */
    @DeleteMapping("/documents/{documentId}")
    public ResponseEntity<Object> deleteDocument(@PathVariable String documentId) {
        TokenPayload currentUser = RequestContextHolder.get().getTokenPayload();
        checkDocumentManagePermission(currentUser);
        checkDocumentOwnership(documentId, currentUser);
        log.info("User {} ({}) đang xóa tài liệu ID: {}", currentUser.getUserId(), currentUser.getFullName(), documentId);

        Object result = aiServiceClient.deleteDocument(documentId);
        return ResponseEntity.ok(result);
    }

    /**
     * Chuẩn hóa tên phòng ban từ token về tên chuẩn enum (để khớp mảng allowed_departments).
     * Giữ nguyên chuỗi gốc nếu không nhận diện được.
     */
    private static String normalizeDept(String dept) {
        String normalized = DepartmentName.fromString(dept);
        return normalized != null ? normalized : dept;
    }

    /**
     * Kiểm tra quyền quản lý tài liệu: Executive / SysAdmin / HR / Trưởng phòng,
     * HOẶC được cấp grant DOCUMENT_UPLOAD trong trang /admin.
     */
    private void checkDocumentManagePermission(TokenPayload currentUser) {
        if (currentUser == null) {
            throw new AccessDeniedException("Yêu cầu đăng nhập trước khi thực hiện thao tác!");
        }
        String userDept = currentUser.getDepartment();
        String userJob = currentUser.getJob() != null ? currentUser.getJob() : "";

        boolean isExecutive = "Executive Leadership".equalsIgnoreCase(userDept)
                || userJob.contains("CEO") || userJob.contains("Director") || userJob.contains("Chairman");
        boolean isSysAdmin = ("Information Technology".equalsIgnoreCase(userDept) || "IT".equalsIgnoreCase(userDept))
                && (userJob.contains("System Administrator") || userJob.contains("Admin"));
        boolean isHR = "Human Resources".equalsIgnoreCase(userDept);
        boolean isDeptHead = userJob.startsWith("Department Head")
                || userJob.contains("Head") || userJob.contains("Manager") || userJob.contains("Trưởng");

        if (isExecutive || isSysAdmin || isHR || isDeptHead) {
            return;
        }
        if (currentUser.getUserId() != null
                && permissionService.hasPermission(currentUser.getUserId(), PermissionKey.DOCUMENT_UPLOAD)) {
            return;
        }
        throw new AccessDeniedException("Chỉ có Trưởng phòng, Phòng Nhân sự (HR), Ban Giám Đốc, Quản trị viên hệ thống hoặc người được cấp quyền đăng tài liệu mới có quyền quản lý tài liệu!");
    }

    private void checkAdminOrHrOrDeptHeadPermission(TokenPayload currentUser) {
        checkDocumentManagePermission(currentUser);
    }

    /**
     * Owner-blind check dùng cho fetch (list/download): true nếu tài liệu do chính user đăng.
     * So khớp theo fullName vì ai-service chỉ lưu chuỗi uploaded_by, không lưu userId.
     */
    private boolean isDocumentOwner(String documentId, TokenPayload currentUser) {
        if (currentUser == null || currentUser.getFullName() == null) {
            return false;
        }
        try {
            Object detail = aiServiceClient.getDocumentDetail(documentId);
            if (detail instanceof Map<?, ?> map) {
                Object val = map.get("uploaded_by");
                return val != null && val.toString().trim().equalsIgnoreCase(currentUser.getFullName().trim());
            }
        } catch (Exception e) {
            log.warn("Không kiểm tra được ownership của tài liệu {}: {}", documentId, e.getMessage());
        }
        return false;
    }

    /**
     * Chỉ người đăng gốc mới được sửa/xóa tài liệu của mình.
     * Executive / SysAdmin được bypass để cứu hộ tài liệu mồ côi (người đăng đã nghỉ việc).
     * So khớp theo fullName vì ai-service chỉ lưu chuỗi uploaded_by, không lưu userId.
     */
    private void checkDocumentOwnership(String documentId, TokenPayload currentUser) {
        if (currentUser == null) {
            throw new AccessDeniedException("Yêu cầu đăng nhập trước khi thực hiện thao tác!");
        }
        String userDept = currentUser.getDepartment();
        String userJob = currentUser.getJob() != null ? currentUser.getJob() : "";
        boolean isExecutive = "Executive Leadership".equalsIgnoreCase(userDept)
                || userJob.contains("CEO") || userJob.contains("Director") || userJob.contains("Chairman");
        boolean isSysAdmin = ("Information Technology".equalsIgnoreCase(userDept) || "IT".equalsIgnoreCase(userDept))
                && (userJob.contains("System Administrator") || userJob.contains("Admin"));
        if (isExecutive || isSysAdmin) {
            return;
        }
        Object detail = aiServiceClient.getDocumentDetail(documentId);
        String uploadedBy = null;
        if (detail instanceof Map<?, ?> map) {
            Object val = map.get("uploaded_by");
            uploadedBy = val != null ? val.toString() : null;
        }
        String mine = currentUser.getFullName() != null ? currentUser.getFullName().trim() : "";
        if (uploadedBy == null || !uploadedBy.trim().equalsIgnoreCase(mine)) {
            throw new AccessDeniedException("Chỉ người đăng tài liệu này ("
                    + (uploadedBy != null ? uploadedBy : "không rõ") + ") mới có quyền sửa/xóa!");
        }
    }

    /**
     * Xác thực quyền hạn và kiểm tra tính hợp lệ của danh sách phòng ban được phép xem tài liệu.
     * Quy tắc:
     * - Ban Giám Đốc (Executive Leadership) / Admin: Toàn quyền, upload cho ALL hoặc bất kỳ phòng ban nào.
     * - Phòng Nhân Sự (Human Resources): Upload cho ALL hoặc phòng ban Human Resources.
     * - Trưởng phòng chức năng (Department Head): CHỈ được upload cho chính phòng ban của mình.
     * - Nhân viên thường: Không có quyền upload/chỉnh sửa tài liệu.
     */
    private String validateAndAuthorizeDepartmentScope(TokenPayload currentUser, String requestedDepartments) {
        if (currentUser == null) {
            throw new AccessDeniedException("Yêu cầu đăng nhập trước khi thực hiện thao tác!");
        }

        String userDept = currentUser.getDepartment();
        String userJob = currentUser.getJob() != null ? currentUser.getJob() : "";

        boolean isExecutive = "Executive Leadership".equalsIgnoreCase(userDept)
                || userJob.contains("CEO") || userJob.contains("Director") || userJob.contains("Chairman");
        boolean isSysAdmin = ("Information Technology".equalsIgnoreCase(userDept) || "IT".equalsIgnoreCase(userDept))
                && (userJob.contains("System Administrator") || userJob.contains("Admin"));
        boolean isHR = "Human Resources".equalsIgnoreCase(userDept);
        boolean isDeptHead = userJob.startsWith("Department Head")
                || userJob.contains("Head") || userJob.contains("Manager") || userJob.contains("Trưởng");

        if (!isExecutive && !isSysAdmin && !isHR && !isDeptHead) {
            // Grant DOCUMENT_UPLOAD: nhân viên thường được đăng nhưng CHỈ cho chính phòng mình (least privilege).
            if (currentUser.getUserId() != null
                    && permissionService.hasPermission(currentUser.getUserId(), PermissionKey.DOCUMENT_UPLOAD)) {
                String officialDept = DepartmentName.fromString(userDept);
                if (officialDept == null) {
                    throw new AccessDeniedException("Phòng ban của bạn (" + userDept + ") không hợp lệ trong hệ thống!");
                }
                return officialDept;
            }
            throw new AccessDeniedException("Bạn không có quyền đăng tải hoặc quản lý tài liệu quy chế!");
        }

        // Trường hợp Trưởng phòng chức năng (không phải HR, không phải Executive/Admin)
        if (isDeptHead && !isExecutive && !isSysAdmin && !isHR) {
            String officialDept = DepartmentName.fromString(userDept);
            if (officialDept == null) {
                throw new AccessDeniedException("Phòng ban của bạn (" + userDept + ") không hợp lệ trong hệ thống!");
            }

            if (requestedDepartments != null && !requestedDepartments.isBlank()) {
                String[] parts = requestedDepartments.split(",");
                for (String part : parts) {
                    String trimmed = part.trim();
                    if (trimmed.equalsIgnoreCase("ALL") || !trimmed.equalsIgnoreCase(userDept)) {
                        throw new AccessDeniedException("Trưởng phòng chỉ có quyền đăng tài liệu nội bộ cho chính phòng ban của mình (" + officialDept + "), không được chọn 'ALL' hoặc phòng ban khác!");
                    }
                }
            }
            return officialDept;
        }

        // Trường hợp Nhân sự (HR): được chọn đa phòng ban (mở rộng ngang Ban Giám Đốc)
        if (isHR && !isExecutive && !isSysAdmin) {
            if (requestedDepartments == null || requestedDepartments.isBlank()) {
                return DepartmentName.ALL.getValue();
            }
            String[] parts = requestedDepartments.split(",");
            List<String> validList = new ArrayList<>();
            for (String part : parts) {
                String trimmed = part.trim();
                if (!DepartmentName.isValid(trimmed)) {
                    throw new IllegalArgumentException("Tên phòng ban không hợp lệ: " + trimmed);
                }
                validList.add(DepartmentName.fromString(trimmed));
            }
            return String.join(",", validList);
        }

        // Trường hợp Ban Giám Đốc (Executive Leadership) hoặc IT Admin: Toàn quyền
        if (requestedDepartments == null || requestedDepartments.isBlank()) {
            return DepartmentName.ALL.getValue();
        }

        String[] parts = requestedDepartments.split(",");
        List<String> validList = new ArrayList<>();
        for (String part : parts) {
            String trimmed = part.trim();
            if (!DepartmentName.isValid(trimmed)) {
                throw new IllegalArgumentException("Tên phòng ban không hợp lệ: " + trimmed);
            }
            validList.add(DepartmentName.fromString(trimmed));
        }
        return String.join(",", validList);
    }
}
