import { apiClient, buildQuery, PageResponse } from './apiClient';
import { LeaveRequest } from '@/types';

export interface LeaveFilterParams {
  fromDate?: string;
  toDate?: string;
  status?: string;
  keyword?: string;
  departmentNames?: string[];
  page?: number;
  size?: number;
}

export interface CreateLeaveRequest {
  fromDate: string;
  toDate: string;
  reason: string;
  paidLeaveDays?: number;
}

type LeaveScope = 'my' | 'department' | 'company';

function getLeavesEndpoint(scope: LeaveScope): string {
  switch (scope) {
    case 'my': return '/api/leave/my-requests';
    case 'department': return '/api/leave/approvals';
    case 'company': return '/api/leave/company';
  }
}

export const leaveService = {
  getLeaves: async (scope: LeaveScope, params: LeaveFilterParams = {}): Promise<PageResponse<LeaveRequest>> => {
    return apiClient.get<PageResponse<LeaveRequest>>(`${getLeavesEndpoint(scope)}${buildQuery(params)}`);
  },

  // Backward compatibility
  getMyLeaves: (params?: LeaveFilterParams) => leaveService.getLeaves('my', params),
  getDepartmentLeaves: (params?: LeaveFilterParams) => leaveService.getLeaves('department', params),
  getCompanyLeaves: (params?: LeaveFilterParams) => leaveService.getLeaves('company', params),

  previewLeave: async (fromDate: string, toDate: string): Promise<any> => {
    return apiClient.get<any>(`/api/leave/preview?fromDate=${fromDate}&toDate=${toDate}`);
  },

  createLeave: async (data: CreateLeaveRequest): Promise<LeaveRequest> => {
    return apiClient.post<LeaveRequest>('/api/leave', data);
  },

  approveLeave: async (requestId: string): Promise<LeaveRequest> => {
    // ponytail: backend HandleLeaveReqApiRequest cần {status, rejectionReason}
    return apiClient.patch<LeaveRequest>(`/api/leave/${requestId}/handle`, {
      status: 'accepted'
    });
  },

  rejectLeave: async (requestId: string, reason: string): Promise<LeaveRequest> => {
    return apiClient.patch<LeaveRequest>(`/api/leave/${requestId}/handle`, {
      status: 'rejected',
      rejectionReason: reason
    });
  },

  cancelLeave: async (requestId: string): Promise<void> => {
    return apiClient.delete(`/api/leave/${requestId}`);
  },

  exportExcel: async (params: LeaveFilterParams = {}): Promise<Blob> => {
    return apiClient.downloadBlob(`/api/leave/export${buildQuery(params)}`);
  }
};
