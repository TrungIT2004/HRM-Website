package com.minhtrung.hrm.overtime.services;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.LocalDate;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

import com.minhtrung.hrm.attendance.repositories.WorkShiftScheduleRepository;
import com.minhtrung.hrm.employees.dtos.internals.UserRole;
import com.minhtrung.hrm.employees.entities.User;
import com.minhtrung.hrm.employees.repositories.UserRepository;
import com.minhtrung.hrm.notifications.events.NotificationEvent;
import com.minhtrung.hrm.overtime.dtos.requests.HandleOvertimeReqApiRequest;
import com.minhtrung.hrm.overtime.entities.OvertimeRecord;
import com.minhtrung.hrm.overtime.enums.OvertimeRecordStatus;
import com.minhtrung.hrm.overtime.repositories.HolidayRepository;
import com.minhtrung.hrm.overtime.repositories.OvertimeRecordRepository;
import com.minhtrung.hrm.permissions.services.PermissionService;
import com.minhtrung.hrm.services.PhotoStorageService;

class OvertimeServiceHandleRequestTest {

    @Test
    void approvingOvertimeWithoutRejectionReasonDoesNotThrowAndPublishesMetadata() {
        UUID recordId = UUID.randomUUID();
        UUID requestorId = UUID.randomUUID();
        UUID approverId = UUID.randomUUID();

        OvertimeRecordRepository overtimeRecordRepository = mock(OvertimeRecordRepository.class);
        UserRepository userRepository = mock(UserRepository.class);
        PermissionService permissionService = mock(PermissionService.class);
        ApplicationEventPublisher eventPublisher = mock(ApplicationEventPublisher.class);

        User requestor = new User();
        requestor.setUserId(requestorId);
        requestor.setFirstName("A");
        requestor.setLastName("B");
        User approver = new User();
        approver.setUserId(approverId);
        approver.setFirstName("C");
        approver.setLastName("D");

        OvertimeRecord record = new OvertimeRecord();
        record.setOvertimeRecordId(recordId);
        record.setRequestor(requestor);
        record.setApprovedDate(LocalDate.of(2026, 12, 22));
        record.setStatus(OvertimeRecordStatus.pending);

        when(overtimeRecordRepository.findById(recordId)).thenReturn(Optional.of(record));
        when(overtimeRecordRepository.save(any(OvertimeRecord.class))).thenAnswer(inv -> inv.getArgument(0));
        when(userRepository.findUsersDepartment(requestorId)).thenReturn("Human Resources");
        when(userRepository.findUsersJob(requestorId)).thenReturn("Staff");
        when(userRepository.getReferenceById(approverId)).thenReturn(approver);

        OvertimeService service = new OvertimeService(overtimeRecordRepository, userRepository,
                mock(HolidayRepository.class), mock(WorkShiftScheduleRepository.class), permissionService,
                eventPublisher, mock(PhotoStorageService.class));
        HandleOvertimeReqApiRequest request = new HandleOvertimeReqApiRequest();
        request.setStatus(OvertimeRecordStatus.accepted);
        UserRole approverRole = new UserRole(approverId, "Executive Leadership", "Chairman");

        assertDoesNotThrow(() -> service.handleOvertimeRequest(recordId, request, approverRole));

        ArgumentCaptor<NotificationEvent> captor = ArgumentCaptor.forClass(NotificationEvent.class);
        verify(eventPublisher).publishEvent(captor.capture());
        assertTrue(captor.getValue().getMetadata().containsKey("rejectionReason"));
        assertEquals(null, captor.getValue().getMetadata().get("rejectionReason"));
    }
}
