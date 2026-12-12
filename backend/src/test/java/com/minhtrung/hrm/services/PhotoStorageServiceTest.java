package com.minhtrung.hrm.services;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.ArgumentCaptor;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.web.multipart.MultipartFile;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectResponse;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;

class PhotoStorageServiceTest {

    private static final String BUCKET = "hrm-attendance-photos";
    private static final String KEY_PREFIX = "attendance";
    private static final String BASE_NAME = "NV001_093000_in";

    @TempDir
    Path tempDir;

    @Test
    void storesOnLocalDiskWhenBucketIsNotConfigured() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null);

        String reference = service.store(jpeg(), KEY_PREFIX, BASE_NAME);

        assertTrue(reference.startsWith("/uploads/attendance/"), reference);
        assertTrue(reference.matches("/uploads/attendance/\\d{4}/\\d{2}/\\d{2}/NV001_093000_in_[0-9a-f]{8}\\.jpg"), reference);
        assertTrue(Files.exists(tempDir.resolve(reference.substring("/uploads/".length()))));
    }

    @Test
    void storesInBucketWithoutWritingLocally() throws Exception {
        S3Client s3 = mock(S3Client.class);
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenReturn(PutObjectResponse.builder().build());
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, s3, null);

        String reference = service.store(jpeg(), KEY_PREFIX, BASE_NAME);

        ArgumentCaptor<PutObjectRequest> request = ArgumentCaptor.forClass(PutObjectRequest.class);
        verify(s3).putObject(request.capture(), any(RequestBody.class));
        assertEquals(BUCKET, request.getValue().bucket());
        assertTrue(request.getValue().key().matches("attendance/\\d{4}/\\d{2}/\\d{2}/NV001_093000_in_[0-9a-f]{8}\\.jpg"),
                request.getValue().key());
        assertFalse(request.getValue().key().startsWith("/"));
        assertEquals(request.getValue().key(), reference);
        try (Stream<Path> files = Files.walk(tempDir)) {
            assertEquals(1, files.count(), "no file should be written locally");
        }
    }

    @Test
    void fallsBackToLocalDiskWhenBucketUploadFails() {
        S3Client s3 = mock(S3Client.class);
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenThrow(SdkClientException.create("bucket down"));
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, s3, null);

        String reference = service.store(jpeg(), KEY_PREFIX, BASE_NAME);

        assertTrue(reference.startsWith("/uploads/attendance/"), reference);
        assertTrue(Files.exists(tempDir.resolve(reference.substring("/uploads/".length()))));
    }

    @Test
    void returnsNullWhenBucketAndLocalDiskBothFail() throws Exception {
        S3Client s3 = mock(S3Client.class);
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenThrow(SdkClientException.create("bucket down"));
        Path blockedRoot = Files.createFile(tempDir.resolve("blocked"));
        PhotoStorageService service = new PhotoStorageService(blockedRoot, BUCKET, s3, null);

        assertNull(service.store(jpeg(), KEY_PREFIX, BASE_NAME));
    }

    @Test
    void resolveReturnsLocalPathUnchanged() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null);

        assertEquals("/uploads/attendance/2026/12/11/a.jpg",
                service.resolve("/uploads/attendance/2026/12/11/a.jpg"));
    }

    @Test
    void resolveReturnsPresignedGetUrlForKey() {
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, mock(S3Client.class), presigner());

        String url = service.resolve("attendance/2026/12/11/NV001_093000_in_0a1b2c3d.jpg");

        assertTrue(url.startsWith("http://localhost:9000/" + BUCKET + "/attendance/"), url);
        assertTrue(url.contains("X-Amz-Signature="), url);
        assertTrue(url.contains("X-Amz-Expires=900"), url);
    }

    @Test
    void resolveReturnsNullForMissingReference() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null);

        assertNull(service.resolve(null));
        assertNull(service.resolve(" "));
    }

    @Test
    void rejectsUnsupportedContentType() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null);
        MultipartFile pdf = new MockMultipartFile("file", "cv.pdf", "application/pdf", new byte[]{1, 2, 3});

        assertThrows(IllegalArgumentException.class, () -> service.store(pdf, KEY_PREFIX, BASE_NAME));
    }

    @Test
    void rejectsFileLargerThanFiveMegabytes() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null);
        byte[] tooBig = new byte[5 * 1024 * 1024 + 1];
        MultipartFile file = new MockMultipartFile("file", "big.jpg", "image/jpeg", tooBig);

        assertThrows(IllegalArgumentException.class, () -> service.store(file, KEY_PREFIX, BASE_NAME));
    }

    private static MultipartFile jpeg() {
        return new MockMultipartFile("file", "clock_in.jpg", "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8});
    }

    private static S3Presigner presigner() {
        return S3Presigner.builder()
                .endpointOverride(java.net.URI.create("http://localhost:9000"))
                .region(Region.US_EAST_1)
                .credentialsProvider(StaticCredentialsProvider.create(AwsBasicCredentials.create("test", "test")))
                .serviceConfiguration(S3Configuration.builder().pathStyleAccessEnabled(true).build())
                .build();
    }
}
