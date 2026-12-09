export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? '';

export interface PageResponse<T> {
  content: T[];
  totalElements: number;
  totalPages: number;
  size: number;
  number: number;
}

export function buildQuery(params: Record<string, any>): string {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== '' && val !== 'ALL') {
      if (Array.isArray(val)) {
        val.forEach(v => q.append(key, String(v)));
      } else {
        q.append(key, String(val));
      }
    }
  });
  const qs = q.toString();
  return qs ? `?${qs}` : '';
}

export function toHHmm(v: any, fallback: any = ''): string {
  if (!v) return fallback;
  const s = String(v);
  const t = s.includes('T') ? (s.split('T')[1] ?? s) : s;
  return t.substring(0, 5);
}

export class ApiError extends Error {
  status: number;
  data: any;

  constructor(status: number, message: string, data?: any) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

let isRefreshing = false;
let refreshSubscribers: ((token: string) => void)[] = [];
let accessToken: string | null = null;

const TOKEN_KEY = 'act_hrm_access_token';

function loadTokenFromStorage(): string | null {
  if (typeof window === 'undefined') return null;
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function saveTokenToStorage(token: string | null) {
  if (typeof window === 'undefined') return;
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore
  }
}

// Initialize from localStorage on module load
if (typeof window !== 'undefined') {
  accessToken = loadTokenFromStorage();
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string | null) {
  accessToken = token;
  saveTokenToStorage(token);
  if (typeof window !== 'undefined') {
    if (token) {
      window.dispatchEvent(new CustomEvent('act-hrm:token-changed'));
    } else {
      window.dispatchEvent(new CustomEvent('act-hrm:logout'));
    }
  }
}

function subscribeTokenRefresh(cb: (token: string) => void) {
  refreshSubscribers.push(cb);
}

function onRefreshed(token: string) {
  refreshSubscribers.map(cb => cb(token));
  refreshSubscribers = [];
}

export async function request<T = any>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = endpoint.startsWith('http') ? endpoint : `${API_BASE_URL}${endpoint}`;
  const token = getAccessToken();

  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const config: RequestInit = {
    ...options,
    headers,
    credentials: 'include'
  };

  let response: Response;
  try {
    response = await fetch(url, config);
  } catch (err: any) {
    throw new ApiError(0, `Không thể kết nối đến máy chủ Backend (${API_BASE_URL || 'nội bộ'}). Vui lòng kiểm tra lại!`);
  }

  if (response.status === 401 && token && !endpoint.includes('/auth/login') && !endpoint.includes('/auth/auto-login')) {
    if (!isRefreshing) {
      isRefreshing = true;
      try {
        const refreshRes = await fetch(`${API_BASE_URL}/auth/auto-login`, {
          method: 'POST',
          credentials: 'include'
        });

        if (refreshRes.ok) {
          const refreshData = await refreshRes.json();
          const newToken = refreshData.accessToken || refreshData.token;
          if (newToken && typeof window !== 'undefined') {
            setAccessToken(newToken);
            isRefreshing = false;
            onRefreshed(newToken);
            headers.set('Authorization', `Bearer ${newToken}`);
            return request<T>(endpoint, { ...options, headers });
          }
        }
      } catch {
        // ignore
      } finally {
        isRefreshing = false;
      }

      if (typeof window !== 'undefined') {
        setAccessToken(null);
        if (window.location.pathname !== '/login') {
          window.location.replace('/login');
        }
      }
    } else {
      return new Promise<T>((resolve) => {
        subscribeTokenRefresh((newToken) => {
          headers.set('Authorization', `Bearer ${newToken}`);
          resolve(request<T>(endpoint, { ...options, headers }));
        });
      });
    }
  }

  if (!response.ok) {
    let errorMsg = `Yêu cầu thất bại (Mã lỗi ${response.status})`;
    let errData: any = null;
    try {
      errData = await response.json();
      if (typeof errData === 'string') {
        errorMsg = errData;
      } else if (errData && errData.message) {
        errorMsg = errData.message;
      } else if (errData && errData.msg) {
        // ponytail: backend GlobalExceptionHandler trả {errorCode, msg} — đọc msg kẻo toast chỉ còn "Mã lỗi 400"
        errorMsg = errData.msg;
      } else if (errData && errData.error) {
        errorMsg = typeof errData.error === 'string' ? errData.error : JSON.stringify(errData.error);
      }
    } catch {
      try {
        const text = await response.text();
        if (text) errorMsg = text;
      } catch {
        // ignore
      }
    }
    throw new ApiError(response.status, errorMsg, errData);
  }

  const contentType = response.headers.get('content-type');
  if (contentType && contentType.includes('application/json')) {
    return (await response.json()) as T;
  }
  const text = await response.text();
  return text as unknown as T;
}

export const apiClient = {
  get: <T = any>(endpoint: string, options?: RequestInit) =>
    request<T>(endpoint, { ...options, method: 'GET' }),

  post: <T = any>(endpoint: string, data?: any, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: data instanceof FormData ? data : JSON.stringify(data)
    }),

  put: <T = any>(endpoint: string, data?: any, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: data instanceof FormData ? data : JSON.stringify(data)
    }),

  patch: <T = any>(endpoint: string, data?: any, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: data instanceof FormData ? data : JSON.stringify(data)
    }),

  delete: <T = any>(endpoint: string, options?: RequestInit) =>
    request<T>(endpoint, { ...options, method: 'DELETE' }),

  upload: <T = any>(endpoint: string, formData: FormData, options?: RequestInit) =>
    request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: formData
    }),

  fetchBlob: async (endpoint: string): Promise<Blob> => {
    const token = getAccessToken();
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE_URL}${endpoint}`;
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);

    const res = await fetch(url, { headers, credentials: 'include' });
    if (!res.ok) {
      throw new Error(`Tải file thất bại (Mã lỗi ${res.status})`);
    }
    return res.blob();
  },

  downloadBlob: async (endpoint: string, defaultFilename = 'download.xlsx') => {
    const blob = await apiClient.fetchBlob(endpoint);
    const downloadUrl = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = downloadUrl;
    a.download = defaultFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(downloadUrl);
    return blob;
  }
};
