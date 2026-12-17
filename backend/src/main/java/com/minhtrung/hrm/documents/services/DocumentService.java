package com.minhtrung.hrm.documents.services;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.util.UriUtils;

import com.minhtrung.hrm.documents.dtos.requests.UpsertDocumentRequest;
import com.minhtrung.hrm.documents.dtos.responses.DocumentResponse;
import com.minhtrung.hrm.documents.entities.Document;
import com.minhtrung.hrm.documents.enums.DocumentCategory;
import com.minhtrung.hrm.documents.enums.DocumentErrorCode;
import com.minhtrung.hrm.documents.enums.DocumentFileType;
import com.minhtrung.hrm.documents.exceptions.DocumentException;
import com.minhtrung.hrm.documents.repositories.DocumentRepository;
import com.minhtrung.hrm.permissions.enums.PermissionKey;
import com.minhtrung.hrm.permissions.services.PermissionService;
import com.minhtrung.hrm.services.PhotoStorageService;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class DocumentService {

    private static final long MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB (increased for S3)
    private static final String FORMS_BUCKET_TYPE = "forms";
    private static final String FORMS_BUCKET = "don-cong-ty";

    private final DocumentRepository documentRepository;
    private final PhotoStorageService photoStorageService;
    private final PermissionService permissionService;

    @Transactional(readOnly = true)
    public List<DocumentResponse> list(DocumentCategory category) {
        List<Document> docs = category == null
                ? documentRepository.findByIsActiveTrueOrderByCreatedAtDesc()
                : documentRepository.findByIsActiveTrueAndCategoryOrderByCreatedAtDesc(category);
        return docs.stream().map(DocumentResponse::from).toList();
    }

    @Transactional(readOnly = true)
    public DocumentResponse get(UUID documentId) {
        return DocumentResponse.from(findActive(documentId));
    }

    /**
     * Presigned URL (TTL tuỳ chọn) cho file mẫu đơn đang lưu trên S3; null nếu không có key hoặc chưa cấu hình bucket.
     */
    @Transactional(readOnly = true)
    public String getPresignedUrl(UUID documentId, int expirationSeconds) {
        Document doc = findActive(documentId);
        if (doc.getS3ObjectKey() == null) {
            return null;
        }
        return photoStorageService.resolveWithTTL(FORMS_BUCKET_TYPE, doc.getS3ObjectKey(), Duration.ofSeconds(expirationSeconds));
    }

    @Transactional
    public DocumentResponse upload(MultipartFile file, UpsertDocumentRequest meta, UUID uploaderId, String uploaderName) {
        requireManage(uploaderId);
        DocumentFileType fileType = validateFile(file);

        // Store in S3 (forms bucket) with category as prefix
        String s3Key = photoStorageService.store(
            file,
            FORMS_BUCKET_TYPE,
            meta.getCategory().name(),            // prefix = category (HANDOVER, MEETING, etc.)
            file.getOriginalFilename(),           // baseName
            LocalDate.now(),
            LocalTime.now(),
            uploaderId.toString().substring(0, 8), // employeeCode from UUID
            uploaderName
        );

        boolean inS3 = isS3Key(s3Key);
        String fileUrl = inS3
                ? formPublicUrl(s3Key)
                : (s3Key != null ? s3Key : "/uploads/templates/" + file.getOriginalFilename());
        String filePath = inS3
                ? s3Key
                : (s3Key != null ? s3Key.replace("/uploads/", "") : "templates/" + file.getOriginalFilename());
        String s3Bucket = inS3 ? FORMS_BUCKET : null;
        if (inS3) {
            log.info("Document uploaded to S3: {}/{}", s3Bucket, s3Key);
        } else {
            log.info("Document stored locally: {}", filePath);
        }

        Document saved = documentRepository.save(Document.builder()
                .category(meta.getCategory())
                .documentName(file.getOriginalFilename())
                .documentTitle(meta.getDocumentTitle().trim())
                .fileUrl(fileUrl)
                .filePath(filePath)
                .fileType(fileType)
                .fileSize(file.getSize())
                .summary(meta.getSummary())
                .uploaderId(uploaderId)
                .uploaderName(uploaderName)
                .s3ObjectKey(inS3 ? s3Key : null)
                .s3Bucket(s3Bucket)
                .build());
        return DocumentResponse.from(saved);
    }

    @Transactional
    public DocumentResponse update(UUID documentId, MultipartFile file, UpsertDocumentRequest meta, UUID userId) {
        requireManage(userId);
        Document doc = findActive(documentId);
        doc.setDocumentTitle(meta.getDocumentTitle().trim());
        doc.setCategory(meta.getCategory());
        doc.setSummary(meta.getSummary());

        if (file != null && !file.isEmpty()) {
            DocumentFileType fileType = validateFile(file);
            String oldS3Key = doc.getS3ObjectKey();

            // Store new file first, then delete old object so a failed upload keeps the previous file
            String s3Key = photoStorageService.store(
                file,
                FORMS_BUCKET_TYPE,
                meta.getCategory().name(),
                file.getOriginalFilename(),
                LocalDate.now(),
                LocalTime.now(),
                userId.toString().substring(0, 8),
                doc.getUploaderName()
            );

            boolean inS3 = isS3Key(s3Key);
            if (oldS3Key != null && !oldS3Key.equals(s3Key)) {
                photoStorageService.delete(FORMS_BUCKET_TYPE, oldS3Key);
            }
            String fileUrl = inS3
                    ? formPublicUrl(s3Key)
                    : (s3Key != null ? s3Key : "/uploads/templates/" + file.getOriginalFilename());
            String filePath = inS3
                    ? s3Key
                    : (s3Key != null ? s3Key.replace("/uploads/", "") : "templates/" + file.getOriginalFilename());

            doc.setDocumentName(file.getOriginalFilename());
            doc.setFileUrl(fileUrl);
            doc.setFilePath(filePath);
            doc.setFileType(fileType);
            doc.setFileSize(file.getSize());
            doc.setS3ObjectKey(inS3 ? s3Key : null);
            doc.setS3Bucket(inS3 ? FORMS_BUCKET : null);
        }
        return DocumentResponse.from(documentRepository.save(doc));
    }

    @Transactional
    public void delete(UUID documentId, UUID userId) {
        requireManage(userId);
        Document doc = findActive(documentId);

        // ponytail: soft-delete, giữ file trên đĩa/S3 để link cũ không gãy — xóa cứng khi chính sách lưu trữ yêu cầu
        doc.setIsActive(false);
        documentRepository.save(doc);
    }

    private Document findActive(UUID documentId) {
        return documentRepository.findByDocumentIdAndIsActiveTrue(documentId)
                .orElseThrow(() -> new DocumentException(DocumentErrorCode.DOCUMENT_NOT_FOUND, "Không tìm thấy mẫu đơn"));
    }

    private DocumentFileType validateFile(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new DocumentException(DocumentErrorCode.INVALID_FILE_TYPE, "Vui lòng chọn tệp");
        }
        if (file.getSize() > MAX_FILE_SIZE) {
            throw new DocumentException(DocumentErrorCode.FILE_TOO_LARGE, "Tệp vượt quá 50 MB");
        }
        DocumentFileType fileType = DocumentFileType.fromFilename(file.getOriginalFilename());
        if (fileType == null) {
            throw new DocumentException(DocumentErrorCode.INVALID_FILE_TYPE, "Định dạng tệp không hỗ trợ");
        }
        return fileType;
    }

    private static boolean isS3Key(String reference) {
        return reference != null && !reference.startsWith("/uploads/");
    }

    private static String formPublicUrl(String s3Key) {
        return "/s3/" + FORMS_BUCKET + "/" + UriUtils.encodePath(s3Key, StandardCharsets.UTF_8);
    }

    // ponytail: chỉ xét grant DOCUMENT_UPLOAD (HR/Exec/SysAdmin đã được backfill).
    // Trưởng phòng thường cần thì admin tick thêm ở /admin — không hardcode dept/job ở đây.
    private void requireManage(UUID userId) {
        if (userId == null) {
            throw new DocumentException(DocumentErrorCode.UNAUTHORIZED_ACTION, "Yêu cầu đăng nhập trước khi thực hiện thao tác!");
        }
        if (permissionService.hasPermission(userId, PermissionKey.DOCUMENT_UPLOAD)) return;
        throw new DocumentException(DocumentErrorCode.UNAUTHORIZED_ACTION, "Bạn không có quyền đăng tải mẫu đơn!");
    }
}
