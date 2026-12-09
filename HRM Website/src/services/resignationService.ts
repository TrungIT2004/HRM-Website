import { apiClient, buildQuery, PageResponse } from './apiClient';

export interface ResignationResponse {
  resignationId: string;
  userId: string;
  fullName: string;
  employeeCode: string;
  departmentName: string;
  jobTitle: string;
  contractType: string;
  requestDate: string;
  lastWorkingDate: string;
  noticePeriodDays: number;
  isCompliantNotice: boolean;
  reason: string;
  status: 'PENDING' | 'MANAGER_APPROVED' | 'MANAGER_REJECTED' | 'APPROVED' | 'REJECTED' | 'CANCELLED' | 'COMPLETED';
  managerComment?: string;
  managerApprovedAt?: string;
  executiveComment?: string;
  executiveApprovedAt?: string;
  hrComment?: string;
  hrReviewedAt?: string;
}

export interface CreateResignationPayload {
  lastWorkingDate: string;
  reason: string;
}

export interface TransferResignationPayload {
  resignationId: string;
  status: 'MANAGER_APPROVED' | 'MANAGER_REJECTED';
  managerComment?: string;
}

export interface ApproveResignationPayload {
  resignationId: string;
  status: 'APPROVED' | 'REJECTED';
  executiveComment?: string;
}

export const resignationService = {
  submitResignation: async (payload: CreateResignationPayload): Promise<ResignationResponse> => {
    return apiClient.post<ResignationResponse>('/api/resignations', payload);
  },

  getMyRequests: async (params: { page?: number; size?: number } = {}): Promise<PageResponse<ResignationResponse>> => {
    return apiClient.get<PageResponse<ResignationResponse>>(`/api/resignations/my-requests${buildQuery(params)}`);
  },

  getApprovals: async (params: { page?: number; size?: number } = {}): Promise<PageResponse<ResignationResponse>> => {
    return apiClient.get<PageResponse<ResignationResponse>>(`/api/resignations/approvals${buildQuery(params)}`);
  },

  getCompanyRequests: async (params: { status?: string; page?: number; size?: number } = {}): Promise<PageResponse<ResignationResponse>> => {
    return apiClient.get<PageResponse<ResignationResponse>>(`/api/resignations/company${buildQuery(params)}`);
  },

  transferResignation: async (payload: TransferResignationPayload): Promise<ResignationResponse> => {
    return apiClient.put<ResignationResponse>('/api/resignations/transfer', payload);
  },

  approveResignation: async (payload: ApproveResignationPayload): Promise<ResignationResponse> => {
    return apiClient.put<ResignationResponse>('/api/resignations/approve', payload);
  },

  cancelResignation: async (resignationId: string): Promise<{ message: string }> => {
    return apiClient.patch<{ message: string }>(`/api/resignations/${resignationId}/cancel`);
  }
};
