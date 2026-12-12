package com.minhtrung.hrm.attendance.services;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.temporal.TemporalAdjusters;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.stream.Collectors;

import javax.management.RuntimeErrorException;

import org.apache.poi.ss.usermodel.BorderStyle;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellStyle;
import org.apache.poi.ss.usermodel.FillPatternType;
import org.apache.poi.ss.usermodel.Font;
import org.apache.poi.ss.usermodel.HorizontalAlignment;
import org.apache.poi.ss.usermodel.IndexedColors;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.VerticalAlignment;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.minhtrung.hrm.attendance.dtos.requests.AttendanceFilterRequest;
import com.minhtrung.hrm.attendance.dtos.requests.CompanyTimesheetFilterRequest;
import com.minhtrung.hrm.attendance.dtos.requests.EditAttendanceRequest;
import com.minhtrung.hrm.attendance.dtos.requests.ManagerTimesheetFilterRequest;
import com.minhtrung.hrm.attendance.dtos.requests.MonthlyTimesheetEditRequest;
import com.minhtrung.hrm.attendance.dtos.requests.StaffTimesheetFilterRequest;
import com.minhtrung.hrm.attendance.enums.TimesheetStatus;
import com.minhtrung.hrm.attendance.dtos.response.CompanyMonthlyTimesheetResponse;
import com.minhtrung.hrm.attendance.dtos.response.HrAttendanceResponse;
import com.minhtrung.hrm.attendance.dtos.response.ManagerAttendanceResponse;
import com.minhtrung.hrm.attendance.dtos.response.StaffAttendanceResponse;
import com.minhtrung.hrm.attendance.dtos.response.StaffMonthlyTimesheetResponse;
import com.minhtrung.hrm.attendance.entities.Attendance;
import com.minhtrung.hrm.attendance.entities.MonthlyTimesheet;
import com.minhtrung.hrm.attendance.entities.WorkShift;
import com.minhtrung.hrm.attendance.entities.WorkShiftSchedule;
import com.minhtrung.hrm.attendance.enums.AttendanceErrorCode;
import com.minhtrung.hrm.attendance.enums.AttendanceStatus;
import com.minhtrung.hrm.attendance.exceptions.AttendanceException;
import com.minhtrung.hrm.attendance.repositories.AttendanceRepository;
import com.minhtrung.hrm.attendance.repositories.MonthlyTimesheetRepository;
import com.minhtrung.hrm.attendance.repositories.WorkShiftRepository;
import com.minhtrung.hrm.attendance.repositories.WorkShiftScheduleRepository;
import com.minhtrung.hrm.attendance.specifications.AttendanceSpecification;
import com.minhtrung.hrm.attendance.specifications.MonthlyTimesheetSpecification;
import com.minhtrung.hrm.employees.dtos.internals.UserRole;
import com.minhtrung.hrm.employees.entities.User;
import com.minhtrung.hrm.employees.repositories.UserRepository;
import com.minhtrung.hrm.leave.entities.LeaveRequest;
import com.minhtrung.hrm.leave.enums.LeaveRequestStatus;
import com.minhtrung.hrm.leave.repositories.LeaveRequestRepository;
import com.minhtrung.hrm.overtime.entities.OvertimeRecord;
import com.minhtrung.hrm.overtime.enums.OvertimeRecordStatus;
import com.minhtrung.hrm.overtime.repositories.HolidayRepository;
import com.minhtrung.hrm.overtime.repositories.OvertimeRecordRepository;
import com.minhtrung.hrm.permissions.enums.PermissionKey;
import com.minhtrung.hrm.permissions.services.PermissionService;
import com.minhtrung.hrm.services.PhotoStorageService;

import org.springframework.web.multipart.MultipartFile;

import lombok.extern.slf4j.Slf4j;

@Service
@Slf4j
public class AttendanceService {
    private final UserRepository userRepository;
    private final AttendanceRepository attendanceRepository;
    private final WorkShiftScheduleRepository workShiftScheduleRepository;
    private final LeaveRequestRepository leaveRequestRepository;
    private final OvertimeRecordRepository overtimeRecordRepository;
    private final HolidayRepository holidayRepository;
    private final WorkShiftRepository workShiftRepository;
    private final MonthlyTimesheetRepository monthlyTimesheetRepository;
    private final PermissionService permissionService;
    private final PhotoStorageService photoStorageService;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public AttendanceService(
            UserRepository userRepository,
            AttendanceRepository attendanceRepository,
            WorkShiftScheduleRepository workShiftScheduleRepository,
            LeaveRequestRepository leaveRequestRepository,
            OvertimeRecordRepository overtimeRecordRepository,
            HolidayRepository holidayRepository,
            WorkShiftRepository workShiftRepository,
            MonthlyTimesheetRepository monthlyTimesheetRepository,
            PermissionService permissionService,
            PhotoStorageService photoStorageService) {
        this.userRepository = userRepository;
        this.attendanceRepository = attendanceRepository;
        this.workShiftScheduleRepository = workShiftScheduleRepository;
        this.leaveRequestRepository = leaveRequestRepository;
        this.overtimeRecordRepository = overtimeRecordRepository;
        this.holidayRepository = holidayRepository;
        this.workShiftRepository = workShiftRepository;
        this.monthlyTimesheetRepository = monthlyTimesheetRepository;
        this.permissionService = permissionService;
        this.photoStorageService = photoStorageService;
    }

    @SuppressWarnings("null")
    public boolean isWorkingDay(UUID shiftId, DayOfWeek dayOfWeek) {
        int dayNumber = dayOfWeek.getValue(); // MONDAY=1, ..., SUNDAY=7
        return workShiftScheduleRepository
                .findByWorkShift_ShiftIdAndDayOfWeek(shiftId, dayNumber)
                .map(WorkShiftSchedule::isWorking)
                .orElse(false);
    }


    public void clockIn(Attendance usersTodayAttendance, WorkShift usersWorkShift) {
        LocalTime clockInTime = LocalTime.now();

        usersTodayAttendance.setClockInTime(clockInTime);
        usersTodayAttendance.setStatus(AttendanceStatus.WORKING);
    }

    public void clockOut(Attendance usersTodayAttendance, LocalTime attendancesClockInTime, WorkShift usersWorkShift) {
        LocalTime clockOutTime = LocalTime.now();
        LocalDate workDate = usersTodayAttendance.getWorkDate() != null ? usersTodayAttendance.getWorkDate() : LocalDate.now();
        int dayNumber = workDate.getDayOfWeek().getValue();

        Optional<WorkShiftSchedule> scheduleOpt = (usersWorkShift != null && usersWorkShift.getShiftId() != null)
                ? workShiftScheduleRepository.findByWorkShift_ShiftIdAndDayOfWeek(usersWorkShift.getShiftId(), dayNumber)
                : Optional.empty();

        LocalTime startTime = scheduleOpt.map(WorkShiftSchedule::getStartTime).orElse(LocalTime.of(8, 0));
        LocalTime endTime = scheduleOpt.map(WorkShiftSchedule::getEndTime).orElse(LocalTime.of(17, 30));

        boolean sufficientWorkShift = attendancesClockInTime.compareTo(startTime) <= 0 && clockOutTime.compareTo(endTime) >= 0;
        boolean lateWorkShift = attendancesClockInTime.compareTo(startTime) > 0 && clockOutTime.compareTo(endTime) >= 0;
        boolean leaveEarlyWorkShift = attendancesClockInTime.compareTo(startTime) <= 0 && clockOutTime.compareTo(endTime) < 0;
        boolean lateAndLeaveEarlyWorkShift = attendancesClockInTime.compareTo(startTime) > 0 && clockOutTime.compareTo(endTime) < 0; 

        usersTodayAttendance.setClockOutTime(clockOutTime);

        UUID userId = usersTodayAttendance.getUserId();

        if (sufficientWorkShift) {
            usersTodayAttendance.setStatus(AttendanceStatus.SUFFICIENT);
            log.info("Set attendance's status on {} at {} of user {} to SUFFICIENT", workDate, clockOutTime, userId);
        }
        
        if (lateWorkShift) {
            usersTodayAttendance.setStatus(AttendanceStatus.LATE);
            log.info("Set attendance's status on {} at {} of user {} to LATE", workDate, clockOutTime, userId);
        }
        
        if (leaveEarlyWorkShift) {
            usersTodayAttendance.setStatus(AttendanceStatus.EARLY);
            log.info("Set attendance's status on {} at {} of user {} to EARLY", workDate, clockOutTime, userId);

        }

        if (lateAndLeaveEarlyWorkShift) {
            usersTodayAttendance.setStatus(AttendanceStatus.LATE_AND_EARLY);
            log.info("Set attendance's status on {} at {} of user {} to LATE_AND_EARLY", workDate, clockOutTime, userId);
        }
    }

    @Transactional
    public String checkAttendance(UUID userId) {
        LocalDate today = LocalDate.now();
        LocalTime now = LocalTime.now();
        DayOfWeek dayOfWeek = today.getDayOfWeek();

        WorkShift usersWorkShift = userRepository.getUsersWorkShift(userId).orElseThrow(() -> {
            throw new AttendanceException(AttendanceErrorCode.SHIFT_NOT_FOUND, "Không tìm thấy ca làm việc của nhân viên");
        });

        if (!isWorkingDay(usersWorkShift.getShiftId(), dayOfWeek)) {
            throw new AttendanceException(AttendanceErrorCode.NOT_WORK_DAY, "Hôm nay không phải ngày làm việc của nhân viên");
        }

        Attendance usersTodayAttendance = attendanceRepository.findUsersTodayAttendance(userId, today)
                .orElseThrow(() -> {
                    throw new AttendanceException(AttendanceErrorCode.ATTENDANCE_NOT_FOUND,
                            "Không tìm thấy bản ghi chấm công hôm nay của nhân viên");
                });

        LocalTime attendancesClockInTime = usersTodayAttendance.getClockInTime();
        LocalTime attendancesClockOutTime = usersTodayAttendance.getClockOutTime();

        boolean isClockedInTurn = attendancesClockInTime == null && attendancesClockOutTime == null;
        boolean isClockedOutTurn = attendancesClockInTime != null && attendancesClockOutTime == null;
        boolean isAlreadyClockedOut = attendancesClockInTime != null && attendancesClockOutTime != null;

        if (isClockedInTurn) {
            clockIn(usersTodayAttendance, usersWorkShift);
            log.info("CLOCK_IN thành công. UserId: {}, Ngày: {}, Giờ: {}", userId, today, now);
            return "CHECK_IN";
        } else if (isClockedOutTurn) {
            boolean hasWorkedForAtLeastAmmountOfTime = Duration.between(attendancesClockInTime, now).toMinutes() >= 1;

            if (hasWorkedForAtLeastAmmountOfTime) {
                clockOut(usersTodayAttendance, attendancesClockInTime, usersWorkShift);
                log.info("CLOCK_OUT thành công. UserId: {}, Ngày: {}, Giờ: {}, Thời gian làm việc: {} phút",
                        userId, today, now,
                        Duration.between(attendancesClockInTime, now).toMinutes());
                return "CHECK_OUT";
            }

            if (!hasWorkedForAtLeastAmmountOfTime) {
                throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_WORK_TIME,
                        "Nhân viên phải làm việc ít nhất 1 giờ");
            }

        } else if (isAlreadyClockedOut) {
            clockOut(usersTodayAttendance, attendancesClockInTime, usersWorkShift);
            log.info("CLOCK_OUT (lần 2 - ghi đè). UserId: {}, Ngày: {}, Giờ: {}", userId, today, now);
            return "CHECK_OUT";
        }

        return "UNKNOWN";
    }

    @Transactional
    public String uploadAttendancePhoto(UUID userId, String action, MultipartFile file) {
        LocalDate today = LocalDate.now();
        User user = userRepository.findById(userId).orElseThrow(() -> {
            throw new AttendanceException(AttendanceErrorCode.USER_NOT_FOUND, "Không tìm thấy nhân viên");
        });

        Attendance todayAttendance = attendanceRepository.findUsersTodayAttendance(userId, today)
                .orElseThrow(() -> {
                    throw new AttendanceException(AttendanceErrorCode.ATTENDANCE_NOT_FOUND,
                            "Không tìm thấy bản ghi chấm công hôm nay của nhân viên");
                });

        String employeeCode = user.getEmployeeCode() != null ? user.getEmployeeCode() : "EMP" + userId.toString().substring(0, 8);
        String baseName;
        if ("in".equals(action)) {
            baseName = String.format("%s_%02d%02d_in", employeeCode,
                    todayAttendance.getClockInTime() != null ? todayAttendance.getClockInTime().getHour() : LocalTime.now().getHour(),
                    todayAttendance.getClockInTime() != null ? todayAttendance.getClockInTime().getMinute() : LocalTime.now().getMinute());
            String reference = photoStorageService.store(file, "attendance", baseName);
            todayAttendance.setClockInPhotoKey(reference);
        } else {
            baseName = String.format("%s_%02d%02d_out", employeeCode,
                    todayAttendance.getClockOutTime() != null ? todayAttendance.getClockOutTime().getHour() : LocalTime.now().getHour(),
                    todayAttendance.getClockOutTime() != null ? todayAttendance.getClockOutTime().getMinute() : LocalTime.now().getMinute());
            String reference = photoStorageService.store(file, "attendance", baseName);
            todayAttendance.setClockOutPhotoKey(reference);
        }

        attendanceRepository.save(todayAttendance);
        return photoStorageService.resolve(todayAttendance.getClockInPhotoKey());
    }
    
    // 1. Lấy dữ liệu chấm công cá nhân
    @Transactional(readOnly = true)
    public Page<StaffAttendanceResponse> getMyAttendances(UUID currentUserId, AttendanceFilterRequest filter, Pageable pageable) {
        Specification<Attendance> spec = AttendanceSpecification.forMyAttendances(currentUserId, filter);
        return attendanceRepository.findAll(spec, pageable).map(this::mapToStaffResponse);
    }

    // 2. Lấy dữ liệu chấm công quản lý cấp dưới (TP IT, TP HR, Giám đốc...)
    @Transactional(readOnly = true)
    public Page<ManagerAttendanceResponse> getDepartmentAttendances(UserRole userRole, AttendanceFilterRequest filter, Pageable pageable) {
        boolean hasDeptGrant = permissionService.hasPermission(userRole.getUserId(), PermissionKey.ATTENDANCE_VIEW_DEPT);
        Specification<Attendance> spec = AttendanceSpecification.forManagement(userRole, filter, hasDeptGrant);
        return attendanceRepository.findAll(spec, pageable).map(this::mapToManagerResponse);
    }

    // 3. Lấy dữ liệu chấm công toàn công ty (Dành riêng cho ban HR)
    @Transactional(readOnly = true)
    public Page<HrAttendanceResponse> getCompanyAttendances(UserRole userRole, AttendanceFilterRequest filter, Pageable pageable) {
        String myDepartment = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        if (!myDepartment.equals("Human Resources") && !myDepartment.equals("Executive Leadership")
                && !permissionService.hasPermission(userRole.getUserId(), PermissionKey.ATTENDANCE_VIEW_ALL)) {
            throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_PERMISSION,
                "Chỉ phòng Nhân sự hoặc Ban Giám Đốc mới có quyền xuất dữ liệu chấm công");
        }

        Specification<Attendance> spec = AttendanceSpecification.forCompanyWide(filter);
        return attendanceRepository.findAll(spec, pageable).map(this::mapToHrResponse);
    }

    // =================== MAPPING DTOs ===================

    private StaffAttendanceResponse mapToStaffResponse(Attendance att) {
        StaffAttendanceResponse dto = new StaffAttendanceResponse();
        dto.setWorkDate(att.getWorkDate());
        dto.setClockInTime(att.getClockInTime());
        dto.setClockOutTime(att.getClockOutTime());
        dto.setStatus(att.getStatus());
        dto.setEdited(att.isEdited());
        if (att.isEdited() && att.getEditor() != null) {
            dto.setEditedReason(att.getEditedReason());
        }
        dto.setClockInPhotoUrl(resolvePhotoUrl(att.getClockInPhotoKey()));
        dto.setClockOutPhotoUrl(resolvePhotoUrl(att.getClockOutPhotoKey()));
        return dto;
    }

    private ManagerAttendanceResponse mapToManagerResponse(Attendance att) {
        ManagerAttendanceResponse dto = new ManagerAttendanceResponse();
        dto.setWorkDate(att.getWorkDate());
        dto.setClockInTime(att.getClockInTime());
        dto.setClockOutTime(att.getClockOutTime());
        dto.setStatus(att.getStatus());

        User user = att.getUser();
        if (user != null) {
            dto.setEmployeeCode(user.getEmployeeCode());
            dto.setFullName(user.getFirstName() + " " + user.getLastName());
            if (user.getJob() != null) {
                dto.setJob(user.getJob().getTitle());
            }
        }

        dto.setEdited(att.isEdited() && att.getEditor() != null);
        if (att.isEdited()) {
            dto.setEditedReason(att.getEditedReason());
        }
        dto.setClockInPhotoUrl(resolvePhotoUrl(att.getClockInPhotoKey()));
        dto.setClockOutPhotoUrl(resolvePhotoUrl(att.getClockOutPhotoKey()));
        return dto;
    }

    private HrAttendanceResponse mapToHrResponse(Attendance att) {
        HrAttendanceResponse dto = new HrAttendanceResponse();
        dto.setAttendanceId(att.getAttendanceId());
        dto.setWorkDate(att.getWorkDate());
        dto.setClockInTime(att.getClockInTime());
        dto.setClockOutTime(att.getClockOutTime());
        dto.setStatus(att.getStatus());

        User user = att.getUser();
        if (user != null) {
            dto.setUserId(user.getUserId());
            dto.setEmployeeCode(user.getEmployeeCode());
            dto.setFullName(user.getFirstName() + " " + user.getLastName());
            if (user.getDepartment() != null) {
                dto.setDepartment(user.getDepartment().getName());
            }
            if (user.getJob() != null) {
                dto.setJob(user.getJob().getTitle());
            }
        }

        dto.setEdited(att.isEdited());
        if (att.isEdited() && att.getEditor() != null) {
            dto.setEditedReason(att.getEditedReason());
            dto.setEditorName(att.getEditor().getFirstName() + " " + att.getEditor().getLastName());
            dto.setEditorEmpCode(att.getEditor().getEmployeeCode());
        }
        dto.setClockInPhotoUrl(resolvePhotoUrl(att.getClockInPhotoKey()));
        dto.setClockOutPhotoUrl(resolvePhotoUrl(att.getClockOutPhotoKey()));
        return dto;
    }

    private String resolvePhotoUrl(String reference) {
        if (reference == null || reference.isBlank()) {
            return null;
        }
        try {
            return photoStorageService.resolve(reference);
        } catch (Exception e) {
            log.warn("Could not resolve photo URL for reference {}: {}", reference, e.getMessage());
            return null;
        }
    }
    
    @Transactional
    public Attendance editAttendanceRecord(UUID attendanceId, UserRole userRole, EditAttendanceRequest request) {
        validateHROrExecutive(userRole);

        Attendance attendance = attendanceRepository.findById(attendanceId).orElseThrow(() -> {
            throw new AttendanceException(AttendanceErrorCode.ATTENDANCE_NOT_FOUND, "Không tìm thấy bản ghi chấm công");
        });

        LocalDate workDate = attendance.getWorkDate();
        if (workDate != null) {
            boolean isLocked = false;
            if (attendance.getUser() != null) {
                isLocked = monthlyTimesheetRepository
                        .findByUser_UserIdAndPeriodMonthAndPeriodYear(attendance.getUser().getUserId(), workDate.getMonthValue(), workDate.getYear())
                        .map(t -> t.getStatus() == TimesheetStatus.LOCKED)
                        .orElse(false);
            }
            if (!isLocked) {
                isLocked = monthlyTimesheetRepository.existsByPeriodMonthAndPeriodYearAndStatus(
                        workDate.getMonthValue(), workDate.getYear(), TimesheetStatus.LOCKED);
            }
            if (isLocked) {
                throw new AttendanceException(AttendanceErrorCode.TIMESHEET_ALREADY_LOCKED,
                        "Không thể chỉnh sửa chấm công vì bảng chấm công tháng " + workDate.getMonthValue() + "/" + workDate.getYear() + " đã được khóa sổ (LOCKED).");
            }
        }

        UUID edtiorId = userRole.getUserId();

        LocalTime editedClockInTime = request.getEditedClockInTime();
        LocalTime editedClockOutTime = request.getEditedClockOutTime();
        String edtiedReason = request.getEditedReason();
        AttendanceStatus editedStatus = request.getEditedStatus();

        if (editedClockInTime != null && editedClockOutTime != null) {
            if (editedClockInTime.isAfter(editedClockOutTime)) {
                throw new AttendanceException(AttendanceErrorCode.INVALID_CLOCK_TIME,
                        "Giờ vào phải trước giờ ra");
            }
        }

        attendance.setEdited(true);
        attendance.setClockInTime(editedClockInTime);
        attendance.setClockOutTime(editedClockOutTime);
        attendance.setEditedReason(edtiedReason);
        attendance.setStatus(editedStatus);

        User userProxy = userRepository.getReferenceById(edtiorId);
        attendance.setEditor(userProxy);

        attendanceRepository.save(attendance);
        log.warn("Bản ghi chấm công bị chỉnh sửa. HR Editor: {}, Bản ghi ID: {}, Nhân viên: {}, Giờ vào mới: {}, Giờ ra mới: {}, Lý do: {}",
                edtiorId, attendanceId,
                attendance.getUser() != null ? attendance.getUser().getUserId() : "N/A",
                editedClockInTime, editedClockOutTime, edtiedReason);
        return attendance;
    }

    @Transactional
    public void deleteAttendanceRecord(UUID attendanceId, UserRole userRole) {
        validateHROrExecutive(userRole);

        Attendance attendance = attendanceRepository.findById(attendanceId).orElseThrow(() -> {
            throw new AttendanceException(AttendanceErrorCode.ATTENDANCE_NOT_FOUND, "Can't find attendance record");
        });

        LocalDate workDate = attendance.getWorkDate();
        if (workDate != null) {
            boolean isLocked = false;
            if (attendance.getUser() != null) {
                isLocked = monthlyTimesheetRepository
                        .findByUser_UserIdAndPeriodMonthAndPeriodYear(attendance.getUser().getUserId(), workDate.getMonthValue(), workDate.getYear())
                        .map(t -> t.getStatus() == TimesheetStatus.LOCKED)
                        .orElse(false);
            }
            if (!isLocked) {
                isLocked = monthlyTimesheetRepository.existsByPeriodMonthAndPeriodYearAndStatus(
                        workDate.getMonthValue(), workDate.getYear(), TimesheetStatus.LOCKED);
            }
            if (isLocked) {
                throw new AttendanceException(AttendanceErrorCode.TIMESHEET_ALREADY_LOCKED,
                        "Không thể xóa chấm công vì bảng chấm công tháng " + workDate.getMonthValue() + "/" + workDate.getYear() + " đã được khóa sổ (LOCKED).");
            }
        }

        attendanceRepository.delete(attendance);
        log.warn("Bản ghi chấm công bị XÓA. HR Executor: {}, Bản ghi ID: {}, Nhân viên: {}",
                userRole.getUserId(), attendanceId,
                attendance.getUser() != null ? attendance.getUser().getUserId() : "N/A");
    }
    
    // ─── XUẤT EXCEL BẢNG CHẤM CÔNG (HR) ──────────────────────────────
    @Transactional(readOnly = true)
    public byte[] exportAttendancesToExcel(UserRole userRole, AttendanceFilterRequest filter) {
        String myDepartment = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        if (!myDepartment.equals("Human Resources")) {
            throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_PERMISSION,
                "Chỉ phòng Nhân sự mới có quyền xuất dữ liệu chấm công");
        }

        // 1. Lấy danh sách chấm công theo bộ lọc
        Specification<Attendance> spec = AttendanceSpecification.forCompanyWide(filter);
        List<Attendance> attendances = attendanceRepository.findAll(spec, Sort.by(Sort.Direction.DESC, "workDate"));
        List<HrAttendanceResponse> dtoList = attendances.stream().map(this::mapToHrResponse).toList();

        // 2. Khởi tạo Workbook và định dạng Header
        try (Workbook workbook = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Bang Cham Cong");
            // ponytail: tat luoi mac dinh + cot A lam le trai — chi giu vien minh ke
            sheet.setDisplayGridlines(false);
            final int OFF = 1;
            sheet.setColumnWidth(0, 6 * 256);

            // Style Header: In đậm TNR, nền xanh đậm chữ trắng, căn giữa
            CellStyle headerStyle = workbook.createCellStyle();
            Font headerFont = workbook.createFont();
            headerFont.setBold(true);
            headerFont.setFontName("Times New Roman");
            headerFont.setColor(IndexedColors.WHITE.getIndex());
            headerStyle.setFont(headerFont);
            headerStyle.setFillForegroundColor(IndexedColors.DARK_BLUE.getIndex());
            headerStyle.setFillPattern(FillPatternType.SOLID_FOREGROUND);
            headerStyle.setAlignment(HorizontalAlignment.CENTER);
            headerStyle.setVerticalAlignment(VerticalAlignment.CENTER);

            // ponytail: Excel khong co padding — gia lap bang indent + nang cao dong 28pt
            CellStyle bordered = workbook.createCellStyle();
            bordered.setBorderTop(BorderStyle.THIN);
            bordered.setBorderBottom(BorderStyle.THIN);
            bordered.setBorderLeft(BorderStyle.THIN);
            bordered.setBorderRight(BorderStyle.THIN);
            bordered.setIndention((short) 1);
            bordered.setVerticalAlignment(VerticalAlignment.CENTER);
            Font bodyFont = workbook.createFont();
            bodyFont.setFontName("Times New Roman");
            bordered.setFont(bodyFont);

            // Danh sách tiêu đề cột
            String[] columns = {
                "STT", "Mã NV", "Họ và Tên", "Phòng Ban", "Chức Vụ",
                "Ngày Làm Việc", "Giờ Vào", "Giờ Ra", "Trạng Thái",
                "Đã Chỉnh Sửa", "Lý Do Chỉnh Sửa", "Người Chỉnh Sửa", "Mã NV Người Sửa"
            };

            String range = "";
            if (filter.getStartDate() != null || filter.getEndDate() != null) {
                range = " (" + (filter.getStartDate() != null ? filter.getStartDate().toString() : "...")
                        + " - " + (filter.getEndDate() != null ? filter.getEndDate().toString() : "...") + ")";
            }
            int rowIdx = 3;
            Row headerRow = sheet.createRow(rowIdx++);
            headerRow.setHeightInPoints(28);
            for (int i = 0; i < columns.length; i++) {
                Cell cell = headerRow.createCell(OFF + i);
                cell.setCellValue(columns[i]);
                cell.setCellStyle(headerStyle);
            }

            DateTimeFormatter timeFormatter = DateTimeFormatter.ofPattern("HH:mm:ss");
            int stt = 1;

            // 3. Ghi dữ liệu từng dòng theo đúng DTO HrAttendanceResponse
            for (HrAttendanceResponse rowData : dtoList) {
                Row row = sheet.createRow(rowIdx++);
                row.setHeightInPoints(28);

                row.createCell(OFF + 0).setCellValue(stt++);
                row.createCell(OFF + 1).setCellValue(rowData.getEmployeeCode() != null ? rowData.getEmployeeCode() : "");
                row.createCell(OFF + 2).setCellValue(rowData.getFullName() != null ? rowData.getFullName() : "");
                row.createCell(OFF + 3).setCellValue(rowData.getDepartment() != null ? rowData.getDepartment() : "");
                row.createCell(OFF + 4).setCellValue(rowData.getJob() != null ? rowData.getJob() : "");
                row.createCell(OFF + 5).setCellValue(rowData.getWorkDate() != null ? rowData.getWorkDate().toString() : "");
                row.createCell(OFF + 6).setCellValue(
                        rowData.getClockInTime() != null ? rowData.getClockInTime().format(timeFormatter) : "");
                row.createCell(OFF + 7).setCellValue(
                        rowData.getClockOutTime() != null ? rowData.getClockOutTime().format(timeFormatter) : "");
                row.createCell(OFF + 8).setCellValue(attendanceStatusVi(rowData.getStatus()));
                row.createCell(OFF + 9).setCellValue(rowData.isEdited() ? "Có" : "Không");
                row.createCell(OFF + 10).setCellValue(rowData.getEditedReason() != null ? rowData.getEditedReason() : "");
                row.createCell(OFF + 11).setCellValue(rowData.getEditorName() != null ? rowData.getEditorName() : "");
                row.createCell(OFF + 12).setCellValue(rowData.getEditorEmpCode() != null ? rowData.getEditorEmpCode() : "");
                for (int i = 0; i < columns.length; i++) {
                    row.getCell(OFF + i).setCellStyle(bordered);
                }
            }

            // Tự động căn chỉnh độ rộng cột
            for (int i = 0; i < columns.length; i++) {
                sheet.autoSizeColumn(OFF + i);
            }
            sheet.setColumnWidth(OFF, 8 * 256);

            // ponytail: tieu de viet CUOI (sau autoSize) de chu dai khong lam phong cot
            Row titleRow = sheet.createRow(0);
            Cell titleCell = titleRow.createCell(OFF + 4);
            titleCell.setCellValue("BẢNG CHẤM CÔNG" + range);
            CellStyle titleStyle = workbook.createCellStyle();
            Font titleFont = workbook.createFont();
            titleFont.setBold(true);
            titleFont.setFontName("Times New Roman");
            titleFont.setFontHeightInPoints((short) 22);
            titleFont.setColor(IndexedColors.DARK_BLUE.getIndex());
            titleStyle.setFont(titleFont);
            titleCell.setCellStyle(titleStyle);

            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            log.error("Failed to generate Attendance Excel file", e);
            throw new RuntimeErrorException(null);
        }
    }

    private String attendanceStatusVi(Object status) {
        if (status == null) return "";
        return switch (status.toString()) {
            case "SUFFICIENT" -> "Đúng giờ";
            case "WORKING" -> "Đang làm việc";
            case "LATE" -> "Đi trễ";
            case "EARLY" -> "Về sớm";
            case "LATE_AND_EARLY" -> "Đi trễ & Về sớm";
            case "MISSING" -> "Quên chấm công";
            case "NOT_CHECKED" -> "Chưa điểm danh";
            case "UNEXCUSED_ABSENCE" -> "Nghỉ không phép";
            case "PAID_LEAVE" -> "Nghỉ phép có lương";
            case "UNPAID_LEAVE" -> "Nghỉ không lương";
            case "HOLIDAY" -> "Nghỉ Lễ";
            case "BUSINESS_TRIP" -> "Đi công tác";
            case "ADJUSTED" -> "Đã điều chỉnh";
            default -> status.toString();
        };
    }

    // =========================================================================
    // MONTHLY TIMESHEET RETRIEVAL & EXCEL EXPORT
    // =========================================================================

    // 1. Nhân viên xem bảng công của chính mình
    @Transactional(readOnly = true)
    public Page<StaffMonthlyTimesheetResponse> getMyMonthlyTimesheets(
            UUID currentUserId, StaffTimesheetFilterRequest filter, Pageable pageable) {
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForStaff(currentUserId, filter);
        return monthlyTimesheetRepository.findAll(spec, pageable).map(this::mapToStaffResponse);
    }

    // 2. Trưởng phòng xem bảng công của nhân viên phòng ban mình (chừa chính mình ra)
    @Transactional(readOnly = true)
    public Page<CompanyMonthlyTimesheetResponse> getDepartmentMonthlyTimesheets(
            UserRole managerRole, ManagerTimesheetFilterRequest filter, Pageable pageable) {
        validateDepartmentHeadOrExecutive(managerRole);
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForManager(managerRole, filter);
        return monthlyTimesheetRepository.findAll(spec, pageable).map(this::mapToCompanyResponse);
    }

    // 3. HR / Executive xem bảng công toàn công ty (chừa chính mình ra)
    @Transactional(readOnly = true)
    public Page<CompanyMonthlyTimesheetResponse> getCompanyMonthlyTimesheets(
            UserRole userRole, CompanyTimesheetFilterRequest filter, Pageable pageable) {
        validateCompanyTimesheetView(userRole);
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForCompany(userRole.getUserId(), filter);
        return monthlyTimesheetRepository.findAll(spec, pageable).map(this::mapToCompanyResponse);
    }

    // 4. Xuất Excel bảng công cá nhân (Nhân viên)
    @Transactional(readOnly = true)
    public byte[] exportMyMonthlyTimesheetsToExcel(UUID currentUserId, StaffTimesheetFilterRequest filter) {
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForStaff(currentUserId, filter);
        Sort sort = Sort.by(Sort.Direction.ASC, "periodYear", "periodMonth");
        List<MonthlyTimesheet> list = monthlyTimesheetRepository.findAll(spec, sort);
        return generateStaffTimesheetExcel(list);
    }

    // 5. Xuất Excel bảng công phòng ban (Trưởng phòng)
    @Transactional(readOnly = true)
    public byte[] exportDepartmentMonthlyTimesheetsToExcel(UserRole managerRole, ManagerTimesheetFilterRequest filter) {
        validateDepartmentHeadOrExecutive(managerRole);
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForManager(managerRole, filter);
        Sort sort = Sort.by(Sort.Direction.ASC, "user.employeeCode", "periodYear", "periodMonth");
        List<MonthlyTimesheet> list = monthlyTimesheetRepository.findAll(spec, sort);
        String deptName = (managerRole.getDepartment() != null && !managerRole.getDepartment().isBlank()) 
                ? managerRole.getDepartment() : "PhongBan";
        return generateCompanyTimesheetExcel(list, "Phong Ban " + deptName);
    }

    // 6. Xuất Excel bảng công toàn công ty (HR / Executive)
    @Transactional(readOnly = true)
    public byte[] exportCompanyMonthlyTimesheetsToExcel(UserRole userRole, CompanyTimesheetFilterRequest filter) {
        validateCompanyTimesheetView(userRole);
        Specification<MonthlyTimesheet> spec = MonthlyTimesheetSpecification.filterForCompany(userRole.getUserId(), filter);
        Sort sort = Sort.by(Sort.Direction.ASC, "user.department.name", "user.employeeCode", "periodYear", "periodMonth");
        List<MonthlyTimesheet> list = monthlyTimesheetRepository.findAll(spec, sort);
        return generateCompanyTimesheetExcel(list, "Toan Cong Ty");
    }

    // =========================================================================
    // 7. TÍNH TOÁN, ĐIỀU CHỈNH & CHỐT BẢNG CÔNG THÁNG
    // =========================================================================

    @Transactional
    public Map<String, Object> generateMonthlyTimesheets(int month, int year, UserRole userRole) {
        String dept = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        boolean isHR = "Human Resources".equals(dept);
        boolean isExecutive = "Executive Leadership".equals(dept);
        if (!isHR && !isExecutive
                && !permissionService.hasPermission(userRole.getUserId(), PermissionKey.TIMESHEET_LOCK)) {
            throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_PERMISSION,
                    "Chỉ phòng Nhân sự (HR) hoặc Ban Giám Đốc mới có quyền thao tác dữ liệu chấm công toàn công ty");
        }

        // 0. Chỉ tổng hợp được kỳ ĐÃ KẾT THÚC: hôm 27/09 thì tháng 09 chưa được tổng hợp,
        // phải chờ sang ngày 01/10. So sánh year*12+month để không cần parse ngày.
        int currentPeriod = LocalDate.now().getYear() * 12 + LocalDate.now().getMonthValue();
        if (year * 12 + month >= currentPeriod) {
            throw new AttendanceException(AttendanceErrorCode.INVALID_TIMESHEET_PERIOD,
                    "Kỳ " + month + "/" + year + " chưa kết thúc, chỉ tổng hợp bảng công cho kỳ đã qua.");
        }

        // 1. Kiểm tra xem tháng này đã bị khóa (LOCKED) chưa
        boolean alreadyLocked = monthlyTimesheetRepository.existsByPeriodMonthAndPeriodYearAndStatus(month, year, TimesheetStatus.LOCKED);
        if (alreadyLocked) {
            throw new AttendanceException(AttendanceErrorCode.TIMESHEET_ALREADY_LOCKED,
                    "Bảng chấm công tháng " + month + "/" + year + " đã được khóa sổ (LOCKED), không thể tính toán lại.");
        }

        // 2. Xóa các bản ghi DRAFT cũ của tháng này (cho phép re-generate)
        monthlyTimesheetRepository.deleteByPeriodMonthAndPeriodYearAndStatus(month, year, TimesheetStatus.DRAFT);

        LocalDate startOfMonth = LocalDate.of(year, month, 1);
        LocalDate endOfMonth = startOfMonth.with(TemporalAdjusters.lastDayOfMonth());

        List<User> users = userRepository.findAll();
        int calculatedCount = 0;

        for (User user : users) {
            WorkShift shift = user.getShift();

            // 1. Tính ngày công chuẩn theo ca làm việc (trừ ngày nghỉ tuần & ngày lễ)
            int standardWorkingDays = 0;
            if (shift != null) {
                for (LocalDate d = startOfMonth; !d.isAfter(endOfMonth); d = d.plusDays(1)) {
                    if (isWorkingDay(shift.getShiftId(), d.getDayOfWeek()) && !holidayRepository.existsByDate(d)) {
                        standardWorkingDays++;
                    }
                }
            } else {
                standardWorkingDays = 22; // Mặc định 22 ngày nếu chưa gán ca
            }

            // Bản đồ lịch trình tuần của ca (nếu có)
            Map<Integer, WorkShiftSchedule> userSchedules = (shift != null && shift.getShiftId() != null)
                    ? workShiftScheduleRepository.findByWorkShift_ShiftId(shift.getShiftId()).stream()
                            .collect(Collectors.toMap(WorkShiftSchedule::getDayOfWeek, s -> s, (s1, s2) -> s1))
                    : Collections.emptyMap();

            // 2. Tổng hợp chấm công thực tế
            List<Attendance> attendances = attendanceRepository.findByUserIdAndDateRange(user.getUserId(), startOfMonth, endOfMonth);
            BigDecimal actualWorkedDays = BigDecimal.ZERO;
            BigDecimal actualWorkHours = BigDecimal.ZERO;
            int lateCount = 0;
            int totalLateMinutes = 0;
            int earlyDepartureCount = 0;
            BigDecimal absentDays = BigDecimal.ZERO;

            for (Attendance att : attendances) {
                AttendanceStatus status = att.getStatus();
                if (status == null) continue;

                WorkShiftSchedule daySchedule = att.getWorkDate() != null
                        ? userSchedules.get(att.getWorkDate().getDayOfWeek().getValue())
                        : null;
                LocalTime shiftStartTime = (daySchedule != null) ? daySchedule.getStartTime() : null;
                LocalTime shiftRestStart = (daySchedule != null) ? daySchedule.getRestStartTime() : null;
                LocalTime shiftRestEnd = (daySchedule != null) ? daySchedule.getRestEndTime() : null;

                switch (status) {
                    case SUFFICIENT:
                    case BUSINESS_TRIP:
                    case ADJUSTED:
                        actualWorkedDays = actualWorkedDays.add(BigDecimal.ONE);
                        break;
                    case LATE:
                        actualWorkedDays = actualWorkedDays.add(BigDecimal.ONE);
                        lateCount++;
                        if (att.getClockInTime() != null && shiftStartTime != null) {
                            if (att.getClockInTime().isAfter(shiftStartTime)) {
                                totalLateMinutes += (int) Duration.between(shiftStartTime, att.getClockInTime()).toMinutes();
                            }
                        }
                        break;
                    case EARLY:
                        actualWorkedDays = actualWorkedDays.add(BigDecimal.ONE);
                        earlyDepartureCount++;
                        break;
                    case LATE_AND_EARLY:
                        actualWorkedDays = actualWorkedDays.add(BigDecimal.ONE);
                        lateCount++;
                        earlyDepartureCount++;
                        if (att.getClockInTime() != null && shiftStartTime != null) {
                            if (att.getClockInTime().isAfter(shiftStartTime)) {
                                totalLateMinutes += (int) Duration.between(shiftStartTime, att.getClockInTime()).toMinutes();
                            }
                        }
                        break;
                    case MISSING:
                        // Quên quẹt ra/vào: tạm tính 0.5 ngày làm việc theo quyết định
                        actualWorkedDays = actualWorkedDays.add(BigDecimal.valueOf(0.5));
                        break;
                    case UNEXCUSED_ABSENCE:
                        absentDays = absentDays.add(BigDecimal.ONE);
                        break;
                    default:
                        break;
                }

                // Tính giờ làm thực tế
                if (att.getClockInTime() != null && att.getClockOutTime() != null) {
                    long minutes = Duration.between(att.getClockInTime(), att.getClockOutTime()).toMinutes();
                    if (shiftRestStart != null && shiftRestEnd != null) {
                        if (!att.getClockInTime().isAfter(shiftRestStart) && !att.getClockOutTime().isBefore(shiftRestEnd)) {
                            long restMins = Duration.between(shiftRestStart, shiftRestEnd).toMinutes();
                            minutes = Math.max(0, minutes - restMins);
                        }
                    }
                    double hours = Math.max(0, minutes / 60.0);
                    actualWorkHours = actualWorkHours.add(BigDecimal.valueOf(hours));
                } else if (status == AttendanceStatus.MISSING) {
                    actualWorkHours = actualWorkHours.add(BigDecimal.valueOf(4.0));
                } else if (status == AttendanceStatus.BUSINESS_TRIP || status == AttendanceStatus.ADJUSTED || status == AttendanceStatus.PAID_LEAVE) {
                    actualWorkHours = actualWorkHours.add(BigDecimal.valueOf(8.0));
                }
            }

            // 3. Tổng hợp Nghỉ phép
            List<LeaveRequest> leaves = leaveRequestRepository.findAcceptedLeavesByUserIdAndDateRange(
                    user.getUserId(), LeaveRequestStatus.accepted, startOfMonth, endOfMonth);
            BigDecimal paidLeaveDays = BigDecimal.ZERO;
            BigDecimal unpaidLeaveDays = BigDecimal.ZERO;

            for (LeaveRequest leave : leaves) {
                LocalDate from = leave.getFromDate().isBefore(startOfMonth) ? startOfMonth : leave.getFromDate();
                LocalDate to = leave.getToDate().isAfter(endOfMonth) ? endOfMonth : leave.getToDate();

                int daysInMonth = 0;
                for (LocalDate d = from; !d.isAfter(to); d = d.plusDays(1)) {
                    if (shift == null || (isWorkingDay(shift.getShiftId(), d.getDayOfWeek()) && !holidayRepository.existsByDate(d))) {
                        daysInMonth++;
                    }
                }

                if (leave.getPaidLeaveDays() > 0) {
                    int paidDays = Math.min(daysInMonth, leave.getPaidLeaveDays());
                    paidLeaveDays = paidLeaveDays.add(BigDecimal.valueOf(paidDays));
                    int unpaidDays = daysInMonth - paidDays;
                    if (unpaidDays > 0) {
                        unpaidLeaveDays = unpaidLeaveDays.add(BigDecimal.valueOf(unpaidDays));
                    }
                } else {
                    unpaidLeaveDays = unpaidLeaveDays.add(BigDecimal.valueOf(daysInMonth));
                }
            }

            // Đồng bộ thêm nếu có bản ghi PAID_LEAVE / UNPAID_LEAVE trực tiếp từ chấm công
            long directPaidLeaveCount = attendances.stream()
                    .filter(a -> a.getStatus() == AttendanceStatus.PAID_LEAVE)
                    .count();
            if (directPaidLeaveCount > paidLeaveDays.longValue()) {
                paidLeaveDays = BigDecimal.valueOf(directPaidLeaveCount);
            }

            long directUnpaidLeaveCount = attendances.stream()
                    .filter(a -> a.getStatus() == AttendanceStatus.UNPAID_LEAVE)
                    .count();
            if (directUnpaidLeaveCount > unpaidLeaveDays.longValue()) {
                unpaidLeaveDays = BigDecimal.valueOf(directUnpaidLeaveCount);
            }

            // 4. Tổng hợp Tăng ca (OT)
            List<OvertimeRecord> overtimes = overtimeRecordRepository.findAcceptedOvertimesByUserIdAndDateRange(
                    user.getUserId(), OvertimeRecordStatus.accepted, startOfMonth, endOfMonth);
            OvertimeAmounts otTotals = sumOvertimeAmounts(overtimes);
            BigDecimal totalActualOtHours = otTotals.actualHours();
            BigDecimal totalPaidOtHours = otTotals.paidHours();
            List<StaffMonthlyTimesheetResponse.OvertimeDetailDto> otDetailList = new ArrayList<>();

            for (OvertimeRecord ot : overtimes) {
                OvertimeAmounts a = calcOvertimeAmounts(ot);
                double otHours = a.actualHours().doubleValue();
                double paidOt = a.paidHours().doubleValue();
                if (otHours <= 0) continue;

                String otTypeCode;
                String otLabel;
                double multiplier = a.multiplier();
                if (ot.isHoliday()) {
                    if (ot.isNightTime()) {
                        otTypeCode = "HOLIDAY_NIGHT";
                        otLabel = "Ngày lễ - Ban đêm (390%)";
                    } else {
                        otTypeCode = "HOLIDAY_DAY";
                        otLabel = "Ngày lễ - Ban ngày (300%)";
                    }
                } else if (ot.isWeekend()) {
                    if (ot.isNightTime()) {
                        otTypeCode = "WEEKEND_NIGHT";
                        otLabel = "Cuối tuần - Ban đêm (270%)";
                    } else {
                        otTypeCode = "WEEKEND_DAY";
                        otLabel = "Cuối tuần - Ban ngày (200%)";
                    }
                } else {
                    if (ot.isNightTime()) {
                        otTypeCode = "NORMAL_NIGHT";
                        otLabel = "Ngày thường - Ban đêm (200%)";
                    } else {
                        otTypeCode = "NORMAL_DAY";
                        otLabel = "Ngày thường - Ban ngày (150%)";
                    }
                }

                otDetailList.add(StaffMonthlyTimesheetResponse.OvertimeDetailDto.builder()
                        .type(otTypeCode)
                        .label(otLabel)
                        .multiplier(multiplier)
                        .hours(BigDecimal.valueOf(otHours).setScale(2, RoundingMode.HALF_UP).doubleValue())
                        .paidHours(BigDecimal.valueOf(paidOt).setScale(2, RoundingMode.HALF_UP).doubleValue())
                        .build());
            }

            String otDetailsJson = null;
            if (!otDetailList.isEmpty()) {
                try {
                    otDetailsJson = objectMapper.writeValueAsString(otDetailList);
                } catch (Exception e) {
                    log.warn("Lỗi chuyển đổi otDetails sang JSON", e);
                }
            }

            actualWorkedDays = actualWorkedDays.setScale(2, RoundingMode.HALF_UP);
            actualWorkHours = actualWorkHours.setScale(2, RoundingMode.HALF_UP);
            absentDays = absentDays.setScale(2, RoundingMode.HALF_UP);
            paidLeaveDays = paidLeaveDays.setScale(2, RoundingMode.HALF_UP);
            unpaidLeaveDays = unpaidLeaveDays.setScale(2, RoundingMode.HALF_UP);
            totalActualOtHours = totalActualOtHours.setScale(2, RoundingMode.HALF_UP);
            totalPaidOtHours = totalPaidOtHours.setScale(2, RoundingMode.HALF_UP);

            MonthlyTimesheet ts = MonthlyTimesheet.builder()
                    .user(user)
                    .periodMonth(month)
                    .periodYear(year)
                    .standardWorkingDays(standardWorkingDays)
                    .actualWorkedDays(actualWorkedDays)
                    .actualWorkHours(actualWorkHours)
                    .lateCount(lateCount)
                    .totalLateMinutes(totalLateMinutes)
                    .earlyDepartureCount(earlyDepartureCount)
                    .absentDays(absentDays)
                    .paidLeaveDays(paidLeaveDays)
                    .unpaidLeaveDays(unpaidLeaveDays)
                    .totalActualOtHours(totalActualOtHours)
                    .totalPaidOtHours(totalPaidOtHours)
                    .otDetails(otDetailsJson)
                    .status(TimesheetStatus.DRAFT)
                    .build();

            monthlyTimesheetRepository.save(ts);
            calculatedCount++;
        }

        log.info("Tổng hợp bảng chấm công tháng {}/{} hoàn tất cho {} nhân viên bởi {}", month, year, calculatedCount, userRole.getUserId());
        return Map.of(
                "msg", "Tổng hợp bảng chấm công tháng " + month + "/" + year + " thành công",
                "calculatedCount", calculatedCount,
                "status", TimesheetStatus.DRAFT.name()
        );
    }

    @Transactional
    public CompanyMonthlyTimesheetResponse editMonthlyTimesheet(
            UUID timesheetId, MonthlyTimesheetEditRequest request, UserRole userRole) {
        validateHROrExecutive(userRole);

        MonthlyTimesheet ts = monthlyTimesheetRepository.findById(timesheetId)
                .orElseThrow(() -> new AttendanceException(AttendanceErrorCode.TIMESHEET_NOT_FOUND,
                        "Không tìm thấy bản ghi bảng chấm công"));

        if (ts.getStatus() == TimesheetStatus.LOCKED) {
            throw new AttendanceException(AttendanceErrorCode.TIMESHEET_ALREADY_LOCKED,
                    "Bảng chấm công đã được khóa sổ (LOCKED), không thể chỉnh sửa.");
        }

        if (request.getActualWorkedDays() != null) {
            ts.setActualWorkedDays(request.getActualWorkedDays().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getActualWorkHours() != null) {
            ts.setActualWorkHours(request.getActualWorkHours().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getTotalActualOtHours() != null) {
            ts.setTotalActualOtHours(request.getTotalActualOtHours().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getTotalPaidOtHours() != null) {
            ts.setTotalPaidOtHours(request.getTotalPaidOtHours().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getPaidLeaveDays() != null) {
            ts.setPaidLeaveDays(request.getPaidLeaveDays().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getUnpaidLeaveDays() != null) {
            ts.setUnpaidLeaveDays(request.getUnpaidLeaveDays().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getLateCount() != null) {
            ts.setLateCount(request.getLateCount());
        }
        if (request.getTotalLateMinutes() != null) {
            ts.setTotalLateMinutes(request.getTotalLateMinutes());
        }
        if (request.getEarlyDepartureCount() != null) {
            ts.setEarlyDepartureCount(request.getEarlyDepartureCount());
        }
        if (request.getAbsentDays() != null) {
            ts.setAbsentDays(request.getAbsentDays().setScale(2, RoundingMode.HALF_UP));
        }
        if (request.getNote() != null) {
            ts.setNote(request.getNote());
        }

        ts = monthlyTimesheetRepository.save(ts);
        log.info("HR {} đã điều chỉnh bảng công nhân viên {} kỳ {}/{}",
                userRole.getUserId(), ts.getUser() != null ? ts.getUser().getUserId() : null, ts.getPeriodMonth(), ts.getPeriodYear());

        return mapToCompanyResponse(ts);
    }

    @Transactional
    public Map<String, Object> lockMonthlyTimesheet(int month, int year, UserRole userRole) {
        return lockMonthlyTimesheet(month, year, userRole, null);
    }

    /**
     * Chốt sổ bảng chấm công. {@code userIds} rỗng/null = chốt cả tháng (giữ hành vi cũ),
     * có giá trị = chỉ chốt đúng nhóm nhân viên đang tick trên bảng.
     */
    @Transactional
    public Map<String, Object> lockMonthlyTimesheet(int month, int year, UserRole userRole, List<UUID> userIds) {
        validateHeadOfHROrExecutive(userRole);

        boolean scoped = userIds != null && !userIds.isEmpty();
        List<MonthlyTimesheet> list = scoped
                ? monthlyTimesheetRepository.findByPeriodMonthAndPeriodYearAndUser_UserIdIn(month, year, userIds)
                : monthlyTimesheetRepository.findByPeriodMonthAndPeriodYear(month, year);
        if (list.isEmpty()) {
            throw new AttendanceException(AttendanceErrorCode.TIMESHEET_NOT_FOUND,
                    scoped
                            ? "Các nhân viên đã chọn không có bảng chấm công tháng " + month + "/" + year
                            : "Không tìm thấy dữ liệu bảng chấm công tháng " + month + "/" + year);
        }

        boolean allLocked = list.stream().allMatch(t -> t.getStatus() == TimesheetStatus.LOCKED);
        if (allLocked) {
            throw new AttendanceException(AttendanceErrorCode.TIMESHEET_ALREADY_LOCKED,
                    scoped
                            ? "Các bảng công đã chọn đều được khóa sổ trước đó."
                            : "Bảng chấm công tháng " + month + "/" + year + " đã được khóa sổ trước đó.");
        }

        LocalDateTime now = LocalDateTime.now();
        for (MonthlyTimesheet t : list) {
            t.setStatus(TimesheetStatus.LOCKED);
            t.setLockedAt(now);
            t.setLockedBy(userRole.getUserId());
        }
        monthlyTimesheetRepository.saveAll(list);

        log.info("Trưởng phòng HR {} đã chốt sổ (LOCKED) bảng chấm công tháng {}/{} cho {} nhân viên (phạm vi: {})",
                userRole.getUserId(), month, year, list.size(), scoped ? "vùng chọn" : "toàn tháng");

        return Map.of(
                "msg", (scoped ? "Chốt sổ " + list.size() + " bảng công đã chọn tháng " : "Chốt sổ bảng chấm công tháng ")
                        + month + "/" + year + " thành công",
                "lockedCount", list.size(),
                "status", TimesheetStatus.LOCKED.name()
        );
    }

    /**
     * Số giờ OT của 1 bản ghi: giờ thực tế + giờ tính lương (sau hệ số theo ngày/đêm/lễ).
     * Tách ra để DashboardService dùng đúng luật này thay vì copy lại bảng hệ số.
     * ponytail: ceiling là chưa tính hệ số theo ca đêm/nghỉ trưa — thêm ở đây là cả 2 nơi được.
     */
    public record OvertimeAmounts(BigDecimal actualHours, BigDecimal paidHours, double multiplier) {}

    public static OvertimeAmounts calcOvertimeAmounts(OvertimeRecord ot) {
        double otHours = 0.0;
        if (ot.getClockInTime() != null && ot.getClockOutTime() != null) {
            otHours = Duration.between(ot.getClockInTime(), ot.getClockOutTime()).toMinutes() / 60.0;
        } else if (ot.getApprovedStartTime() != null && ot.getApprovedEndTime() != null) {
            otHours = Duration.between(ot.getApprovedStartTime(), ot.getApprovedEndTime()).toMinutes() / 60.0;
        }
        if (otHours <= 0) {
            return new OvertimeAmounts(BigDecimal.ZERO, BigDecimal.ZERO, 0.0);
        }

        double multiplier;
        if (ot.isHoliday()) {
            multiplier = ot.isNightTime() ? 3.9 : 3.0;
        } else if (ot.isWeekend()) {
            multiplier = ot.isNightTime() ? 2.7 : 2.0;
        } else {
            multiplier = ot.isNightTime() ? 2.0 : 1.5;
        }

        return new OvertimeAmounts(
                BigDecimal.valueOf(otHours),
                BigDecimal.valueOf(otHours * multiplier),
                multiplier);
    }

    public static OvertimeAmounts sumOvertimeAmounts(List<OvertimeRecord> overtimes) {
        BigDecimal actual = BigDecimal.ZERO;
        BigDecimal paid = BigDecimal.ZERO;
        for (OvertimeRecord ot : overtimes) {
            OvertimeAmounts a = calcOvertimeAmounts(ot);
            actual = actual.add(a.actualHours());
            paid = paid.add(a.paidHours());
        }
        return new OvertimeAmounts(actual.setScale(2, RoundingMode.HALF_UP), paid.setScale(2, RoundingMode.HALF_UP), 0.0);
    }

    // =================== HELPER & EXCEL BUILDERS ===================

    private void validateHeadOfHROrExecutive(UserRole userRole) {
        String dept = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        String job = userRole.getJob() != null ? userRole.getJob() : "";
        boolean isExecutive = "Executive Leadership".equals(dept);
        boolean isHR = "Human Resources".equals(dept);
        boolean isHead = job.startsWith("Department Head") || job.contains("Head") || job.contains("Manager") || job.contains("Trưởng");
        if (!isExecutive && !(isHR && isHead)
                && !permissionService.hasPermission(userRole.getUserId(), PermissionKey.TIMESHEET_LOCK)) {
            throw new AttendanceException(AttendanceErrorCode.UNAUTHORIZED_ACTION,
                    "Chỉ Trưởng phòng Nhân sự hoặc Ban Giám Đốc mới có quyền chốt sổ bảng chấm công tháng");
        }
    }

    // ponytail: HR/Executive theo role gốc + grant ATTENDANCE_VIEW_ALL (dùng cho xem + xuất bảng công company)
    private void validateCompanyTimesheetView(UserRole userRole) {
        String dept = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        boolean isHR = "Human Resources".equals(dept);
        boolean isExecutive = "Executive Leadership".equals(dept);
        if (!isHR && !isExecutive
                && !permissionService.hasPermission(userRole.getUserId(), PermissionKey.ATTENDANCE_VIEW_ALL)) {
            throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_PERMISSION,
                    "Chỉ phòng Nhân sự (HR) hoặc Ban Giám Đốc mới có quyền thao tác dữ liệu chấm công toàn công ty");
        }
    }

    private void validateDepartmentHeadOrExecutive(UserRole userRole) {
        String job = userRole.getJob() != null ? userRole.getJob() : "";
        String dept = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        boolean isExecutive = "Executive Leadership".equals(dept);
        boolean isHead = job.startsWith("Department Head") || job.contains("Head") || job.contains("Manager");
        boolean hasDeptGrant = permissionService.hasPermission(userRole.getUserId(), PermissionKey.ATTENDANCE_VIEW_DEPT);
        if (!isHead && !isExecutive && !hasDeptGrant) {
            throw new AttendanceException(AttendanceErrorCode.UNAUTHORIZED_ACTION,
                    "Chỉ Trưởng phòng ban, Ban Giám Đốc hoặc người được cấp quyền xem chấm công phòng ban mới có quyền thao tác dữ liệu này");
        }
    }

    private void validateHROrExecutive(UserRole userRole) {
        String dept = userRole.getDepartment() != null ? userRole.getDepartment() : "";
        boolean isHR = "Human Resources".equals(dept);
        boolean isExecutive = "Executive Leadership".equals(dept);
        if (!isHR && !isExecutive) {
            throw new AttendanceException(AttendanceErrorCode.INSUFFICIENT_PERMISSION,
                    "Chỉ phòng Nhân sự (HR) hoặc Ban Giám Đốc mới có quyền thao tác dữ liệu chấm công toàn công ty");
        }
    }

    private List<StaffMonthlyTimesheetResponse.OvertimeDetailDto> parseOtDetails(String json) {
        if (json == null || json.isBlank()) {
            return Collections.emptyList();
        }
        try {
            return objectMapper.readValue(json, new TypeReference<List<StaffMonthlyTimesheetResponse.OvertimeDetailDto>>() {});
        } catch (Exception e) {
            log.warn("Failed to parse otDetails JSON: {}", json, e);
            return Collections.emptyList();
        }
    }

    private StaffMonthlyTimesheetResponse mapToStaffResponse(MonthlyTimesheet entity) {
        return StaffMonthlyTimesheetResponse.builder()
                .timesheetId(entity.getTimesheetId())
                .month(entity.getPeriodMonth())
                .year(entity.getPeriodYear())
                .status(entity.getStatus())
                .note(entity.getNote())
                .attendance(StaffMonthlyTimesheetResponse.AttendanceSummaryDto.builder()
                        .standardWorkingDays(entity.getStandardWorkingDays())
                        .actualWorkedDays(entity.getActualWorkedDays() != null ? entity.getActualWorkedDays().doubleValue() : 0.0)
                        .actualWorkHours(entity.getActualWorkHours() != null ? entity.getActualWorkHours().doubleValue() : 0.0)
                        .lateCount(entity.getLateCount())
                        .totalLateMinutes(entity.getTotalLateMinutes())
                        .earlyDepartureCount(entity.getEarlyDepartureCount())
                        .absentDays(entity.getAbsentDays() != null ? entity.getAbsentDays().doubleValue() : 0.0)
                        .build())
                .leave(StaffMonthlyTimesheetResponse.LeaveSummaryDto.builder()
                        .paidLeaveDays(entity.getPaidLeaveDays() != null ? entity.getPaidLeaveDays().doubleValue() : 0.0)
                        .unpaidLeaveDays(entity.getUnpaidLeaveDays() != null ? entity.getUnpaidLeaveDays().doubleValue() : 0.0)
                        .remainingAnnualLeaveDays(0.0)
                        .build())
                .overtime(StaffMonthlyTimesheetResponse.OvertimeSummaryDto.builder()
                        .totalActualHours(entity.getTotalActualOtHours() != null ? entity.getTotalActualOtHours().doubleValue() : 0.0)
                        .totalPaidHours(entity.getTotalPaidOtHours() != null ? entity.getTotalPaidOtHours().doubleValue() : 0.0)
                        .details(parseOtDetails(entity.getOtDetails()))
                        .build())
                .build();
    }

    private CompanyMonthlyTimesheetResponse mapToCompanyResponse(MonthlyTimesheet entity) {
        User u = entity.getUser();
        String fullName = "";
        String deptName = "";
        String jobTitle = "";
        String empCode = "";
        UUID userId = null;

        if (u != null) {
            userId = u.getUserId();
            empCode = u.getEmployeeCode() != null ? u.getEmployeeCode() : "";
            fullName = ((u.getFirstName() != null ? u.getFirstName() : "") + " " + (u.getLastName() != null ? u.getLastName() : "")).trim();
            if (u.getDepartment() != null) {
                deptName = u.getDepartment().getName();
            }
            if (u.getJob() != null) {
                jobTitle = u.getJob().getTitle();
            }
        }

        return CompanyMonthlyTimesheetResponse.builder()
                .timesheetId(entity.getTimesheetId())
                .userId(userId)
                .employeeCode(empCode)
                .fullName(fullName)
                .department(deptName)
                .job(jobTitle)
                .month(entity.getPeriodMonth())
                .year(entity.getPeriodYear())
                .status(entity.getStatus())
                .note(entity.getNote())
                .lockedAt(entity.getLockedAt())
                .lockedBy(entity.getLockedBy())
                .attendance(StaffMonthlyTimesheetResponse.AttendanceSummaryDto.builder()
                        .standardWorkingDays(entity.getStandardWorkingDays())
                        .actualWorkedDays(entity.getActualWorkedDays() != null ? entity.getActualWorkedDays().doubleValue() : 0.0)
                        .actualWorkHours(entity.getActualWorkHours() != null ? entity.getActualWorkHours().doubleValue() : 0.0)
                        .lateCount(entity.getLateCount())
                        .totalLateMinutes(entity.getTotalLateMinutes())
                        .earlyDepartureCount(entity.getEarlyDepartureCount())
                        .absentDays(entity.getAbsentDays() != null ? entity.getAbsentDays().doubleValue() : 0.0)
                        .build())
                .leave(StaffMonthlyTimesheetResponse.LeaveSummaryDto.builder()
                        .paidLeaveDays(entity.getPaidLeaveDays() != null ? entity.getPaidLeaveDays().doubleValue() : 0.0)
                        .unpaidLeaveDays(entity.getUnpaidLeaveDays() != null ? entity.getUnpaidLeaveDays().doubleValue() : 0.0)
                        .remainingAnnualLeaveDays(0.0)
                        .build())
                .overtime(StaffMonthlyTimesheetResponse.OvertimeSummaryDto.builder()
                        .totalActualHours(entity.getTotalActualOtHours() != null ? entity.getTotalActualOtHours().doubleValue() : 0.0)
                        .totalPaidHours(entity.getTotalPaidOtHours() != null ? entity.getTotalPaidOtHours().doubleValue() : 0.0)
                        .details(parseOtDetails(entity.getOtDetails()))
                        .build())
                .build();
    }

    private byte[] generateStaffTimesheetExcel(List<MonthlyTimesheet> list) {
        try (Workbook workbook = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Bang Cong Ca Nhan");
            sheet.setDisplayGridlines(false);
            final int OFF = 1;
            sheet.setColumnWidth(0, 6 * 256);

            CellStyle headerStyle = createHeaderCellStyle(workbook);
            CellStyle bordered = workbook.createCellStyle();
            bordered.setBorderTop(BorderStyle.THIN);
            bordered.setBorderBottom(BorderStyle.THIN);
            bordered.setBorderLeft(BorderStyle.THIN);
            bordered.setBorderRight(BorderStyle.THIN);
            bordered.setIndention((short) 1);
            bordered.setVerticalAlignment(VerticalAlignment.CENTER);
            Font bodyFont = workbook.createFont();
            bodyFont.setFontName("Times New Roman");
            bordered.setFont(bodyFont);
            String[] columns = {
                "STT", "Tháng/Năm", "Trạng Thái", "Ngày Chuẩn", "Ngày Làm Thực Tế",
                "Giờ Làm Thực Tế", "Đi Muộn (lần)", "Phút Đi Muộn", "Về Sớm (lần)",
                "Vắng Không Phép (ngày)", "Nghỉ Có Lương (ngày)", "Nghỉ Không Lương (ngày)",
                "Giờ OT Thực Tế", "Giờ OT Tính Lương", "Ghi Chú"
            };

            String period = "";
            if (!list.isEmpty()) {
                MonthlyTimesheet first = list.get(0);
                period = "T" + first.getPeriodMonth() + "/" + first.getPeriodYear();
            }
            int rowIdx = 3;
            Row headerRow = sheet.createRow(rowIdx++);
            headerRow.setHeightInPoints(28);
            for (int i = 0; i < columns.length; i++) {
                Cell cell = headerRow.createCell(OFF + i);
                cell.setCellValue(columns[i]);
                cell.setCellStyle(headerStyle);
            }

            int stt = 1;
            for (MonthlyTimesheet t : list) {
                Row row = sheet.createRow(rowIdx++);
                row.setHeightInPoints(28);
                row.createCell(OFF + 0).setCellValue(stt++);
                row.createCell(OFF + 1).setCellValue(t.getPeriodMonth() + "/" + t.getPeriodYear());
                row.createCell(OFF + 2).setCellValue(t.getStatus() == TimesheetStatus.LOCKED ? "Đã chốt" : "Nháp");
                row.createCell(OFF + 3).setCellValue(t.getStandardWorkingDays());
                row.createCell(OFF + 4).setCellValue(t.getActualWorkedDays() != null ? t.getActualWorkedDays().doubleValue() : 0.0);
                row.createCell(OFF + 5).setCellValue(t.getActualWorkHours() != null ? t.getActualWorkHours().doubleValue() : 0.0);
                row.createCell(OFF + 6).setCellValue(t.getLateCount());
                row.createCell(OFF + 7).setCellValue(t.getTotalLateMinutes());
                row.createCell(OFF + 8).setCellValue(t.getEarlyDepartureCount());
                row.createCell(OFF + 9).setCellValue(t.getAbsentDays() != null ? t.getAbsentDays().doubleValue() : 0.0);
                row.createCell(OFF + 10).setCellValue(t.getPaidLeaveDays() != null ? t.getPaidLeaveDays().doubleValue() : 0.0);
                row.createCell(OFF + 11).setCellValue(t.getUnpaidLeaveDays() != null ? t.getUnpaidLeaveDays().doubleValue() : 0.0);
                row.createCell(OFF + 12).setCellValue(t.getTotalActualOtHours() != null ? t.getTotalActualOtHours().doubleValue() : 0.0);
                row.createCell(OFF + 13).setCellValue(t.getTotalPaidOtHours() != null ? t.getTotalPaidOtHours().doubleValue() : 0.0);
                row.createCell(OFF + 14).setCellValue(t.getNote() != null ? t.getNote() : "");
                for (int i = 0; i < columns.length; i++) {
                    row.getCell(OFF + i).setCellStyle(bordered);
                }
            }

            for (int i = 0; i < columns.length; i++) {
                sheet.autoSizeColumn(OFF + i);
            }
            sheet.setColumnWidth(OFF, 8 * 256);

            if (!period.isEmpty()) {
                Row titleRow = sheet.createRow(0);
                Cell titleCell = titleRow.createCell(OFF + 4);
                titleCell.setCellValue("BẢNG CÔNG CÁ NHÂN " + period);
                CellStyle titleStyle = workbook.createCellStyle();
                Font titleFont = workbook.createFont();
                titleFont.setBold(true);
                titleFont.setFontName("Times New Roman");
                titleFont.setFontHeightInPoints((short) 22);
                titleFont.setColor(IndexedColors.DARK_BLUE.getIndex());
                titleStyle.setFont(titleFont);
                titleCell.setCellStyle(titleStyle);
            }

            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            log.error("Failed to generate Staff Monthly Timesheet Excel", e);
            throw new RuntimeErrorException(null);
        }
    }

    private byte[] generateCompanyTimesheetExcel(List<MonthlyTimesheet> list, String sheetName) {
        try (Workbook workbook = new XSSFWorkbook(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet(sheetName.length() > 30 ? sheetName.substring(0, 30) : sheetName);
            // ponytail: tat luoi mac dinh — chi giu vien minh ke
            sheet.setDisplayGridlines(false);

            // ponytail: cot A bo trong lam le trai (~6 don vi); muon rong/hep hon doi OFF
            final int OFF = 1;
            sheet.setColumnWidth(0, 6 * 256);
            CellStyle headerStyle = createHeaderCellStyle(workbook);
            CellStyle bordered = workbook.createCellStyle();
            bordered.setBorderTop(BorderStyle.THIN);
            bordered.setBorderBottom(BorderStyle.THIN);
            bordered.setBorderLeft(BorderStyle.THIN);
            bordered.setBorderRight(BorderStyle.THIN);
            // ponytail: Excel khong co padding — gia lap bang indent trai + nang chieu cao dong (28pt)
            bordered.setIndention((short) 1);
            bordered.setVerticalAlignment(org.apache.poi.ss.usermodel.VerticalAlignment.CENTER);
            Font bodyFont = workbook.createFont();
            bodyFont.setFontName("Times New Roman");
            bordered.setFont(bodyFont);
            String[] columns = {
                "STT", "Mã NV", "Họ và Tên", "Phòng Ban", "Chức Vụ",
                "Tháng/Năm", "Trạng Thái", "Ngày Chuẩn", "Ngày Làm Thực Tế",
                "Giờ Làm Thực Tế", "Đi Muộn (lần)", "Phút Đi Muộn", "Về Sớm (lần)",
                "Vắng Không Phép (ngày)", "Nghỉ Có Lương (ngày)", "Nghỉ Không Lương (ngày)",
                "Giờ OT Thực Tế", "Giờ OT Tính Lương", "Ghi Chú"
            };

            // ponytail: tieu de viet CUOI (sau autoSize) de chu dai khong lam phong cot; STT dem rieng tu 1
            String period = "";
            if (!list.isEmpty()) {
                MonthlyTimesheet first = list.get(0);
                period = "T" + first.getPeriodMonth() + "/" + first.getPeriodYear();
            }
            int rowIdx = 3;
            Row headerRow = sheet.createRow(rowIdx++);
            headerRow.setHeightInPoints(28);
            for (int i = 0; i < columns.length; i++) {
                Cell cell = headerRow.createCell(OFF + i);
                cell.setCellValue(columns[i]);
                cell.setCellStyle(headerStyle);
            }

            int stt = 1;
            for (MonthlyTimesheet t : list) {
                Row row = sheet.createRow(rowIdx++);
                User u = t.getUser();

                row.createCell(OFF + 0).setCellValue(stt++);
                row.createCell(OFF + 1).setCellValue(u != null && u.getEmployeeCode() != null ? u.getEmployeeCode() : "");
                row.createCell(OFF + 2).setCellValue(u != null ? ((u.getFirstName() != null ? u.getFirstName() : "") + " " + (u.getLastName() != null ? u.getLastName() : "")).trim() : "");
                row.createCell(OFF + 3).setCellValue(u != null && u.getDepartment() != null ? u.getDepartment().getName() : "");
                row.createCell(OFF + 4).setCellValue(u != null && u.getJob() != null ? u.getJob().getTitle() : "");
                row.createCell(OFF + 5).setCellValue(t.getPeriodMonth() + "/" + t.getPeriodYear());
                row.createCell(OFF + 6).setCellValue(t.getStatus() == TimesheetStatus.LOCKED ? "Đã chốt" : "Nháp");
                row.createCell(OFF + 7).setCellValue(t.getStandardWorkingDays());
                row.createCell(OFF + 8).setCellValue(t.getActualWorkedDays() != null ? t.getActualWorkedDays().doubleValue() : 0.0);
                row.createCell(OFF + 9).setCellValue(t.getActualWorkHours() != null ? t.getActualWorkHours().doubleValue() : 0.0);
                row.createCell(OFF + 10).setCellValue(t.getLateCount());
                row.createCell(OFF + 11).setCellValue(t.getTotalLateMinutes());
                row.createCell(OFF + 12).setCellValue(t.getEarlyDepartureCount());
                row.createCell(OFF + 13).setCellValue(t.getAbsentDays() != null ? t.getAbsentDays().doubleValue() : 0.0);
                row.createCell(OFF + 14).setCellValue(t.getPaidLeaveDays() != null ? t.getPaidLeaveDays().doubleValue() : 0.0);
                row.createCell(OFF + 15).setCellValue(t.getUnpaidLeaveDays() != null ? t.getUnpaidLeaveDays().doubleValue() : 0.0);
                row.createCell(OFF + 16).setCellValue(t.getTotalActualOtHours() != null ? t.getTotalActualOtHours().doubleValue() : 0.0);
                row.createCell(OFF + 17).setCellValue(t.getTotalPaidOtHours() != null ? t.getTotalPaidOtHours().doubleValue() : 0.0);
                row.createCell(OFF + 18).setCellValue(t.getNote() != null ? t.getNote() : "");
                for (int i = 0; i < columns.length; i++) {
                    if (row.getCell(OFF + i) == null) row.createCell(OFF + i);
                    row.getCell(OFF + i).setCellStyle(bordered);
                }
                // ponytail: row da +1 luc createRow — dong thua o day tao ra dong trang xen ke
                row.setHeightInPoints(28);
            }

            for (int i = 0; i < columns.length; i++) {
                sheet.autoSizeColumn(OFF + i);
            }
            sheet.setColumnWidth(OFF, 8 * 256);
            if (!period.isEmpty()) {
                Row titleRow = sheet.createRow(0);
                Cell titleCell = titleRow.createCell(OFF + 4);
                titleCell.setCellValue("BẢNG TỔNG HỢP CÔNG " + period);
                CellStyle titleStyle = workbook.createCellStyle();
                Font titleFont = workbook.createFont();
                titleFont.setBold(true);
                titleFont.setFontName("Times New Roman");
                titleFont.setFontHeightInPoints((short) 22);
                titleFont.setColor(IndexedColors.DARK_BLUE.getIndex());
                titleStyle.setFont(titleFont);
                titleCell.setCellStyle(titleStyle);
            }

            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            log.error("Failed to generate Company Monthly Timesheet Excel", e);
            throw new RuntimeErrorException(null);
        }
    }

    private CellStyle createHeaderCellStyle(Workbook workbook) {
        CellStyle headerStyle = workbook.createCellStyle();
        Font headerFont = workbook.createFont();
        headerFont.setBold(true);
        headerFont.setFontName("Times New Roman");
        headerFont.setColor(IndexedColors.WHITE.getIndex());
        headerStyle.setFont(headerFont);
        headerStyle.setFillForegroundColor(IndexedColors.DARK_BLUE.getIndex());
        headerStyle.setFillPattern(FillPatternType.SOLID_FOREGROUND);
        headerStyle.setAlignment(HorizontalAlignment.CENTER);
        headerStyle.setVerticalAlignment(org.apache.poi.ss.usermodel.VerticalAlignment.CENTER);
        return headerStyle;
    }
}
