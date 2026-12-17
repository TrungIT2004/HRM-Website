package com.minhtrung.hrm.overtime.services;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.context.ApplicationEventPublisher;

import com.minhtrung.hrm.attendance.repositories.WorkShiftScheduleRepository;
import com.minhtrung.hrm.employees.repositories.UserRepository;
import com.minhtrung.hrm.overtime.entities.OvertimeRecord;
import com.minhtrung.hrm.overtime.enums.OvertimeErrorCode;
import com.minhtrung.hrm.overtime.enums.OvertimeRecordStatus;
import com.minhtrung.hrm.overtime.exceptions.OvertimeException;
import com.minhtrung.hrm.overtime.repositories.HolidayRepository;
import com.minhtrung.hrm.overtime.repositories.OvertimeRecordRepository;
import com.minhtrung.hrm.permissions.services.PermissionService;
import com.minhtrung.hrm.services.PhotoStorageService;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

class OvertimeServiceCheckAttendanceTest {

    private OvertimeRecordRepository overtimeRecordRepository;
    private OvertimeService overtimeService;

    @BeforeEach
    void setUp() {
        overtimeRecordRepository = Mockito.mock(OvertimeRecordRepository.class);
        overtimeService = new OvertimeService(
                overtimeRecordRepository,
                Mockito.mock(UserRepository.class),
                Mockito.mock(HolidayRepository.class),
                Mockito.mock(WorkShiftScheduleRepository.class),
                Mockito.mock(PermissionService.class),
                Mockito.mock(ApplicationEventPublisher.class),
                Mockito.mock(PhotoStorageService.class));
    }

    private OvertimeRecord approvedRecord(LocalDateTime start, LocalDateTime end) {
        OvertimeRecord record = new OvertimeRecord();
        record.setApprovedDate(LocalDate.now());
        record.setApprovedStartTime(start);
        record.setApprovedEndTime(end);
        return record;
    }

    private void stubRecord(UUID userId, OvertimeRecord record) {
        when(overtimeRecordRepository.findByRequestorIdAndApprovedDateAndStatus(
                eq(userId), eq(LocalDate.now()), eq(OvertimeRecordStatus.accepted)))
                .thenReturn(Optional.of(record));
    }

    @Test
    void clockInBeforeWindowIsRejected() {
        UUID userId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        OvertimeRecord record = approvedRecord(now.plusMinutes(40), now.plusHours(3));
        stubRecord(userId, record);

        OvertimeException ex = assertThrows(OvertimeException.class,
                () -> overtimeService.checkOTAttenndance(userId));

        assertEquals(OvertimeErrorCode.INVALID_TIME, ex.getErrorCode());
    }

    @Test
    void clockInAfterApprovedEndIsRejected() {
        UUID userId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        OvertimeRecord record = approvedRecord(now.minusHours(2), now.minusHours(1));
        stubRecord(userId, record);

        OvertimeException ex = assertThrows(OvertimeException.class,
                () -> overtimeService.checkOTAttenndance(userId));

        assertEquals(OvertimeErrorCode.INVALID_TIME, ex.getErrorCode());
    }

    @Test
    void clockInWithinToleranceWindowIsAccepted() {
        UUID userId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        OvertimeRecord record = approvedRecord(now.plusMinutes(20), now.plusHours(2));
        stubRecord(userId, record);

        String action = overtimeService.checkOTAttenndance(userId);

        assertEquals("CLOCK_IN", action);
        assertNotNull(record.getClockInTime());
    }

    @Test
    void clockOutAfterLessThan60MinutesIsRejected() {
        UUID userId = UUID.randomUUID();
        LocalDateTime now = LocalDateTime.now();
        OvertimeRecord record = approvedRecord(now.minusHours(1), now.plusHours(1));
        record.setClockInTime(now.minusMinutes(30));
        stubRecord(userId, record);

        OvertimeException ex = assertThrows(OvertimeException.class,
                () -> overtimeService.checkOTAttenndance(userId));

        assertEquals(OvertimeErrorCode.INSUFFICIENT_OT_TIME, ex.getErrorCode());
    }
}
