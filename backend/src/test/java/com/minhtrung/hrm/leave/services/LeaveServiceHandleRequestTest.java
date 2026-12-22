package com.minhtrung.hrm.leave.services;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

import com.minhtrung.hrm.attendance.entities.Attendance;
import com.minhtrung.hrm.attendance.repositories.AttendanceRepository;
import com.minhtrung.hrm.attendance.repositories.WorkShiftRepository;
import com.minhtrung.hrm.employees.dtos.internals.UserRole;
import com.minhtrung.hrm.employees.entities.User;
import com.minhtrung.hrm.employees.repositories.UserRepository;
import com.minhtrung.hrm.leave.dtos.requests.HandleLeaveReqApiRequest;
import com.minhtrung.hrm.leave.entities.LeaveRequest;
import com.minhtrung.hrm.leave.enums.LeaveRequestStatus;
import com.minhtrung.hrm.leave.repositories.LeaveRequestRepository;
import com.minhtrung.hrm.notifications.events.NotificationEvent;
import com.minhtrung.hrm.overtime.repositories.HolidayRepository;
import com.minhtrung.hrm.permissions.services.PermissionService;

class LeaveServiceHandleRequestTest {

    @Test
    void approvingLeaveWithoutRejectionReasonDoesNotThrowAndPublishesMetadata() {
        UUID requestId = UUID.randomUUID();
        UUID requestorId = UUID.randomUUID();
        UUID approverId = UUID.randomUUID();

        LeaveRequestRepository leaveRequestRepository = mock(LeaveRequestRepository.class);
        UserRepository userRepository = mock(UserRepository.class);
        AttendanceRepository attendanceRepository = mock(AttendanceRepository.class);
        WorkShiftRepository workShiftRepository = mock(WorkShiftRepository.class);
        HolidayRepository holidayRepository = mock(HolidayRepository.class);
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

        LeaveRequest leaveRequest = new LeaveRequest();
        leaveRequest.setRequestId(requestId);
        leaveRequest.setRequestor(requestor);
        leaveRequest.setFromDate(LocalDate.of(2026, 12, 28));
        leaveRequest.setToDate(LocalDate.of(2026, 12, 28));
        leaveRequest.setPaidLeaveDays(0);
        leaveRequest.setStatus(LeaveRequestStatus.pending);

        when(leaveRequestRepository.findById(requestId)).thenReturn(Optional.of(leaveRequest));
        when(leaveRequestRepository.save(any(LeaveRequest.class))).thenAnswer(inv -> inv.getArgument(0));
        when(userRepository.findUsersDepartment(requestorId)).thenReturn("Human Resources");
        when(userRepository.findUsersJob(requestorId)).thenReturn("Staff");
        when(userRepository.getReferenceById(approverId)).thenReturn(approver);
        when(holidayRepository.getHolidayBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUsersTodayAttendance(any(), any())).thenReturn(Optional.of(new Attendance()));

        LeaveService service = new LeaveService(leaveRequestRepository, userRepository, attendanceRepository,
                workShiftRepository, holidayRepository, permissionService, eventPublisher);
        HandleLeaveReqApiRequest request = new HandleLeaveReqApiRequest();
        request.setStatus(LeaveRequestStatus.accepted);
        UserRole approverRole = new UserRole(approverId, "Executive Leadership", "Chairman");

        assertDoesNotThrow(() -> service.handleLeaveRequest(requestId, request, approverRole));

        ArgumentCaptor<NotificationEvent> captor = ArgumentCaptor.forClass(NotificationEvent.class);
        verify(eventPublisher).publishEvent(captor.capture());
        assertTrue(captor.getValue().getMetadata().containsKey("rejectionReason"));
        assertEquals(null, captor.getValue().getMetadata().get("rejectionReason"));
    }
}
