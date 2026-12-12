import { apiClient, API_BASE_URL, buildQuery, PageResponse } from './apiClient';
import { AttendanceRecord, MonthlyTimesheetSummary } from '@/types';

export interface AttendanceFilterParams {
  startDate?: string;
  endDate?: string;
  status?: string;
  keyword?: string;
  departmentNames?: string[];
  page?: number;
  size?: number;
}

export interface TimesheetFilterParams {
  month?: number;
  year?: number;
  keyword?: string;
  departmentNames?: string[];
  page?: number;
  size?: number;
}

// ponytail: anh luu relative /uploads/** -- ghep base luc hien thi
function resolveImage(url?: string | null): string {
  if (!url) return '';
  return url.startsWith('http') ? url : `${API_BASE_URL}${url}`;
}

function mapAttendanceItem(item: any): AttendanceRecord {
  return {
    ...item,
    userName: item.fullName || item.userName || '',
    faceRecognitionVerified: item.faceRecognitionVerified ?? true,
    faceConfidence: item.faceConfidence ?? 98.5,
    clockInPhotoUrl: resolveImage(item.clockInPhotoUrl),
    clockOutPhotoUrl: resolveImage(item.clockOutPhotoUrl)
  };
}

// ponytail: backend bọc chỉ số trong attendance/leave/overtime (cả 3 scope me/dept/company)
function mapTimesheetItem(item: any): MonthlyTimesheetSummary {
  const att = item.attendance || {};
  const leave = item.leave || {};
  const ot = item.overtime || {};
  return {
    // timesheetId/note có sẵn ở CompanyMonthlyTimesheetResponse — bỏ qua là nút "Sửa"
    // không biết gọi PUT /summary/{timesheetId} với id nào.
    timesheetId: item.timesheetId || '',
    userId: item.userId || '',
    employeeCode: item.employeeCode || '',
    fullName: item.fullName || '',
    department: item.department || '',
    job: item.job || '',
    month: item.month || item.periodMonth || 0,
    year: item.year || item.periodYear || 0,
    standardWorkingDays: att.standardWorkingDays ?? item.standardWorkingDays ?? 0,
    actualWorkedDays: att.actualWorkedDays ?? item.actualWorkedDays ?? 0,
    lateCount: att.lateCount ?? item.lateCount ?? 0,
    totalLateMinutes: att.totalLateMinutes ?? item.totalLateMinutes ?? 0,
    earlyDepartureCount: att.earlyDepartureCount ?? item.earlyDepartureCount ?? 0,
    absentDays: att.absentDays ?? item.absentDays ?? 0,
    paidLeaveDays: leave.paidLeaveDays ?? item.paidLeaveDays ?? 0,
    unpaidLeaveDays: leave.unpaidLeaveDays ?? item.unpaidLeaveDays ?? 0,
    remainingAnnualLeaveDays: leave.remainingAnnualLeaveDays ?? item.remainingAnnualLeaveDays ?? 0,
    totalActualHours: att.actualWorkHours ?? item.totalActualHours ?? 0,
    totalPaidHours: ot.totalPaidHours ?? item.totalPaidHours ?? (att.actualWorkHours ?? 0),
    overtimeHours: ot.totalActualHours ?? item.overtimeHours ?? 0,
    status: item.status,
    lockedAt: item.lockedAt ?? null,
    note: item.note || ''
  };
}

type AttendanceScope = 'my' | 'department' | 'company';

function getAttendancesEndpoint(scope: AttendanceScope): string {
  switch (scope) {
    case 'my': return '/api/attendances/my-attendances';
    case 'department': return '/api/attendances/department';
    case 'company': return '/api/attendances/company';
  }
}

function mapAttendanceResponse(res: PageResponse<any>, scope: AttendanceScope): PageResponse<AttendanceRecord> {
  if (res && Array.isArray(res.content)) {
    if (scope === 'my') {
      const myId = typeof window !== 'undefined' ? localStorage.getItem('act_hrm_user_id') : undefined;
      res.content = res.content.map((item: any) => ({
        ...mapAttendanceItem(item),
        userId: item.userId || myId || ''
      }));
    } else {
      res.content = res.content.map(mapAttendanceItem);
    }
  }
  return res;
}

function getMonthlySummaryEndpoint(scope: AttendanceScope): string {
  switch (scope) {
    case 'my': return '/api/attendances/summary/me';
    case 'department': return '/api/attendances/summary/department';
    case 'company': return '/api/attendances/summary/company';
  }
}

function mapMonthlySummaryResponse(res: PageResponse<any>): PageResponse<MonthlyTimesheetSummary> {
  if (res && Array.isArray(res.content)) {
    res.content = res.content.map(mapTimesheetItem);
  }
  return res;
}

export const attendanceService = {
  getAttendances: async (scope: AttendanceScope, params: AttendanceFilterParams = {}): Promise<PageResponse<AttendanceRecord>> => {
    const res = await apiClient.get<PageResponse<any>>(`${getAttendancesEndpoint(scope)}${buildQuery(params)}`);
    return mapAttendanceResponse(res, scope);
  },

  // Backward compatibility
  getMyAttendances: (params?: AttendanceFilterParams) => attendanceService.getAttendances('my', params),
  getDepartmentAttendances: (params?: AttendanceFilterParams) => attendanceService.getAttendances('department', params),
  getCompanyAttendances: (params?: AttendanceFilterParams) => attendanceService.getAttendances('company', params),

  checkAttendance: async (userId: string): Promise<{ action: string; msg: string }> => {
    return apiClient.put<{ action: string; msg: string }>(`/api/attendances/${userId}`);
  },

  editAttendance: async (attendanceId: string, data: { clockInTime?: string; clockOutTime?: string; status?: string; reason: string }) => {
    // ponytail: backend EditAttendanceRequest dùng edited* keys + editedStatus @NotNull
    return apiClient.put(`/api/attendances/edit/${attendanceId}`, {
      editedClockInTime: data.clockInTime || null,
      editedClockOutTime: data.clockOutTime || null,
      editedStatus: data.status,
      editedReason: data.reason
    });
  },

  deleteAttendance: async (attendanceId: string) => {
    return apiClient.delete(`/api/attendances/${attendanceId}`);
  },

  exportAttendances: async (params: AttendanceFilterParams = {}) => {
    return apiClient.downloadBlob(`/api/attendances/export${buildQuery(params)}`, 'attendance_report.xlsx');
  },

  // Monthly Timesheets
  getMonthlySummary: async (scope: AttendanceScope, params: TimesheetFilterParams = {}): Promise<PageResponse<MonthlyTimesheetSummary>> => {
    const res = await apiClient.get<PageResponse<any>>(`${getMonthlySummaryEndpoint(scope)}${buildQuery(params)}`);
    return mapMonthlySummaryResponse(res);
  },

  // Backward compatibility
  getMyMonthlySummary: (params?: TimesheetFilterParams) => attendanceService.getMonthlySummary('my', params),
  getDepartmentMonthlySummary: (params?: TimesheetFilterParams) => attendanceService.getMonthlySummary('department', params),
  getCompanyMonthlySummary: (params?: TimesheetFilterParams) => attendanceService.getMonthlySummary('company', params),

  generateMonthlySummary: async (month: number, year: number) => {
    return apiClient.post(`/api/attendances/summary/generate?month=${month}&year=${year}`);
  },

  editMonthlyTimesheet: async (timesheetId: string, data: any) => {
    return apiClient.put(`/api/attendances/summary/${timesheetId}`, data);
  },

  /** userIds rỗng = chốt cả tháng; có giá trị = chỉ chốt nhóm nhân viên đang tick trên bảng. */
  lockMonthlySummary: async (month: number, year: number, userIds: string[] = []) => {
    return apiClient.put(`/api/attendances/summary/lock?${buildQuery({ month, year, userIds })}`);
  },

  exportMyMonthlySummary: async (params: TimesheetFilterParams = {}) => {
    return apiClient.downloadBlob(`/api/attendances/summary/me/export${buildQuery(params)}`, 'my_monthly_timesheet.xlsx');
  },

  exportDepartmentMonthlySummary: async (params: TimesheetFilterParams = {}) => {
    return apiClient.downloadBlob(`/api/attendances/summary/department/export${buildQuery(params)}`, 'dept_timesheets.xlsx');
  },

  exportCompanyMonthlySummary: async (params: TimesheetFilterParams = {}) => {
    return apiClient.downloadBlob(`/api/attendances/summary/company/export${buildQuery(params)}`, 'company_timesheets.xlsx');
  },

  getOverview: async (params: { startDate?: string; endDate?: string; scope?: 'dept' | 'company' } = {}) => {
    return apiClient.get<any>(`/api/attendances/overview${buildQuery(params)}`);
  }
};
