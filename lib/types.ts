/**
 * API 类型定义
 */

export interface DashboardStats {
  total_requests: number;
  total_alerts: number;
  unique_ips: number;
  alerts_by_severity: Record<string, number>;
  alerts_by_type: Record<string, number>;
  top_attackers: Array<{
    ip_address: string;
    alert_count: number;
  }>;
}

export interface AlertResponse {
  id: number;
  timestamp: string;
  severity: string;
  attack_type: string;
  ip_address: string;
  url: string;
  method: string;
  matched_substring: string;
  description: string | null;
  log_entry_id: number | null;
  raw_log?: string | null;  // 原始日志
}

export interface AlertListResponse {
  items: AlertResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface TimeSeriesPoint {
  timestamp: string;
  total_traffic: number;
  attack_traffic: number;
}

export interface TrendResponse {
  data: TimeSeriesPoint[];
  interval: string;
}

export type Severity = 'Critical' | 'High' | 'Medium' | 'Low';

export type AttackType =
  | 'SQL Injection'
  | 'Cross-Site Scripting'
  | 'Remote Code Execution'
  | 'Local File Inclusion'
  | 'Path Traversal'
  | 'Webshell'
  | 'Scanner'
  | 'Brute Force'
  | 'Data Exfiltration'
  | 'Sensitive Access'
  | 'Unknown';

export interface LogEntryResponse {
  id: number;
  timestamp: string;
  ip_address: string;
  method: string;
  url: string;
  status_code: number;
  response_size: number | null;
  referer: string | null;
  user_agent: string | null;
  raw_log: string | null;
}

export interface LogListResponse {
  items: LogEntryResponse[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface FacetItem {
  value: string;
  count: number;
}

export interface FacetsResponse {
  top_ips: FacetItem[];
  top_urls: FacetItem[];
}

export interface UploadResponse {
  job_id: number;
  filename: string;
  status: string;
  message: string;
}

export interface JobStatusResponse {
  job_id: number;
  filename: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  total_logs: number | null;
  total_alerts: number | null;
  processed_logs: number | null;
  processed_bytes: number | null;
  file_size: number | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

