package com.minhtrung.hrm.documents.services;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.web.multipart.MultipartFile;

import com.minhtrung.hrm.documents.dtos.requests.UpsertDocumentRequest;
import com.minhtrung.hrm.documents.dtos.responses.DocumentResponse;
import com.minhtrung.hrm.documents.entities.Document;
import com.minhtrung.hrm.documents.enums.DocumentCategory;
import com.minhtrung.hrm.documents.enums.DocumentErrorCode;
import com.minhtrung.hrm.documents.exceptions.DocumentException;
import com.minhtrung.hrm.documents.repositories.DocumentRepository;
import com.minhtrung.hrm.permissions.enums.PermissionKey;
import com.minhtrung.hrm.permissions.services.PermissionService;
import com.minhtrung.hrm.services.PhotoStorageService;

class DocumentServiceTest {

    private static final UUID USER_ID = UUID.fromString("12345678-1234-1234-1234-1234567890ab");
    private static final String DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

    private DocumentRepository documentRepository;
    private PhotoStorageService photoStorageService;
    private PermissionService permissionService;
    private DocumentService documentService;

    @BeforeEach
    void setUp() {
        documentRepository = mock(DocumentRepository.class);
        photoStorageService = mock(PhotoStorageService.class);
        permissionService = mock(PermissionService.class);
        documentService = new DocumentService(documentRepository, photoStorageService, permissionService);
        when(permissionService.hasPermission(USER_ID, PermissionKey.DOCUMENT_UPLOAD)).thenReturn(true);
        when(documentRepository.save(any(Document.class))).thenAnswer(invocation -> invocation.getArgument(0));
    }

    @Test
    void uploadStoresInFormsBucketAndBuildsPublicS3Url() {
        when(photoStorageService.store(any(MultipartFile.class), eq("forms"), eq("MEETING"),
                eq("Mau don.docx"), any(LocalDate.class), any(LocalTime.class), eq("12345678"), eq("HR User")))
                .thenReturn("MEETING/mau_don_abcd.docx");

        DocumentResponse response = documentService.upload(docx("Mau don.docx"), meta(), USER_ID, "HR User");

        assertEquals("/s3/don-cong-ty/MEETING/mau_don_abcd.docx", response.getFileUrl());
        assertEquals("MEETING/mau_don_abcd.docx", response.getS3ObjectKey());
        assertEquals("don-cong-ty", response.getS3Bucket());
        assertEquals("MEETING/mau_don_abcd.docx", response.getS3ObjectKey());
    }

    @Test
    void uploadRejectsUnsupportedExtensionBeforeStorage() {
        MultipartFile exe = new MockMultipartFile("file", "virus.exe", "application/octet-stream", new byte[]{1});

        DocumentException ex = assertThrows(DocumentException.class,
                () -> documentService.upload(exe, meta(), USER_ID, "HR User"));

        assertEquals(DocumentErrorCode.INVALID_FILE_TYPE, ex.getErrorCode());
        verifyNoInteractions(photoStorageService);
    }

    @Test
    void uploadRejectsEmptyFileBeforeStorage() {
        MultipartFile empty = new MockMultipartFile("file", "Mau don.docx", DOCX_TYPE, new byte[0]);

        assertThrows(DocumentException.class, () -> documentService.upload(empty, meta(), USER_ID, "HR User"));
        verifyNoInteractions(photoStorageService);
    }

    @Test
    void updateReplacesOldS3ObjectAndFileUrl() {
        UUID docId = UUID.randomUUID();
        Document doc = existingDocument(docId, "MEETING/old_abcd.docx");
        when(documentRepository.findByDocumentIdAndIsActiveTrue(docId)).thenReturn(Optional.of(doc));
        when(photoStorageService.store(any(MultipartFile.class), eq("forms"), eq("MEETING"),
                eq("Mau moi.docx"), any(LocalDate.class), any(LocalTime.class), eq("12345678"), eq("HR User")))
                .thenReturn("MEETING/new_moi_efgh.docx");

        DocumentResponse response = documentService.update(docId, docx("Mau moi.docx"), meta(), USER_ID);

        verify(photoStorageService).delete("forms", "MEETING/old_abcd.docx");
        assertEquals("/s3/don-cong-ty/MEETING/new_moi_efgh.docx", response.getFileUrl());
        assertEquals("MEETING/new_moi_efgh.docx", response.getS3ObjectKey());
        assertEquals("don-cong-ty", response.getS3Bucket());
    }

    @Test
    void updateRejectsInvalidReplacementAndKeepsOldObject() {
        UUID docId = UUID.randomUUID();
        Document doc = existingDocument(docId, "MEETING/old_abcd.docx");
        when(documentRepository.findByDocumentIdAndIsActiveTrue(docId)).thenReturn(Optional.of(doc));
        MultipartFile exe = new MockMultipartFile("file", "virus.exe", "application/octet-stream", new byte[]{1});

        assertThrows(DocumentException.class, () -> documentService.update(docId, exe, meta(), USER_ID));

        verify(photoStorageService, never()).delete(any(), any());
        assertEquals("MEETING/old_abcd.docx", doc.getS3ObjectKey());
    }

    private static UpsertDocumentRequest meta() {
        UpsertDocumentRequest req = new UpsertDocumentRequest();
        req.setDocumentTitle("Mau don");
        req.setCategory(DocumentCategory.MEETING);
        return req;
    }

    private static MultipartFile docx(String filename) {
        return new MockMultipartFile("file", filename, DOCX_TYPE, new byte[]{1, 2, 3});
    }

    private static Document existingDocument(UUID id, String s3Key) {
        Document doc = new Document();
        doc.setDocumentId(id);
        doc.setCategory(DocumentCategory.MEETING);
        doc.setDocumentName("Mau cu.docx");
        doc.setDocumentTitle("Mau cu");
        doc.setFileUrl("/s3/don-cong-ty/" + s3Key);
        doc.setFilePath(s3Key);
        doc.setUploaderName("HR User");
        doc.setS3ObjectKey(s3Key);
        doc.setS3Bucket("don-cong-ty");
        doc.setIsActive(true);
        return doc;
    }
}
