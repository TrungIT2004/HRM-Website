package com.minhtrung.hrm.overtime.controllers;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

import com.minhtrung.hrm.auth.dtos.internals.TokenPayload;
import com.minhtrung.hrm.auth.services.ClientInfoService;
import com.minhtrung.hrm.auth.services.JwtService;
import com.minhtrung.hrm.common.context.RequestContext;
import com.minhtrung.hrm.common.context.RequestContextHolder;
import com.minhtrung.hrm.overtime.services.OvertimeService;

import org.mockito.Mockito;

@WebMvcTest(OvertimeController.class)
@AutoConfigureMockMvc(addFilters = false)
@Import({OvertimeController.class, com.minhtrung.hrm.HrmApplication.class})
class OvertimePhotoEndpointTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private OvertimeService overtimeService;

    private UUID testUserId;

    @BeforeEach
    void setup() {
        testUserId = UUID.randomUUID();
        TokenPayload payload = TokenPayload.builder()
                .userId(testUserId)
                .email("test@example.com")
                .sessionId(UUID.randomUUID())
                .department("IT")
                .job("Developer")
                .build();
        RequestContextHolder.set(RequestContext.builder().tokenPayload(payload).build());
        Mockito.reset(overtimeService);
    }

    @Test
    void uploadOvertimePhoto_clockIn_success() throws Exception {
        String expectedUrl = "/uploads/overtime/2024/01/15/test-photo.webp";
        when(overtimeService.uploadOvertimePhoto(eq(testUserId), eq("in"), any()))
                .thenReturn(expectedUrl);

        MockMultipartFile file = new MockMultipartFile(
                "file", "test.webp", "image/webp", "test content".getBytes());

        mockMvc.perform(multipart("/api/overtime/{userId}/photo", testUserId)
                .file(file)
                .param("action", "in"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.url").value(expectedUrl));

        verify(overtimeService).uploadOvertimePhoto(eq(testUserId), eq("in"), any());
    }

    @Test
    void uploadOvertimePhoto_clockOut_success() throws Exception {
        String expectedUrl = "/uploads/overtime/2024/01/15/test-photo.webp";
        when(overtimeService.uploadOvertimePhoto(eq(testUserId), eq("out"), any()))
                .thenReturn(expectedUrl);

        MockMultipartFile file = new MockMultipartFile(
                "file", "test.webp", "image/webp", "test content".getBytes());

        mockMvc.perform(multipart("/api/overtime/{userId}/photo", testUserId)
                .file(file)
                .param("action", "out"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.url").value(expectedUrl));

        verify(overtimeService).uploadOvertimePhoto(eq(testUserId), eq("out"), any());
    }

    @Test
    void uploadOvertimePhoto_invalidAction_returnsError() throws Exception {
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.webp", "image/webp", "test content".getBytes());

        mockMvc.perform(multipart("/api/overtime/{userId}/photo", testUserId)
                .file(file)
                .param("action", "invalid"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("BAD_REQUEST"))
                .andExpect(jsonPath("$.msg").exists());
    }

    @Test
    void uploadOvertimePhoto_recordNotFound_returnsError() throws Exception {
        when(overtimeService.uploadOvertimePhoto(eq(testUserId), eq("in"), any()))
                .thenThrow(new com.minhtrung.hrm.overtime.exceptions.OvertimeException(
                        com.minhtrung.hrm.overtime.enums.OvertimeErrorCode.RECORD_NOT_FOUND,
                        "No approved OT record found for today"));

        MockMultipartFile file = new MockMultipartFile(
                "file", "test.webp", "image/webp", "test content".getBytes());

        mockMvc.perform(multipart("/api/overtime/{userId}/photo", testUserId)
                .file(file)
                .param("action", "in"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.errorCode").value("RECORD_NOT_FOUND"));

        verify(overtimeService).uploadOvertimePhoto(eq(testUserId), eq("in"), any());
    }

    @Configuration
    static class TestConfig {
        @Bean
        @Primary
        OvertimeService overtimeService() {
            return Mockito.mock(OvertimeService.class);
        }

        @Bean
        @Primary
        JwtService jwtService() {
            return Mockito.mock(JwtService.class);
        }

        @Bean
        @Primary
        ClientInfoService clientInfoService() {
            return Mockito.mock(ClientInfoService.class);
        }

        @Bean
        @Primary
        org.springframework.data.redis.core.StringRedisTemplate stringRedisTemplate() {
            return Mockito.mock(org.springframework.data.redis.core.StringRedisTemplate.class);
        }
    }
}