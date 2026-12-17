package com.minhtrung.hrm.services;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;

import java.io.InputStream;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/**
 * Luu file len S3-compatible bucket (RustFS local / R2 production) voi fallback dia local.
 * Reference ben duoc luu vao DB la object key (bucket) hoac /uploads/... (local).
 * Ho tro nhieu bucket: attendance, documents, forms, avatars.
 */
@Service
@Slf4j
public class PhotoStorageService {

    private static final String LOCAL_PREFIX = "/uploads/";
    private static final Duration URL_TTL = Duration.ofMinutes(15);

    // Bucket-specific configurations
    private static final String BUCKET_ATTENDANCE = "diem-danh-khuon-mat";
    private static final String BUCKET_DOCUMENTS = "tai-lieu-doanh-nghiep";
    private static final String BUCKET_FORMS = "don-cong-ty";
    private static final String BUCKET_AVATARS = "avatar";

    // Allowed content types per bucket type
    private static final Set<String> ALLOWED_IMAGE_TYPES = Set.of("image/jpeg", "image/png", "image/webp");
    private static final Set<String> ALLOWED_DOCUMENT_TYPES = Set.of(
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-powerpoint",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "text/csv"
    );
    private static final long MAX_IMAGE_SIZE = 5L * 1024 * 1024;
    private static final long MAX_DOCUMENT_SIZE = 50L * 1024 * 1024;

    // Attendance-specific folder names (Vietnamese, no spaces)
    private static final String FOLDER_REGULAR = "ngay-lam-viec";
    private static final String FOLDER_OVERTIME = "ngay-tang-ca";
    private static final String[] MONTH_NAMES_VI = {"", "thang_1", "thang_2", "thang_3", "thang_4", "thang_5", "thang_6",
            "thang_7", "thang_8", "thang_9", "thang_10", "thang_11", "thang_12"};
    // index = java.time.DayOfWeek.getValue(): 1 = Thứ 2 … 7 = Chủ Nhật
    private static final String[] DAY_OF_WEEK_VI = {"", "thu_2_ngay_", "thu_3_ngay_", "thu_4_ngay_", "thu_5_ngay_", "thu_6_ngay_", "thu_7_ngay_", "chu_nhat_ngay_"};

    private final Path localRoot;
    private final String attendanceBucketName;
    private final String documentsBucketName;
    private final String formsBucketName;
    private final String avatarsBucketName;
    private final S3Client s3;
    private final S3Presigner presigner;
    private final String publicDomain;

    // For tests
    public PhotoStorageService(Path localRoot, String attendanceBucketName, String documentsBucketName,
                               String formsBucketName, String avatarsBucketName,
                               S3Client s3, S3Presigner presigner, String publicDomain) {
        this.localRoot = localRoot;
        this.attendanceBucketName = attendanceBucketName;
        this.documentsBucketName = documentsBucketName;
        this.formsBucketName = formsBucketName;
        this.avatarsBucketName = avatarsBucketName;
        this.s3 = s3;
        this.presigner = presigner;
        this.publicDomain = publicDomain;
    }

    @Autowired
    public PhotoStorageService(
            @Value("${file.upload-dir}") String uploadDir,
            @Value("${r2.endpoint:}") String endpoint,
            @Value("${r2.bucket-name.attendance:}") String attendanceBucketName,
            @Value("${r2.bucket-name.documents:}") String documentsBucketName,
            @Value("${r2.bucket-name.forms:}") String formsBucketName,
            @Value("${r2.bucket-name.avatars:}") String avatarsBucketName,
            @Value("${r2.access-key-id:}") String accessKeyId,
            @Value("${r2.secret-access-key:}") String secretAccessKey,
            @Value("${r2.region:auto}") String region,
            @Value("${app.public-domain:}") String publicDomain) {
        this(Paths.get(uploadDir).toAbsolutePath().normalize(),
                attendanceBucketName, documentsBucketName, formsBucketName, avatarsBucketName,
                isBlank(endpoint) ? null : buildClient(endpoint, region, accessKeyId, secretAccessKey),
                isBlank(endpoint) ? null : buildPresigner(endpoint, region, accessKeyId, secretAccessKey),
                publicDomain);
    }

    /**
     * Store a file to the specified bucket type.
     * 
     * @param file          The file to store
     * @param bucketType    One of: "attendance", "documents", "forms", "avatars"
     * @param prefix        Folder prefix within bucket (e.g., "attendance", "overtime", "contracts", "leave", etc.)
     * @param baseName      Base filename without extension
     * @param date          Date for folder structure (optional for non-attendance)
     * @param time          Time for filename (optional for non-attendance)
     * @param employeeCode  Employee code for folder structure
     * @param fullName      Employee full name for folder structure
     * @return Object key (S3) or local path (/uploads/...), or null if both fail
     */
    public String store(MultipartFile file, String bucketType, String prefix, String baseName,
                        LocalDate date, LocalTime time, String employeeCode, String fullName) {
        BucketConfig config = getBucketConfig(bucketType);
        validate(file, config);
        
        String bucketName = getBucketName(bucketType);
        String objectKey = buildObjectKey(bucketType, prefix, baseName, date, time, employeeCode, fullName,
                extensionFromContentType(file.getContentType()));
        
        if (bucketEnabled(bucketName)) {
            try {
                s3.putObject(PutObjectRequest.builder()
                                .bucket(bucketName)
                                .key(objectKey)
                                .contentType(file.getContentType())
                                .build(),
                        RequestBody.fromInputStream(file.getInputStream(), file.getSize()));
                return objectKey;
            } catch (Exception e) {
                log.warn("File upload to bucket '{}' failed, falling back to local disk: {}", bucketName, e.getMessage());
            }
        }
        
        // Local fallback uses the exact same object key as S3 would
        try {
            Path target = localRoot.resolve(config.localBucketName).resolve(objectKey).normalize();
            Files.createDirectories(target.getParent());
            try (InputStream in = file.getInputStream()) {
                Files.copy(in, target, StandardCopyOption.REPLACE_EXISTING);
            }
            return LOCAL_PREFIX + config.localBucketName + "/" + objectKey;
        } catch (Exception e) {
            log.warn("File could not be stored on local disk either: {}", e.getMessage());
            return null;
        }
    }

    /**
     * Xoá object khỏi bucket (không làm gì với bản local — local fallback giữ nguyên).
     */
    public void delete(String bucketType, String reference) {
        if (isBlank(reference) || reference.startsWith(LOCAL_PREFIX)) {
            return;
        }
        String bucketName = getBucketName(bucketType);
        if (!bucketEnabled(bucketName)) {
            return;
        }
        try {
            s3.deleteObject(DeleteObjectRequest.builder().bucket(bucketName).key(reference).build());
        } catch (Exception e) {
            log.warn("Could not delete file {} from bucket {}: {}", reference, bucketName, e.getMessage());
        }
    }

    /**
     * Resolve a stored reference to a presigned URL (for S3) or local path.
     * Attendance photos are always returned as short-lived presigned GET URLs (biometric data,
     * bucket must not be public-read). When app.public-domain is set, other buckets return a
     * public URL through Nginx (/s3/<bucket>/<key>).
     */
    public String resolve(String bucketType, String reference) {
        if (isBlank(reference)) {
            return null;
        }
        if (reference.startsWith(LOCAL_PREFIX)) {
            return reference;
        }
        String bucketName = getBucketName(bucketType);
        if (!isBlank(publicDomain) && !"attendance".equals(bucketType)) {
            return "%s/s3/%s/%s".formatted(publicDomain, bucketName, reference);
        }
        if (presigner == null) {
            log.warn("File {} needs a presigned URL but no bucket is configured", reference);
            return null;
        }
        try {
            return presigner.presignGetObject(GetObjectPresignRequest.builder()
                            .signatureDuration(URL_TTL)
                            .getObjectRequest(r -> r.bucket(bucketName).key(reference))
                            .build())
                    .url().toString();
        } catch (Exception e) {
            log.warn("Could not presign file {} from bucket {}: {}", reference, bucketName, e.getMessage());
            return null;
        }
    }

    /**
     * Generate a presigned URL with custom TTL (for Google Doc Viewer, longer TTL needed)
     */
    public String resolveWithTTL(String bucketType, String reference, Duration ttl) {
        if (isBlank(reference)) {
            return null;
        }
        if (reference.startsWith(LOCAL_PREFIX)) {
            return reference;
        }
        String bucketName = getBucketName(bucketType);
        if (presigner == null) {
            log.warn("File {} needs a presigned URL but no bucket is configured", reference);
            return null;
        }
        try {
            return presigner.presignGetObject(GetObjectPresignRequest.builder()
                            .signatureDuration(ttl)
                            .getObjectRequest(r -> r.bucket(bucketName).key(reference))
                            .build())
                    .url().toString();
        } catch (Exception e) {
            log.warn("Could not presign file {} from bucket {}: {}", reference, bucketName, e.getMessage());
            return null;
        }
    }

    private void validate(MultipartFile file, BucketConfig config) {
        if (file == null || file.isEmpty()) {
            throw new PhotoStorageException("File is missing");
        }
        String contentType = file.getContentType();
        if (contentType == null || !config.allowedTypes.contains(contentType.toLowerCase(Locale.ROOT))) {
            throw new PhotoStorageException("Unsupported content type for " + config.type + ": " + contentType);
        }
        if (file.getSize() > config.maxSize) {
            throw new PhotoStorageException("File exceeds " + (config.maxSize / (1024 * 1024)) + " MB");
        }
    }

    private String getBucketName(String bucketType) {
        return switch (bucketType) {
            case "attendance" -> attendanceBucketName;
            case "documents" -> documentsBucketName;
            case "forms" -> formsBucketName;
            case "avatars" -> avatarsBucketName;
            default -> throw new IllegalArgumentException("Unknown bucket type: " + bucketType);
        };
    }

    private BucketConfig getBucketConfig(String bucketType) {
        return switch (bucketType) {
            case "attendance" -> new BucketConfig("attendance", BUCKET_ATTENDANCE, ALLOWED_IMAGE_TYPES, MAX_IMAGE_SIZE);
            case "documents" -> new BucketConfig("documents", BUCKET_DOCUMENTS, ALLOWED_DOCUMENT_TYPES, MAX_DOCUMENT_SIZE);
            case "forms" -> new BucketConfig("forms", BUCKET_FORMS, ALLOWED_DOCUMENT_TYPES, MAX_DOCUMENT_SIZE);
            case "avatars" -> new BucketConfig("avatars", BUCKET_AVATARS, ALLOWED_IMAGE_TYPES, MAX_IMAGE_SIZE);
            default -> throw new IllegalArgumentException("Unknown bucket type: " + bucketType);
        };
    }

    private boolean bucketEnabled(String bucketName) {
        return s3 != null && !isBlank(bucketName);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }

    /**
     * Convert Vietnamese text to ASCII (remove diacritics, replace spaces with underscore)
     */
    private static String toAscii(String text) {
        if (text == null) return "";
        String normalized = java.text.Normalizer.normalize(text, java.text.Normalizer.Form.NFD);
        String ascii = normalized.replaceAll("\\p{Mn}", ""); // Remove diacritics
        ascii = ascii.replace("Đ", "D").replace("đ", "d");
        ascii = ascii.replaceAll("\\s+", "_"); // Replace spaces with underscore
        return ascii.toLowerCase(Locale.ROOT);
    }

    /**
     * Build object key based on bucket type.
     * Attendance: ngay-lam-viec|ngay-tang-ca/nam_YYYY/thang_MM/thu_X_ngay_DD/EMP001_TenNV/vao|ra_HH_mm_ss.jpg
     * Documents/Forms: category/filename (no date folders)
     * Avatars: EMP001_Hoang-Le-Minh-Trung.jpg (flat structure)
     */
    private String buildObjectKey(String bucketType, String prefix, String baseName,
                                  LocalDate date, LocalTime time, String employeeCode, String fullName,
                                  String contentTypeExt) {
        String uuid8 = UUID.randomUUID().toString().substring(0, 8);
        String ext = getExtension(baseName);
        if (ext.isEmpty()) {
            ext = contentTypeExt;
        }
        String fileName = (baseName.contains(".") ? baseName.substring(0, baseName.lastIndexOf('.')) : baseName) + "_" + uuid8 + (ext.isEmpty() ? "" : "." + ext);
        
        return switch (bucketType) {
            case "attendance" -> buildAttendanceKey(prefix, baseName, uuid8, ext, date, time, employeeCode, fullName);
            case "documents", "forms" -> buildDocumentKey(prefix, fileName, date);
            case "avatars" -> buildAvatarKey(employeeCode, fullName, fileName);
            default -> throw new IllegalArgumentException("Unknown bucket type: " + bucketType);
        };
    }

    private String buildAttendanceKey(String prefix, String baseName, String uuid8, String ext, LocalDate date, LocalTime time,
                                      String employeeCode, String fullName) {
        String yearFolder = "nam_" + date.getYear();
        String monthFolder = MONTH_NAMES_VI[date.getMonthValue()];
        String dayOfWeekFolder = DAY_OF_WEEK_VI[date.getDayOfWeek().getValue()] + date.getDayOfMonth();
        String empFolder = employeeCode + "_" + toAscii(fullName);
        
        String mainFolder = "attendance".equals(prefix) ? FOLDER_REGULAR : FOLDER_OVERTIME;
        String timeStr = time.format(DateTimeFormatter.ofPattern("HH_mm_ss"));
        String actionFolder = baseName.contains("_in") ? "vao" : "ra";
        String safeExt = ext.isEmpty() ? "jpg" : ext;
        String finalFileName = actionFolder + "_" + timeStr + "_" + uuid8 + "." + safeExt;
        
        return "%s/%s/%s/%s/%s/%s".formatted(mainFolder, yearFolder, monthFolder, dayOfWeekFolder, empFolder, finalFileName);
    }

    private static String extensionFromContentType(String contentType) {
        if (contentType == null) {
            return "";
        }
        return switch (contentType.toLowerCase(Locale.ROOT)) {
            case "image/jpeg" -> "jpg";
            case "image/png" -> "png";
            case "image/webp" -> "webp";
            default -> "";
        };
    }

    private String buildDocumentKey(String prefix, String fileName, LocalDate date) {
        // Structure: prefix/filename (no date folders)
        // prefix is the category (HANDOVER, MEETING, etc.)
        return "%s/%s".formatted(prefix, fileName);
    }

    private String buildAvatarKey(String employeeCode, String fullName, String fileName) {
        // Flat structure: EMP001_Hoang-Le-Minh-Trung.jpg
        String empKey = employeeCode + "_" + toAscii(fullName);
        // Ensure extension is preserved
        String ext = getExtension(fileName);
        return empKey + (ext.isEmpty() ? "" : "." + ext);
    }

    private String getExtension(String fileName) {
        int idx = fileName.lastIndexOf('.');
        return idx > 0 ? fileName.substring(idx + 1) : "";
    }

    private static S3Client buildClient(String endpoint, String region, String accessKeyId, String secretAccessKey) {
        return S3Client.builder()
                .endpointOverride(URI.create(endpoint))
                .region(Region.of(region))
                .credentialsProvider(credentials(accessKeyId, secretAccessKey))
                .forcePathStyle(true)
                .build();
    }

    private static S3Presigner buildPresigner(String endpoint, String region, String accessKeyId, String secretAccessKey) {
        return S3Presigner.builder()
                .endpointOverride(URI.create(endpoint))
                .region(Region.of(region))
                .credentialsProvider(credentials(accessKeyId, secretAccessKey))
                .serviceConfiguration(S3Configuration.builder().pathStyleAccessEnabled(true).build())
                .build();
    }

    private static StaticCredentialsProvider credentials(String accessKeyId, String secretAccessKey) {
        return StaticCredentialsProvider.create(AwsBasicCredentials.create(accessKeyId, secretAccessKey));
    }

    private record BucketConfig(String type, String localBucketName, Set<String> allowedTypes, long maxSize) {}
}
