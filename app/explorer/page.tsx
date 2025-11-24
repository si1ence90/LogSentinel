/**
 * Log Explorer 页面
 * 支持通过任意条件分析日志
 */
'use client';

import { useEffect, useState, useCallback } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Search, X, Filter, ChevronLeft, ChevronRight, ChevronDown, ChevronUp, Eye, EyeOff } from 'lucide-react';
import { api } from '@/lib/api';
import { LogEntryResponse, LogListResponse, FacetsResponse } from '@/lib/types';
import { formatDateTime, cn } from '@/lib/utils';
import { AnalysisEvents } from '@/lib/events';

// 状态码颜色映射
function getStatusColor(status: number): string {
  if (status >= 200 && status < 300) return 'text-green-400';
  if (status >= 300 && status < 400) return 'text-blue-400';
  if (status >= 400 && status < 500) return 'text-yellow-400';
  if (status >= 500) return 'text-red-400';
  return 'text-zinc-400';
}

// 清理和格式化原始日志
function sanitizeRawLog(rawLog: string | null | undefined): string {
  if (!rawLog) return '';
  
  // 检测是否包含大量二进制/十六进制转义序列
  const hexEscapePattern = /\\x[0-9a-fA-F]{2}/g;
  const hexMatches = rawLog.match(hexEscapePattern);
  const hexRatio = hexMatches ? hexMatches.length / rawLog.length : 0;
  
  // 如果超过 30% 是十六进制转义序列，认为是二进制数据
  if (hexRatio > 0.3) {
    // 尝试提取可读部分
    const readableParts = rawLog
      .split(/\\x[0-9a-fA-F]{2}/)
      .filter(part => part.trim().length > 0 && /[\x20-\x7E]/.test(part))
      .join(' ');
    
    if (readableParts.length > 0) {
      return `[二进制数据] ${readableParts.substring(0, 200)}${readableParts.length > 200 ? '...' : ''}`;
    } else {
      return '[二进制数据，无法显示]';
    }
  }
  
  // 清理常见的转义序列，但保留可读内容
  let cleaned = rawLog
    .replace(/\\x[0-9a-fA-F]{2}/g, '') // 移除十六进制转义
    .replace(/\\n/g, ' ') // 换行符转为空格
    .replace(/\\t/g, ' ') // 制表符转为空格
    .replace(/\s+/g, ' ') // 多个空格合并为一个
    .trim();
  
  // 限制长度
  if (cleaned.length > 500) {
    cleaned = cleaned.substring(0, 500) + '...';
  }
  
  return cleaned;
}

// 检查是否为二进制数据
function isBinaryData(rawLog: string | null | undefined): boolean {
  if (!rawLog) return false;
  const hexEscapePattern = /\\x[0-9a-fA-F]{2}/g;
  const hexMatches = rawLog.match(hexEscapePattern);
  const hexRatio = hexMatches ? hexMatches.length / rawLog.length : 0;
  return hexRatio > 0.3;
}

export default function ExplorerPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  
  // 从 URL 参数初始化状态
  const getInitialFilters = () => ({
    search: searchParams.get('search') || '',
    status_code: searchParams.get('status_code') || '',
    method: searchParams.get('method') || '',
    ip_address: searchParams.get('ip_address') || searchParams.get('ip') || '', // 兼容旧参数名
    url: searchParams.get('url') || '',
    start_time: searchParams.get('start_time') || '',
    end_time: searchParams.get('end_time') || '',
  });

  const [filters, setFilters] = useState(getInitialFilters());

  const [logs, setLogs] = useState<LogEntryResponse[]>([]);
  const [facets, setFacets] = useState<FacetsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedLogs, setExpandedLogs] = useState<Set<number>>(new Set());
  const [pagination, setPagination] = useState({
    page: parseInt(searchParams.get('page') || '1'),
    pageSize: 50,
    total: 0,
    totalPages: 0,
  });
  
  // 切换日志展开/折叠
  const toggleLogExpand = (logId: number) => {
    const newExpanded = new Set(expandedLogs);
    if (newExpanded.has(logId)) {
      newExpanded.delete(logId);
    } else {
      newExpanded.add(logId);
    }
    setExpandedLogs(newExpanded);
  };

  // 更新 URL 参数
  const updateURL = useCallback((newFilters: typeof filters, page: number = 1) => {
    const params = new URLSearchParams();
    Object.entries(newFilters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    if (page > 1) params.set('page', page.toString());
    router.push(`/explorer?${params.toString()}`);
  }, [router]);

  // 获取日志数据
  const fetchLogs = useCallback(async () => {
    setLoading(true);
    try {
      const params: any = {
        page: pagination.page,
        page_size: pagination.pageSize,
      };

      if (filters.search) params.search = filters.search;
      if (filters.status_code) params.status_code = parseInt(filters.status_code);
      if (filters.method) params.method = filters.method;
      if (filters.ip_address) params.ip_address = filters.ip_address;
      if (filters.url) params.url = filters.url;
      if (filters.start_time) params.start_time = filters.start_time;
      if (filters.end_time) params.end_time = filters.end_time;

      const [logsResponse, facetsResponse] = await Promise.all([
        api.getLogs(params),
        api.getFacets(params),
      ]);

      setLogs(logsResponse.items);
      setFacets(facetsResponse);
      setPagination({
        ...pagination,
        total: logsResponse.total,
        totalPages: logsResponse.total_pages,
      });
    } catch (error) {
      console.error('Failed to fetch logs:', error);
    } finally {
      setLoading(false);
    }
  }, [filters, pagination.page, pagination.pageSize]);

  // 监听 URL 参数变化
  useEffect(() => {
    const newFilters = getInitialFilters();
    setFilters(newFilters);
    setPagination({
      ...pagination,
      page: parseInt(searchParams.get('page') || '1'),
    });
  }, [searchParams]);

  useEffect(() => {
    fetchLogs();
    // 每30秒自动刷新一次（以便获取新上传文件的分析结果）
    const interval = setInterval(fetchLogs, 30000);
    
    // 监听分析完成事件
    const cleanup = AnalysisEvents.onAnalysisComplete(() => {
      fetchLogs();
    });
    
    return () => {
      clearInterval(interval);
      cleanup();
    };
  }, [fetchLogs]);

  // 处理筛选条件变化
  const handleFilterChange = (key: keyof typeof filters, value: string) => {
    const newFilters = { ...filters, [key]: value };
    setFilters(newFilters);
    setPagination({ ...pagination, page: 1 });
    updateURL(newFilters, 1);
  };

  // 添加 Facet 到筛选器
  const handleFacetClick = (type: 'ip' | 'url', value: string) => {
    if (type === 'ip') {
      handleFilterChange('ip_address', value);
    } else {
      handleFilterChange('url', value);
    }
  };

  // 清除筛选条件
  const clearFilter = (key: keyof typeof filters) => {
    handleFilterChange(key, '');
  };

  // 分页
  const handlePageChange = (newPage: number) => {
    if (newPage >= 1 && newPage <= pagination.totalPages) {
      setPagination({ ...pagination, page: newPage });
      updateURL(filters, newPage);
    }
  };

  return (
    <div className="flex h-full gap-4 overflow-hidden">
      {/* 左侧 Facets */}
      <div className="w-72 flex-shrink-0 flex flex-col gap-4 overflow-hidden">
        <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 p-4 flex flex-col overflow-hidden">
          <h3 className="text-sm font-semibold text-white mb-3 flex-shrink-0">Top IP 地址</h3>
          <div className="space-y-1.5 flex-1 overflow-y-auto min-h-0">
            {facets?.top_ips.length ? (
              facets.top_ips.map((item) => (
                <button
                  key={item.value}
                  onClick={() => handleFacetClick('ip', item.value)}
                  className="w-full text-left px-2.5 py-1.5 rounded hover:bg-zinc-800 transition-colors group"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-zinc-300 group-hover:text-zinc-100 truncate flex-1">{item.value}</span>
                    <span className="text-xs text-zinc-500 group-hover:text-zinc-400 flex-shrink-0">{item.count}</span>
                  </div>
                </button>
              ))
            ) : (
              <p className="text-xs text-zinc-500">暂无数据</p>
            )}
          </div>
        </div>

        <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 p-4 flex flex-col overflow-hidden flex-1 min-h-0">
          <h3 className="text-sm font-semibold text-white mb-3 flex-shrink-0">Top URL</h3>
          <div className="space-y-1.5 flex-1 overflow-y-auto min-h-0">
            {facets?.top_urls.length ? (
              facets.top_urls.map((item) => (
                <button
                  key={item.value}
                  onClick={() => handleFacetClick('url', item.value)}
                  className="w-full text-left px-2.5 py-1.5 rounded hover:bg-zinc-800 transition-colors group"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-zinc-300 group-hover:text-zinc-100 truncate flex-1">
                      {item.value}
                    </span>
                    <span className="text-xs text-zinc-500 group-hover:text-zinc-400 ml-2 flex-shrink-0">{item.count}</span>
                  </div>
                </button>
              ))
            ) : (
              <p className="text-xs text-zinc-500">暂无数据</p>
            )}
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 flex flex-col space-y-4 min-w-0 overflow-hidden">
        {/* 搜索栏和过滤器 */}
        <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 p-4 space-y-4 flex-shrink-0">
          {/* 搜索框 */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-zinc-400" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => handleFilterChange('search', e.target.value)}
              placeholder="搜索日志（URL、User-Agent、Raw Log）..."
              className="w-full pl-10 pr-4 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* 过滤器组 */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {/* 状态码 */}
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">状态码</label>
              <div className="relative">
                <input
                  type="number"
                  value={filters.status_code}
                  onChange={(e) => handleFilterChange('status_code', e.target.value)}
                  placeholder="如: 404"
                  className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                {filters.status_code && (
                  <button
                    onClick={() => clearFilter('status_code')}
                    className="absolute right-2 top-1/2 transform -translate-y-1/2"
                  >
                    <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                  </button>
                )}
              </div>
            </div>

            {/* HTTP 方法 */}
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">方法</label>
              <select
                value={filters.method}
                onChange={(e) => handleFilterChange('method', e.target.value)}
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">全部</option>
                <option value="GET">GET</option>
                <option value="POST">POST</option>
                <option value="PUT">PUT</option>
                <option value="DELETE">DELETE</option>
                <option value="PATCH">PATCH</option>
                <option value="HEAD">HEAD</option>
                <option value="OPTIONS">OPTIONS</option>
              </select>
            </div>

            {/* IP 地址 */}
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">IP 地址</label>
              <div className="relative">
                <input
                  type="text"
                  value={filters.ip_address}
                  onChange={(e) => handleFilterChange('ip_address', e.target.value)}
                  placeholder="如: 192.168.1.1"
                  className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                {filters.ip_address && (
                  <button
                    onClick={() => clearFilter('ip_address')}
                    className="absolute right-2 top-1/2 transform -translate-y-1/2"
                  >
                    <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                  </button>
                )}
              </div>
            </div>

            {/* URL */}
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">URL</label>
              <div className="relative">
                <input
                  type="text"
                  value={filters.url}
                  onChange={(e) => handleFilterChange('url', e.target.value)}
                  placeholder="URL 关键词"
                  className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                {filters.url && (
                  <button
                    onClick={() => clearFilter('url')}
                    className="absolute right-2 top-1/2 transform -translate-y-1/2"
                  >
                    <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* 时间范围 */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">开始时间</label>
              <input
                type="datetime-local"
                value={filters.start_time}
                onChange={(e) => handleFilterChange('start_time', e.target.value)}
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="text-xs text-zinc-400 mb-1 block">结束时间</label>
              <input
                type="datetime-local"
                value={filters.end_time}
                onChange={(e) => handleFilterChange('end_time', e.target.value)}
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>
        </div>

        {/* 日志列表 */}
        <div className="flex-1 bg-zinc-900/50 rounded-lg border border-zinc-800 overflow-hidden flex flex-col min-h-0">
          {loading ? (
            <div className="flex-1 flex items-center justify-center">
              <p className="text-zinc-400">加载中...</p>
            </div>
          ) : logs.length === 0 ? (
            <div className="flex-1 flex items-center justify-center">
              <p className="text-zinc-400">暂无日志数据</p>
            </div>
          ) : (
            <>
              <div className="flex-1 overflow-y-auto min-h-0">
                <div className="divide-y divide-zinc-800">
                  {logs.map((log) => {
                    const isExpanded = expandedLogs.has(log.id);
                    const hasRawLog = log.raw_log && log.raw_log.trim().length > 0;
                    const isBinary = hasRawLog && isBinaryData(log.raw_log);
                    const sanitizedLog = hasRawLog ? sanitizeRawLog(log.raw_log) : '';
                    
                    return (
                      <div
                        key={log.id}
                        className="p-4 hover:bg-zinc-800/50 transition-colors border-b border-zinc-800/50"
                      >
                        <div className="flex items-start gap-4">
                          <div className="flex-shrink-0 w-36">
                            <div className="text-xs text-zinc-400 mb-1.5 font-mono">
                              {formatDateTime(log.timestamp)}
                            </div>
                            <div className="flex items-center gap-2 mb-2">
                              <span className={cn('text-xs font-semibold px-2 py-0.5 rounded', getStatusColor(log.status_code))}>
                                {log.status_code}
                              </span>
                              <span className="text-xs text-zinc-500 font-mono">
                                {log.method}
                              </span>
                            </div>
                            {log.response_size && (
                              <div className="text-xs text-zinc-500 font-mono">
                                {log.response_size > 1024 
                                  ? `${(log.response_size / 1024).toFixed(1)} KB`
                                  : `${log.response_size} B`}
                              </div>
                            )}
                          </div>
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-1.5">
                              <span className="text-sm font-mono text-zinc-300 font-medium">
                                {log.ip_address}
                              </span>
                            </div>
                            <div className="text-sm text-zinc-400 font-mono break-words mb-1.5 line-clamp-2">
                              {log.url}
                            </div>
                            {log.user_agent && (
                              <div className="text-xs text-zinc-500 mb-2 line-clamp-1" title={log.user_agent}>
                                {log.user_agent}
                              </div>
                            )}
                            
                            {/* 原始日志显示 */}
                            {hasRawLog && (
                              <div className="mt-2">
                                <button
                                  onClick={() => toggleLogExpand(log.id)}
                                  className="flex items-center gap-1 text-xs text-zinc-400 hover:text-zinc-300 transition-colors"
                                >
                                  {isExpanded ? (
                                    <>
                                      <ChevronUp className="h-3 w-3" />
                                      <span>隐藏原始日志</span>
                                    </>
                                  ) : (
                                    <>
                                      <ChevronDown className="h-3 w-3" />
                                      <span>显示原始日志</span>
                                      {isBinary && (
                                        <span className="ml-1 px-1.5 py-0.5 bg-yellow-600/20 text-yellow-400 text-xs rounded">
                                          二进制
                                        </span>
                                      )}
                                    </>
                                  )}
                                </button>
                                
                                {isExpanded && (
                                  <div className="mt-2 p-3 bg-zinc-950 border border-zinc-700 rounded-lg">
                                    {isBinary ? (
                                      <div className="space-y-2">
                                        <div className="text-xs text-yellow-400 mb-2">
                                          ⚠️ 检测到二进制数据，已清理显示
                                        </div>
                                        <div className="text-xs font-mono text-zinc-400 break-all whitespace-pre-wrap">
                                          {sanitizedLog}
                                        </div>
                                      </div>
                                    ) : (
                                      <div className="text-xs font-mono text-zinc-400 break-all whitespace-pre-wrap max-h-60 overflow-y-auto">
                                        {log.raw_log}
                                      </div>
                                    )}
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 分页 */}
              <div className="flex items-center justify-between p-4 border-t border-zinc-800">
                <div className="text-sm text-zinc-400">
                  共 {pagination.total} 条记录，第 {pagination.page} / {pagination.totalPages} 页
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handlePageChange(pagination.page - 1)}
                    disabled={pagination.page === 1}
                    className="p-2 bg-zinc-800 hover:bg-zinc-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg transition-colors"
                  >
                    <ChevronLeft className="h-4 w-4 text-zinc-300" />
                  </button>
                  <button
                    onClick={() => handlePageChange(pagination.page + 1)}
                    disabled={pagination.page >= pagination.totalPages}
                    className="p-2 bg-zinc-800 hover:bg-zinc-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg transition-colors"
                  >
                    <ChevronRight className="h-4 w-4 text-zinc-300" />
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
