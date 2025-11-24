/**
 * API 客户端
 */

import { getSessionHeaders } from './session';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function fetchAPI<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  const sessionHeaders = getSessionHeaders();
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...sessionHeaders,
      ...options?.headers,
    },
  });

  if (!response.ok) {
    throw new Error(`API Error: ${response.statusText}`);
  }

  return response.json();
}

export const api = {
  // 获取仪表盘统计
  getDashboardStats: () => fetchAPI<import('./types').DashboardStats>('/api/dashboard/stats'),

  // 获取告警筛选选项
  getAlertFilterOptions: () => {
    return fetchAPI<{
      severities: string[];
      attack_types: string[];
      source_ips: string[];
    }>('/api/alerts/filter-options');
  },

  // 获取告警列表
  getAlerts: (params?: {
    severity?: string;
    attack_type?: string;
    source_ip?: string;
    page?: number;
    page_size?: number;
    sort_by?: string;
    sort_order?: 'asc' | 'desc';
  }) => {
    const searchParams = new URLSearchParams();
    if (params?.severity) searchParams.append('severity', params.severity);
    if (params?.attack_type) searchParams.append('attack_type', params.attack_type);
    if (params?.source_ip) searchParams.append('source_ip', params.source_ip);
    if (params?.page) searchParams.append('page', params.page.toString());
    if (params?.page_size) searchParams.append('page_size', params.page_size.toString());
    if (params?.sort_by) searchParams.append('sort_by', params.sort_by);
    if (params?.sort_order) searchParams.append('sort_order', params.sort_order);

    return fetchAPI<import('./types').AlertListResponse>(
      `/api/alerts?${searchParams.toString()}`
    );
  },

  // 获取时间线趋势
  getTrend: (params?: {
    interval_minutes?: number;
    start_time?: string;
    end_time?: string;
  }) => {
    const searchParams = new URLSearchParams();
    if (params?.interval_minutes) searchParams.append('interval_minutes', params.interval_minutes.toString());
    if (params?.start_time) searchParams.append('start_time', params.start_time);
    if (params?.end_time) searchParams.append('end_time', params.end_time);

    return fetchAPI<import('./types').TrendResponse>(
      `/api/logs/trend?${searchParams.toString()}`
    );
  },

  // 获取日志列表（Explorer）
  getLogs: (params?: {
    search?: string;
    status_code?: number;
    method?: string;
    ip_address?: string;
    start_time?: string;
    end_time?: string;
    url?: string;
    page?: number;
    page_size?: number;
  }) => {
    const searchParams = new URLSearchParams();
    if (params?.search) searchParams.append('search', params.search);
    if (params?.status_code) searchParams.append('status_code', params.status_code.toString());
    if (params?.method) searchParams.append('method', params.method);
    if (params?.ip_address) searchParams.append('ip_address', params.ip_address);
    if (params?.start_time) searchParams.append('start_time', params.start_time);
    if (params?.end_time) searchParams.append('end_time', params.end_time);
    if (params?.url) searchParams.append('url', params.url);
    if (params?.page) searchParams.append('page', params.page.toString());
    if (params?.page_size) searchParams.append('page_size', params.page_size.toString());

    return fetchAPI<import('./types').LogListResponse>(
      `/api/logs/explorer?${searchParams.toString()}`
    );
  },

  // 获取 Facets
  getFacets: (params?: {
    search?: string;
    status_code?: number;
    method?: string;
    ip_address?: string;
    start_time?: string;
    end_time?: string;
    url?: string;
    limit?: number;
  }) => {
    const searchParams = new URLSearchParams();
    if (params?.search) searchParams.append('search', params.search);
    if (params?.status_code) searchParams.append('status_code', params.status_code.toString());
    if (params?.method) searchParams.append('method', params.method);
    if (params?.ip_address) searchParams.append('ip_address', params.ip_address);
    if (params?.start_time) searchParams.append('start_time', params.start_time);
    if (params?.end_time) searchParams.append('end_time', params.end_time);
    if (params?.url) searchParams.append('url', params.url);
    if (params?.limit) searchParams.append('limit', params.limit.toString());

    return fetchAPI<import('./types').FacetsResponse>(
      `/api/logs/facets?${searchParams.toString()}`
    );
  },

  // 上传日志文件
  uploadLogFile: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);

    const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const sessionHeaders = getSessionHeaders();
    const response = await fetch(`${API_BASE_URL}/api/upload`, {
      method: 'POST',
      headers: sessionHeaders,
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || '上传失败');
    }

    return response.json();
  },

  // 获取分析任务状态
  getJobStatus: (jobId: number) => {
    return fetchAPI<import('./types').JobStatusResponse>(`/api/upload/${jobId}/status`);
  },

  // 重置所有数据
  resetAllData: async () => {
    const sessionHeaders = getSessionHeaders();
    const response = await fetch(`${API_BASE_URL}/api/admin/reset-all`, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
        ...sessionHeaders,
      },
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || '重置数据失败');
    }

    return response.json();
  },

  // 清理会话数据
  clearSession: async (sessionId: string) => {
    const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    const response = await fetch(`${API_BASE_URL}/api/session/${sessionId}`, {
      method: 'DELETE',
    });

    if (!response.ok) {
      throw new Error('清理会话数据失败');
    }

    return response.json();
  },
};

