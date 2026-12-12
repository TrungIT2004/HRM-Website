package com.minhtrung.hrm.services;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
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
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/**
 * Luu anh cham cong/tang ca: bucket S3-compatible khi duoc cau hinh, fallback dia local theo /uploads/**.
 * Reference ben duoc luu vao DB la object key (bucket) hoac /uploads/... (local).
 */
@Service
@Slf4j
public class PhotoStorageService {

    private static final String LOCAL_PREFIX = "/uploads/";
    private static final Set<String> ALLOWED_TYPES = Set.of("image/jpeg", "image/png", "image/webp");
    private static final long MAX_SIZE = 5L * 1024 * 1024;
    private static final Duration URL_TTL = Duration.ofMinutes(15);
    private static final DateTimeFormatter DATE_PATH = DateTimeFormatter.ofPattern("yyyy/MM/dd");

    private final Path localRoot;
    private final String bucketName;
    private final S3Client s3;
    private final S3Presigner presigner;

    public PhotoStorageService(
            @Value("${file.upload-dir}") String uploadDir,
            @Value("${r2.endpoint:}") String endpoint,
            @Value("${r2.bucket-name:}") String bucketName,
            @Value("${r2.access-key-id:}") String accessKeyId,
            @Value("${r2.secret-access-key:}") String secretAccessKey,
            @Value("${r2.region:auto}") String region) {
        this(Paths.get(uploadDir).toAbsolutePath().normalize(), bucketName,
                isBlank(endpoint) ? null : buildClient(endpoint, region, accessKeyId, secretAccessKey),
                isBlank(endpoint) ? null : buildPresigner(endpoint, region, accessKeyId, secretAccessKey));
    }

    PhotoStorageService(Path localRoot, String bucketName, S3Client s3, S3Presigner presigner) {
        this.localRoot = localRoot;
        this.bucketName = bucketName;
        this.s3 = s3;
        this.presigner = presigner;
    }

    /**
     * @param baseName phan ten do noi goi dung: {employeeCode}_{HHmmss}_{in|out}
     * @return object key (bucket) hoac /uploads/... (local); null khi ca hai duong deu loi
     */
    public String store(MultipartFile file, String prefix, String baseName) {
        validate(file);
        String key = objectKey(prefix, baseName);
        if (bucketEnabled()) {
            try {
                s3.putObject(PutObjectRequest.builder()
                                .bucket(bucketName)
                                .key(key)
                                .contentType(file.getContentType())
                                .build(),
                        RequestBody.fromInputStream(file.getInputStream(), file.getSize()));
                return key;
            } catch (Exception e) {
                log.warn("Photo upload to bucket failed, falling back to local disk: {}", e.getMessage());
            }
        }
        try {
            Path target = localRoot.resolve(key).normalize();
            Files.createDirectories(target.getParent());
            try (InputStream in = file.getInputStream()) {
                Files.copy(in, target, StandardCopyOption.REPLACE_EXISTING);
            }
            return LOCAL_PREFIX + key;
        } catch (Exception e) {
            log.warn("Photo could not be stored on local disk either: {}", e.getMessage());
            return null;
        }
    }

    public String resolve(String reference) {
        if (isBlank(reference)) {
            return null;
        }
        if (reference.startsWith(LOCAL_PREFIX)) {
            return reference;
        }
        if (presigner == null) {
            log.warn("Photo {} needs a presigned URL but no bucket is configured", reference);
            return null;
        }
        try {
            return presigner.presignGetObject(GetObjectPresignRequest.builder()
                            .signatureDuration(URL_TTL)
                            .getObjectRequest(r -> r.bucket(bucketName).key(reference))
                            .build())
                    .url().toString();
        } catch (Exception e) {
            log.warn("Could not presign photo {}: {}", reference, e.getMessage());
            return null;
        }
    }

    private void validate(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException("Photo file is missing");
        }
        String contentType = file.getContentType();
        if (contentType == null || !ALLOWED_TYPES.contains(contentType.toLowerCase(Locale.ROOT))) {
            throw new IllegalArgumentException("Unsupported photo content type: " + contentType);
        }
        if (file.getSize() > MAX_SIZE) {
            throw new IllegalArgumentException("Photo exceeds 5 MB");
        }
    }

    private String objectKey(String prefix, String baseName) {
        String uuid8 = UUID.randomUUID().toString().substring(0, 8);
        return "%s/%s/%s_%s.jpg".formatted(prefix, LocalDate.now().format(DATE_PATH), baseName, uuid8);
    }

    private boolean bucketEnabled() {
        return s3 != null && !isBlank(bucketName);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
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
                // Presigner 2.25 chua co forcePathStyle, phai dat qua serviceConfiguration
                .serviceConfiguration(S3Configuration.builder().pathStyleAccessEnabled(true).build())
                .build();
    }

    private static StaticCredentialsProvider credentials(String accessKeyId, String secretAccessKey) {
        return StaticCredentialsProvider.create(AwsBasicCredentials.create(accessKeyId, secretAccessKey));
    }
}
