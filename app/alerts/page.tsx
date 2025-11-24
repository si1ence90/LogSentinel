/**
 * 告警列表页面
 */
'use client';

import { useEffect, useState, useMemo } from 'react';
import { AlertTriangle, Filter, ChevronLeft, ChevronRight, X, ArrowUp, ArrowDown, ArrowUpDown } from 'lucide-react';
import { api } from '@/lib/api';
import { AlertResponse, AlertListResponse } from '@/lib/types';
import { AlertDetailDrawer } from '@/components/AlertDetailDrawer';
import { Badge } from '@/components/ui/Badge';
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '@/components/ui/Table';
import { formatDateTime, normalizeSeverity, normalizeAttackType } from '@/lib/utils';
import { AnalysisEvents } from '@/lib/events';

// 截断 URL 显示
function truncateUrl(url: string, maxLength: number = 50): string {
  if (url.length <= maxLength) return url;
  return url.substring(0, maxLength) + '...';
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<AlertResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedAlert, setSelectedAlert] = useState<AlertResponse | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [pagination, setPagination] = useState({
    page: 1,
    pageSize: 20,
    total: 0,
    totalPages: 0,
  });

  // 筛选状态
  const [filters, setFilters] = useState({
    severity: '',
    attack_type: '',
    source_ip: '',
  });

  // 排序状态（默认按严重程度降序）
  const [sortConfig, setSortConfig] = useState<{
    sort_by: 'severity' | 'timestamp' | null;
    sort_order: 'asc' | 'desc';
  }>({
    sort_by: 'severity',
    sort_order: 'desc',
  });

  // 筛选选项（从当前数据中提取）
  const [filterOptions, setFilterOptions] = useState<{
    severities: string[];
    attack_types: string[];
    source_ips: string[];
  }>({
    severities: [],
    attack_types: [],
    source_ips: [],
  });

  // 从当前告警数据中提取筛选选项
  const availableOptions = useMemo(() => {
    const severities = new Set<string>();
    const attackTypes = new Set<string>();
    const sourceIps = new Set<string>();

    alerts.forEach((alert) => {
      if (alert.severity) severities.add(alert.severity);
      if (alert.attack_type) attackTypes.add(alert.attack_type);
      if (alert.ip_address) sourceIps.add(alert.ip_address);
    });

    return {
      severities: Array.from(severities).sort(),
      attack_types: Array.from(attackTypes).sort(),
      source_ips: Array.from(sourceIps).sort(),
    };
  }, [alerts]);

  // 获取筛选选项（从后端）
  const fetchFilterOptions = async () => {
    try {
      const options = await api.getAlertFilterOptions();
      setFilterOptions(options);
    } catch (error) {
      console.error('Failed to fetch filter options:', error);
      // 如果后端失败，使用从当前数据提取的选项
      setFilterOptions(availableOptions);
    }
  };

  // 获取告警列表
  const fetchAlerts = async () => {
    setLoading(true);
    try {
      const params: any = {
        page: pagination.page,
        page_size: pagination.pageSize,
      };

      if (filters.severity) params.severity = filters.severity;
      if (filters.attack_type) params.attack_type = filters.attack_type;
      if (filters.source_ip) params.source_ip = filters.source_ip;

      // 添加排序参数
      if (sortConfig.sort_by) {
        params.sort_by = sortConfig.sort_by;
        params.sort_order = sortConfig.sort_order;
      }

      const response: AlertListResponse = await api.getAlerts(params);
      setAlerts(response.items);
      setPagination({
        ...pagination,
        total: response.total,
        totalPages: response.total_pages,
      });
    } catch (error) {
      console.error('Failed to fetch alerts:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
    fetchFilterOptions();
    // 每30秒自动刷新一次（以便获取新上传文件的分析结果）
    const interval = setInterval(() => {
      fetchAlerts();
      fetchFilterOptions();
    }, 30000);
    
    // 监听分析完成事件
    const cleanup = AnalysisEvents.onAnalysisComplete(() => {
      fetchAlerts();
      fetchFilterOptions();
    });
    
    return () => {
      clearInterval(interval);
      cleanup();
    };
  }, [pagination.page, filters, sortConfig]);

  // 使用后端选项，如果为空则使用从当前数据提取的选项
  const effectiveOptions = {
    severities: filterOptions.severities.length > 0 ? filterOptions.severities : availableOptions.severities,
    attack_types: filterOptions.attack_types.length > 0 ? filterOptions.attack_types : availableOptions.attack_types,
    source_ips: filterOptions.source_ips.length > 0 ? filterOptions.source_ips : availableOptions.source_ips,
  };

  // 过滤后的自动完成选项（基于输入）
  const [attackTypeSuggestions, setAttackTypeSuggestions] = useState<string[]>([]);
  const [sourceIpSuggestions, setSourceIpSuggestions] = useState<string[]>([]);
  const [showAttackTypeSuggestions, setShowAttackTypeSuggestions] = useState(false);
  const [showSourceIpSuggestions, setShowSourceIpSuggestions] = useState(false);

  // 更新自动完成建议
  useEffect(() => {
    if (filters.attack_type) {
      const filtered = effectiveOptions.attack_types.filter((type) =>
        type.toLowerCase().includes(filters.attack_type.toLowerCase())
      );
      setAttackTypeSuggestions(filtered.slice(0, 10));
      setShowAttackTypeSuggestions(filtered.length > 0 && filters.attack_type.length > 0);
    } else {
      setAttackTypeSuggestions([]);
      setShowAttackTypeSuggestions(false);
    }
  }, [filters.attack_type, effectiveOptions.attack_types]);

  useEffect(() => {
    if (filters.source_ip) {
      const filtered = effectiveOptions.source_ips.filter((ip) =>
        ip.includes(filters.source_ip)
      );
      setSourceIpSuggestions(filtered.slice(0, 10));
      setShowSourceIpSuggestions(filtered.length > 0 && filters.source_ip.length > 0);
    } else {
      setSourceIpSuggestions([]);
      setShowSourceIpSuggestions(false);
    }
  }, [filters.source_ip, effectiveOptions.source_ips]);

  // 处理行点击
  const handleRowClick = (alert: AlertResponse) => {
    setSelectedAlert(alert);
    setIsDrawerOpen(true);
  };

  // 处理分页
  const handlePageChange = (newPage: number) => {
    if (newPage >= 1 && newPage <= pagination.totalPages) {
      setPagination({ ...pagination, page: newPage });
    }
  };

  // 处理排序
  const handleSort = (field: 'severity' | 'timestamp', e?: React.MouseEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    
    setSortConfig(prev => {
      if (prev.sort_by === field) {
        // 如果点击的是当前排序字段，切换排序方向
        return {
          sort_by: field,
          sort_order: prev.sort_order === 'asc' ? 'desc' : 'asc',
        };
      } else {
        // 如果点击的是新字段，设置为降序
        return {
          sort_by: field,
          sort_order: 'desc',
        };
      }
    });
    // 重置到第一页
    setPagination(prev => ({ ...prev, page: 1 }));
  };

  // 获取排序图标
  const getSortIcon = (field: 'severity' | 'timestamp') => {
    if (sortConfig.sort_by !== field) {
      return <ArrowUpDown className="h-4 w-4 text-zinc-500" />;
    }
    if (sortConfig.sort_order === 'asc') {
      return <ArrowUp className="h-4 w-4 text-blue-500" />;
    }
    return <ArrowDown className="h-4 w-4 text-blue-500" />;
  };

  return (
    <div className="space-y-6">
      {/* 页面标题 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <AlertTriangle className="h-6 w-6 text-red-500" />
          <h1 className="text-2xl font-bold text-white">告警研判</h1>
        </div>
      </div>

      {/* 筛选栏 */}
      <div className="flex items-center gap-4 p-4 bg-zinc-900/50 rounded-lg border border-zinc-800">
        <Filter className="h-5 w-5 text-zinc-400" />
        <div className="flex-1 grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="relative">
            <label className="text-sm text-zinc-400 mb-1 block">严重程度</label>
            <div className="relative">
              <select
                value={filters.severity}
                onChange={(e) => {
                  setFilters({ ...filters, severity: e.target.value });
                  setPagination({ ...pagination, page: 1 });
                }}
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">全部</option>
                {effectiveOptions.severities.map((severity) => (
                  <option key={severity} value={severity}>
                    {severity}
                  </option>
                ))}
              </select>
              {filters.severity && (
                <button
                  onClick={() => {
                    setFilters({ ...filters, severity: '' });
                    setPagination({ ...pagination, page: 1 });
                  }}
                  className="absolute right-8 top-1/2 transform -translate-y-1/2"
                >
                  <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                </button>
              )}
            </div>
          </div>

          <div className="relative">
            <label className="text-sm text-zinc-400 mb-1 block">攻击类型</label>
            <div className="relative">
              <input
                type="text"
                value={filters.attack_type}
                onChange={(e) => {
                  setFilters({ ...filters, attack_type: e.target.value });
                  setPagination({ ...pagination, page: 1 });
                }}
                onFocus={() => {
                  if (filters.attack_type) {
                    setShowAttackTypeSuggestions(true);
                  }
                }}
                onBlur={() => {
                  // 延迟隐藏，以便点击建议项
                  setTimeout(() => setShowAttackTypeSuggestions(false), 200);
                }}
                placeholder="输入攻击类型..."
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              {filters.attack_type && (
                <button
                  onClick={() => {
                    setFilters({ ...filters, attack_type: '' });
                    setPagination({ ...pagination, page: 1 });
                  }}
                  className="absolute right-2 top-1/2 transform -translate-y-1/2"
                >
                  <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                </button>
              )}
              {/* 自动完成下拉列表 */}
              {showAttackTypeSuggestions && attackTypeSuggestions.length > 0 && (
                <div className="absolute z-10 w-full mt-1 bg-zinc-800 border border-zinc-700 rounded-lg shadow-lg max-h-48 overflow-y-auto">
                  {attackTypeSuggestions.map((type) => (
                    <button
                      key={type}
                      onClick={() => {
                        setFilters({ ...filters, attack_type: type });
                        setPagination({ ...pagination, page: 1 });
                        setShowAttackTypeSuggestions(false);
                      }}
                      className="w-full text-left px-3 py-2 text-sm text-zinc-300 hover:bg-zinc-700 transition-colors"
                    >
                      {type}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="relative">
            <label className="text-sm text-zinc-400 mb-1 block">源 IP</label>
            <div className="relative">
              <input
                type="text"
                value={filters.source_ip}
                onChange={(e) => {
                  setFilters({ ...filters, source_ip: e.target.value });
                  setPagination({ ...pagination, page: 1 });
                }}
                onFocus={() => {
                  if (filters.source_ip) {
                    setShowSourceIpSuggestions(true);
                  }
                }}
                onBlur={() => {
                  // 延迟隐藏，以便点击建议项
                  setTimeout(() => setShowSourceIpSuggestions(false), 200);
                }}
                placeholder="输入 IP 地址..."
                className="w-full px-3 py-2 bg-zinc-800 border border-zinc-700 rounded-lg text-white text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              {filters.source_ip && (
                <button
                  onClick={() => {
                    setFilters({ ...filters, source_ip: '' });
                    setPagination({ ...pagination, page: 1 });
                  }}
                  className="absolute right-2 top-1/2 transform -translate-y-1/2"
                >
                  <X className="h-4 w-4 text-zinc-400 hover:text-zinc-300" />
                </button>
              )}
              {/* 自动完成下拉列表 */}
              {showSourceIpSuggestions && sourceIpSuggestions.length > 0 && (
                <div className="absolute z-10 w-full mt-1 bg-zinc-800 border border-zinc-700 rounded-lg shadow-lg max-h-48 overflow-y-auto">
                  {sourceIpSuggestions.map((ip) => (
                    <button
                      key={ip}
                      onClick={() => {
                        setFilters({ ...filters, source_ip: ip });
                        setPagination({ ...pagination, page: 1 });
                        setShowSourceIpSuggestions(false);
                      }}
                      className="w-full text-left px-3 py-2 text-sm text-zinc-300 font-mono hover:bg-zinc-700 transition-colors"
                    >
                      {ip}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* 表格 */}
      <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-zinc-400">加载中...</div>
        ) : alerts.length === 0 ? (
          <div className="p-8 text-center text-zinc-400">暂无告警数据</div>
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead 
                    className="w-[180px]"
                    onClick={(e) => handleSort('timestamp', e)}
                  >
                    <div className="flex items-center gap-2">
                      <span>时间</span>
                      {getSortIcon('timestamp')}
                    </div>
                  </TableHead>
                  <TableHead 
                    className="w-[100px]"
                    onClick={(e) => handleSort('severity', e)}
                  >
                    <div className="flex items-center gap-2">
                      <span>严重程度</span>
                      {getSortIcon('severity')}
                    </div>
                  </TableHead>
                  <TableHead className="w-[150px]">攻击类型</TableHead>
                  <TableHead className="w-[150px]">源 IP</TableHead>
                  <TableHead>目标 URL</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {alerts.map((alert) => (
                  <TableRow
                    key={alert.id}
                    onClick={() => handleRowClick(alert)}
                  >
                    <TableCell className="font-mono text-xs">
                      {formatDateTime(alert.timestamp)}
                    </TableCell>
                    <TableCell>
                      <Badge severity={alert.severity}>
                        {normalizeSeverity(alert.severity)}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-sm">{normalizeAttackType(alert.attack_type)}</TableCell>
                    <TableCell className="font-mono text-sm">
                      {alert.ip_address}
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      {truncateUrl(alert.url, 60)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>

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

      {/* 告警详情抽屉 */}
      <AlertDetailDrawer
        alert={selectedAlert}
        isOpen={isDrawerOpen}
        onClose={() => {
          setIsDrawerOpen(false);
          setSelectedAlert(null);
        }}
        rawLog={selectedAlert?.raw_log || ''}
      />
    </div>
  );
}

