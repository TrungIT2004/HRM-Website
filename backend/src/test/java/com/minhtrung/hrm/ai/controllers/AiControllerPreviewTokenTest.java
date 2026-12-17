package com.minhtrung.hrm.ai.controllers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.test.util.ReflectionTestUtils;

import com.minhtrung.hrm.ai.services.AiServiceClient;
import com.minhtrung.hrm.auth.dtos.internals.TokenPayload;
import com.minhtrung.hrm.common.context.RequestContext;
import com.minhtrung.hrm.common.context.RequestContextHolder;
import com.minhtrung.hrm.permissions.services.PermissionService;

class AiControllerPreviewTokenTest {

    private static final String DOC_ID = "doc-1";

    private AiServiceClient aiServiceClient;
    private AiController controller;

    @BeforeEach
    void setUp() {
        aiServiceClient = mock(AiServiceClient.class);
        controller = new AiController(aiServiceClient, mock(PermissionService.class));
        ReflectionTestUtils.setField(controller, "previewTokenSecret", "unit-test-secret");
        RequestContextHolder.set(RequestContext.builder()
                .tokenPayload(TokenPayload.builder()
                        .userId(UUID.randomUUID())
                        .fullName("Nguyen Van A")
                        .department("IT")
                        .job("Developer")
                        .build())
                .build());
        when(aiServiceClient.getDocumentDetail(DOC_ID)).thenReturn(Map.of("uploaded_by", "Someone Else"));
    }

    @AfterEach
    void tearDown() {
        RequestContextHolder.clear();
    }

    @Test
    void previewTokenCarriesNormalizedDepartmentToDownload() {
        when(aiServiceClient.downloadDocument(eq(DOC_ID), eq("Information Technology")))
                .thenReturn(ResponseEntity.ok(new byte[]{1, 2}));

        String token = issueToken(DOC_ID);
        ResponseEntity<byte[]> response = controller.publicDownloadDocument(DOC_ID, token);

        assertEquals(200, response.getStatusCode().value());
        verify(aiServiceClient).downloadDocument(DOC_ID, "Information Technology");
    }

    @Test
    void tokenForAnotherDocumentIsRejected() {
        String token = issueToken(DOC_ID);

        assertThrows(AccessDeniedException.class, () -> controller.publicDownloadDocument("doc-2", token));
        verify(aiServiceClient, never()).downloadDocument(eq("doc-2"), any());
    }

    @Test
    void tamperedOrMissingTokenIsRejected() {
        String token = issueToken(DOC_ID);

        assertThrows(AccessDeniedException.class, () -> controller.publicDownloadDocument(DOC_ID, "garbage"));
        assertThrows(AccessDeniedException.class, () -> controller.publicDownloadDocument(DOC_ID, token + "x"));
        assertThrows(AccessDeniedException.class, () -> controller.publicDownloadDocument(DOC_ID, null));
    }

    @Test
    void ownerPreviewTokenBypassesDepartmentFilter() {
        when(aiServiceClient.getDocumentDetail(DOC_ID)).thenReturn(Map.of("uploaded_by", "Nguyen Van A"));
        when(aiServiceClient.downloadDocument(eq(DOC_ID), isNull())).thenReturn(ResponseEntity.ok(new byte[]{1}));

        String token = issueToken(DOC_ID);
        controller.publicDownloadDocument(DOC_ID, token);

        verify(aiServiceClient).downloadDocument(eq(DOC_ID), isNull());
    }

    @SuppressWarnings("unchecked")
    private String issueToken(String documentId) {
        ResponseEntity<Map<String, Object>> response = controller.getDocumentPreviewToken(documentId);
        String downloadUrl = (String) response.getBody().get("downloadUrl");
        assertTrue(downloadUrl.startsWith("/api/ai/public/documents/" + documentId + "/download?token="), downloadUrl);
        return downloadUrl.substring(downloadUrl.indexOf("token=") + "token=".length());
    }
}
