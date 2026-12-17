package com.minhtrung.hrm.attendance.controllers;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

import com.minhtrung.hrm.attendance.dtos.requests.AttendanceFilterRequest;
import com.minhtrung.hrm.attendance.dtos.response.HrAttendanceResponse;
import com.minhtrung.hrm.attendance.dtos.response.ManagerAttendanceResponse;
import com.minhtrung.hrm.attendance.dtos.response.StaffAttendanceResponse;
import com.minhtrung.hrm.attendance.services.AttendanceOverviewService;
import com.minhtrung.hrm.attendance.services.AttendanceService;
import com.minhtrung.hrm.auth.dtos.internals.TokenPayload;
import com.minhtrung.hrm.auth.services.ClientInfoService;
import com.minhtrung.hrm.auth.services.JwtService;
import com.minhtrung.hrm.common.context.RequestContext;
import com.minhtrung.hrm.common.context.RequestContextHolder;
import com.minhtrung.hrm.employees.dtos.internals.UserRole;
import com.minhtrung.hrm.services.PhotoStorageService;

import org.mockito.Mockito;
import org.springframework.data.redis.core.StringRedisTemplate;

@WebMvcTest(AttendanceController.class)
@AutoConfigureMockMvc(addFilters = false)
@org.springframework.context.annotation.Import({AttendanceController.class, com.minhtrung.hrm.HrmApplication.class})
class AttendancePhotoEndpointTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private AttendanceService attendanceService;

    @Autowired
    private PhotoStorageService photoStorageService;

    @Autowired
    private AttendanceOverviewService attendanceOverviewService;

    private UUID testUserId;
    private UUID testAttendanceId;

    @BeforeEach
    void setUp() {
        testUserId = UUID.randomUUID();
        testAttendanceId = UUID.randomUUID();

        // Setup RequestContext for auth (bypassed for camera endpoints)
        TokenPayload tokenPayload = TokenPayload.builder()
                .userId(testUserId)
                .email("test@example.com")
                .fullName("Test User")
                .department("Engineering")
                .job("Developer")
                .build();

        RequestContext context = RequestContext.builder()
                .tokenPayload(tokenPayload)
                .build();
        RequestContextHolder.set(context);

        // Reset mocks
        Mockito.reset(attendanceService, photoStorageService, attendanceOverviewService);
    }

    @Test
    void uploadAttendancePhoto_checkIn_returnsUrl() throws Exception {
        UUID userId = UUID.randomUUID();
        MockMultipartFile file = new MockMultipartFile("file", "clock_in.jpg", "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8});

        when(attendanceService.uploadAttendancePhoto(eq(userId), eq("in"), any())).thenReturn("http://localhost:9000/bucket/attendance/2026/12/11/NV001_093000_in_abc12345.jpg");

        mockMvc.perform(multipart("/api/attendances/{userId}/photo", userId)
                        .file(file)
                        .param("action", "in")
                        .contentType(MediaType.MULTIPART_FORM_DATA))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.url").exists())
                .andExpect(jsonPath("$.url").value(org.hamcrest.Matchers.containsString("http://localhost:9000")));

        verify(attendanceService).uploadAttendancePhoto(eq(userId), eq("in"), any());
    }

    @Test
    void uploadAttendancePhoto_checkOut_returnsUrl() throws Exception {
        UUID userId = UUID.randomUUID();
        MockMultipartFile file = new MockMultipartFile("file", "clock_out.jpg", "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8});

        when(attendanceService.uploadAttendancePhoto(eq(userId), eq("out"), any())).thenReturn("http://localhost:9000/bucket/attendance/2026/12/11/NV001_173000_out_def67890.jpg");

        mockMvc.perform(multipart("/api/attendances/{userId}/photo", userId)
                        .file(file)
                        .param("action", "out")
                        .contentType(MediaType.MULTIPART_FORM_DATA))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.url").exists());

        verify(attendanceService).uploadAttendancePhoto(eq(userId), eq("out"), any());
    }

    @Test
    void uploadAttendancePhoto_badAction_returns400() throws Exception {
        UUID userId = UUID.randomUUID();
        MockMultipartFile file = new MockMultipartFile("file", "test.jpg", "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8});

        mockMvc.perform(multipart("/api/attendances/{userId}/photo", userId)
                        .file(file)
                        .param("action", "invalid")
                        .contentType(MediaType.MULTIPART_FORM_DATA))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("BAD_REQUEST"))
                .andExpect(jsonPath("$.msg").exists());

        verify(attendanceService, never()).uploadAttendancePhoto(any(), any(), any());
    }

    @Test
    void uploadAttendancePhoto_missingFile_returns400() throws Exception {
        UUID userId = UUID.randomUUID();

        mockMvc.perform(multipart("/api/attendances/{userId}/photo", userId)
                        .param("action", "in")
                        .contentType(MediaType.MULTIPART_FORM_DATA))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("BAD_REQUEST"))
                .andExpect(jsonPath("$.msg").exists());

        verify(attendanceService, never()).uploadAttendancePhoto(any(), any(), any());
    }

    @Test
    void uploadAttendancePhoto_recordNotFound_returns404() throws Exception {
        UUID userId = UUID.randomUUID();
        MockMultipartFile file = new MockMultipartFile("file", "clock_in.jpg", "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8});
        when(attendanceService.uploadAttendancePhoto(eq(userId), eq("in"), any()))
                .thenThrow(new com.minhtrung.hrm.attendance.exceptions.AttendanceException(
                        com.minhtrung.hrm.attendance.enums.AttendanceErrorCode.ATTENDANCE_NOT_FOUND,
                        "Không tìm thấy bản ghi chấm công hôm nay"));

        mockMvc.perform(multipart("/api/attendances/{userId}/photo", userId)
                        .file(file)
                        .param("action", "in")
                        .contentType(MediaType.MULTIPART_FORM_DATA))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.errorCode").value("ATTENDANCE_NOT_FOUND"));
    }

    @Test
    void getMyAttendances_includesPhotoUrls() throws Exception {
        StaffAttendanceResponse response = new StaffAttendanceResponse();
        response.setWorkDate(LocalDate.now());
        response.setClockInTime(LocalTime.of(8, 0));
        response.setClockOutTime(LocalTime.of(17, 0));
        response.setStatus(com.minhtrung.hrm.attendance.enums.AttendanceStatus.SUFFICIENT);
        response.setEdited(false);
        response.setClockInPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg");
        response.setClockOutPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg");

        Page<StaffAttendanceResponse> page = new PageImpl<>(java.util.List.of(response), PageRequest.of(0, 20), 1);
        when(attendanceService.getMyAttendances(any(), any(), any())).thenReturn(page);

        mockMvc.perform(get("/api/attendances/my-attendances"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content[0].clockInPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg"))
                .andExpect(jsonPath("$.content[0].clockOutPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg"));
    }

    @Test
    void getDepartmentAttendances_includesPhotoUrls() throws Exception {
        ManagerAttendanceResponse response = new ManagerAttendanceResponse();
        response.setEmployeeCode("NV001");
        response.setFullName("Test User");
        response.setDepartment("Engineering");
        response.setJob("Developer");
        response.setWorkDate(LocalDate.now());
        response.setClockInTime(LocalTime.of(8, 0));
        response.setClockOutTime(LocalTime.of(17, 0));
        response.setStatus(com.minhtrung.hrm.attendance.enums.AttendanceStatus.SUFFICIENT);
        response.setEdited(false);
        response.setClockInPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg");
        response.setClockOutPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg");

        Page<ManagerAttendanceResponse> page = new PageImpl<>(java.util.List.of(response), PageRequest.of(0, 20), 1);
        when(attendanceService.getDepartmentAttendances(any(), any(), any())).thenReturn(page);

        mockMvc.perform(get("/api/attendances/department"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content[0].clockInPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg"))
                .andExpect(jsonPath("$.content[0].clockOutPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg"));
    }

    @Test
    void getCompanyAttendances_includesPhotoUrls() throws Exception {
        HrAttendanceResponse response = new HrAttendanceResponse();
        response.setAttendanceId(UUID.randomUUID());
        response.setUserId(UUID.randomUUID());
        response.setEmployeeCode("NV001");
        response.setFullName("Test User");
        response.setDepartment("Engineering");
        response.setJob("Developer");
        response.setWorkDate(LocalDate.now());
        response.setClockInTime(LocalTime.of(8, 0));
        response.setClockOutTime(LocalTime.of(17, 0));
        response.setStatus(com.minhtrung.hrm.attendance.enums.AttendanceStatus.SUFFICIENT);
        response.setEdited(false);
        response.setClockInPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg");
        response.setClockOutPhotoUrl("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg");

        Page<HrAttendanceResponse> page = new PageImpl<>(java.util.List.of(response), PageRequest.of(0, 20), 1);
        when(attendanceService.getCompanyAttendances(any(), any(), any())).thenReturn(page);

        mockMvc.perform(get("/api/attendances/company"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content[0].clockInPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_080000_in_abc12345.jpg"))
                .andExpect(jsonPath("$.content[0].clockOutPhotoUrl").value("http://localhost:9000/bucket/attendance/2026/12/11/NV001_170000_out_def67890.jpg"));
    }

    @Configuration
    static class TestConfig {
        @Bean
        @Primary
        AttendanceService attendanceService() {
            return Mockito.mock(AttendanceService.class);
        }

        @Bean
        @Primary
        PhotoStorageService photoStorageService() {
            return Mockito.mock(PhotoStorageService.class);
        }

        @Bean
        @Primary
        AttendanceOverviewService attendanceOverviewService() {
            return Mockito.mock(AttendanceOverviewService.class);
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
        StringRedisTemplate stringRedisTemplate() {
            return Mockito.mock(StringRedisTemplate.class);
        }
    }
}