package com.minhtrung.hrm.services;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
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
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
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
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");

        String reference = service.store(jpeg(), "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User");

        // Local filesystem uses same format as S3 (hyphens/underscores, no spaces anywhere)
        assertTrue(reference.startsWith("/uploads/diem-danh-khuon-mat/"), reference);
        assertTrue(reference.matches("/uploads/diem-danh-khuon-mat/ngay-lam-viec/nam_\\d{4}/thang_\\d{2}/thu_\\d+_ngay_\\d+/EMP001_test_user/vao_\\d{2}_\\d{2}_\\d{2}_[0-9a-f]{8}\\.jpg"), reference);
        assertTrue(Files.exists(tempDir.resolve(reference.substring("/uploads/".length()))));
    }

    @Test
    void storesInBucketWithoutWritingLocally() throws Exception {
        S3Client s3 = mock(S3Client.class);
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenReturn(PutObjectResponse.builder().build());
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null, null, s3, null, "");

        String reference = service.store(jpeg(), "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User");

        ArgumentCaptor<PutObjectRequest> request = ArgumentCaptor.forClass(PutObjectRequest.class);
        verify(s3).putObject(request.capture(), any(RequestBody.class));
        assertEquals(BUCKET, request.getValue().bucket());
        // S3 key does NOT include bucket name
        assertTrue(request.getValue().key().matches("ngay-lam-viec/nam_\\d{4}/thang_\\d{2}/thu_\\d+_ngay_\\d+/EMP001_test_user/vao_\\d{2}_\\d{2}_\\d{2}_[0-9a-f]{8}\\.jpg"),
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
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null, null, s3, null, "");

        String reference = service.store(jpeg(), "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User");

        // Falls back to local with same format
        assertTrue(reference.startsWith("/uploads/diem-danh-khuon-mat/"), reference);
        assertTrue(reference.matches("/uploads/diem-danh-khuon-mat/ngay-lam-viec/nam_\\d{4}/thang_\\d{2}/thu_\\d+_ngay_\\d+/EMP001_test_user/vao_\\d{2}_\\d{2}_\\d{2}_[0-9a-f]{8}\\.jpg"), reference);
        assertTrue(Files.exists(tempDir.resolve(reference.substring("/uploads/".length()))));
    }

    @Test
    void returnsNullWhenBucketAndLocalDiskBothFail() throws Exception {
        S3Client s3 = mock(S3Client.class);
        when(s3.putObject(any(PutObjectRequest.class), any(RequestBody.class)))
                .thenThrow(SdkClientException.create("bucket down"));
        Path blockedRoot = Files.createFile(tempDir.resolve("blocked"));
        PhotoStorageService service = new PhotoStorageService(blockedRoot, BUCKET, null, null, null, s3, null, "");

        assertNull(service.store(jpeg(), "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User"));
    }

    @Test
    void resolveReturnsLocalPathUnchanged() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");

        assertEquals("/uploads/attendance/2026/12/11/a.jpg",
                service.resolve("attendance", "/uploads/attendance/2026/12/11/a.jpg"));
    }

    @Test
    void resolveReturnsPresignedGetUrlForKey() {
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null, null, mock(S3Client.class), presigner(), "");

        String url = service.resolve("attendance", "diem-danh-khuon-mat/ngay-lam-viec/nam_2026/thang_12/thu_6_ngay_12/EMP001_test_user/vao_12_58_37.jpg");

        assertTrue(url.startsWith("http://localhost:9000/" + BUCKET + "/"), url);
        assertTrue(url.contains("X-Amz-Signature="), url);
        assertTrue(url.contains("X-Amz-Expires=900"), url);
    }

    @Test
    void resolveReturnsPublicDomainUrlWhenConfigured() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, "tai-lieu-doanh-nghiep", null,
                null, null, null, "https://workapp.com.vn");

        String url = service.resolve("documents", "contract.pdf");

        assertEquals("https://workapp.com.vn/s3/tai-lieu-doanh-nghiep/contract.pdf", url);
    }

    @Test
    void resolveAttendanceUsesPresignedUrlEvenWhenPublicDomainConfigured() {
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null,
                null, mock(S3Client.class), presigner(), "https://workapp.com.vn");

        String url = service.resolve("attendance", "ngay-lam-viec/nam_2026/a.jpg");

        assertTrue(url.startsWith("http://localhost:9000/" + BUCKET + "/"), url);
        assertTrue(url.contains("X-Amz-Signature="), url);
    }

    @Test
    void attendanceKeyUsesContentTypeExtensionAndUniqueSuffix() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");
        MultipartFile png = new MockMultipartFile("file", "clock_in.png", "image/png", new byte[]{(byte) 0x89, 0x50});

        String first = service.store(png, "attendance", "attendance", BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User");
        String second = service.store(png, "attendance", "attendance", BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User");

        assertTrue(first.matches(".*/vao_\\d{2}_\\d{2}_\\d{2}_[0-9a-f]{8}\\.png"), first);
        assertFalse(first.equals(second));
    }

    @Test
    void resolveFallsBackToPresignedUrlWhenPublicDomainEmpty() {
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null, null,
                mock(S3Client.class), presigner(), "");

        String url = service.resolve("attendance", "diem-danh-khuon-mat/ngay-lam-viec/nam_2026/thang_12/thu_6_ngay_12/EMP001_test_user/vao_12_58_37.jpg");

        assertTrue(url.startsWith("http://localhost:9000/" + BUCKET + "/"), url);
        assertTrue(url.contains("X-Amz-Signature="), url);
    }

    @Test
    void resolveReturnsNullForMissingReference() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");

        assertNull(service.resolve("attendance", null));
        assertNull(service.resolve("attendance", " "));
    }

    @Test
    void rejectsUnsupportedContentType() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");
        MultipartFile pdf = new MockMultipartFile("file", "cv.pdf", "application/pdf", new byte[]{1, 2, 3});

        assertThrows(PhotoStorageException.class, () -> service.store(pdf, "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User"));
    }

    @Test
    void rejectsFileLargerThanFiveMegabytes() {
        PhotoStorageService service = new PhotoStorageService(tempDir, null, null, null, null, null, null, "");
        byte[] tooBig = new byte[5 * 1024 * 1024 + 1];
        MultipartFile file = new MockMultipartFile("file", "big.jpg", "image/jpeg", tooBig);

        assertThrows(PhotoStorageException.class, () -> service.store(file, "attendance", KEY_PREFIX, BASE_NAME, LocalDate.now(), LocalTime.now(), "EMP001", "Test User"));
    }

    @Test
    void deleteRemovesObjectFromFormsBucket() {
        S3Client s3 = mock(S3Client.class);
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, "don-cong-ty", null, s3, null, "");

        service.delete("forms", "MEETING/mau_don_abcd.docx");

        ArgumentCaptor<DeleteObjectRequest> request = ArgumentCaptor.forClass(DeleteObjectRequest.class);
        verify(s3).deleteObject(request.capture());
        assertEquals("don-cong-ty", request.getValue().bucket());
        assertEquals("MEETING/mau_don_abcd.docx", request.getValue().key());
    }

    @Test
    void deleteIgnoresLocalReference() {
        S3Client s3 = mock(S3Client.class);
        PhotoStorageService service = new PhotoStorageService(tempDir, BUCKET, null, null, null, s3, null, "");

        service.delete("attendance", "/uploads/diem-danh-khuon-mat/ngay-lam-viec/a.jpg");

        verifyNoInteractions(s3);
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
