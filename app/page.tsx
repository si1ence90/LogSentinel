/**
 * Dashboard 页面
 */
'use client';

import { useEffect, useState } from 'react';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceDot,
} from 'recharts';
import { Activity, AlertTriangle, Users, Globe, ChevronDown, ChevronUp, Upload } from 'lucide-react';
import { StatCard } from '@/components/StatCard';
import { FileUpload } from '@/components/FileUpload';
import { AnalysisProgress } from '@/components/AnalysisProgress';
import { api } from '@/lib/api';
import { DashboardStats, TrendResponse } from '@/lib/types';
import { formatNumber, normalizeSeverity, normalizeAttackType } from '@/lib/utils';
import { AnalysisEvents } from '@/lib/events';

// Recharts 的深色主题配置
const chartColors = {
  primary: '#3b82f6',      // 总流量 - 蓝色
  attack: '#ff3333',        // 攻击流量 - 更亮的红色，提高对比度
  attackLine: '#ff0000',    // 攻击流量线条 - 纯红色
  background: '#18181b',
  grid: '#3f3f46',          // 更亮的网格线
  text: '#e4e4e7',          // 更亮的文本颜色
  axis: '#d4d4d8',          // 坐标轴颜色
};

// 攻击类型颜色映射
const attackTypeColors: Record<string, string> = {
  'SQL Injection': '#ef4444',
  'Cross-Site Scripting': '#f97316',
  'Remote Code Execution': '#dc2626',
  'Local File Inclusion': '#ea580c',
  'Path Traversal': '#f59e0b',
  'Webshell': '#eab308',
  'Scanner': '#84cc16',
  'Brute Force': '#22c55e',
  'Data Exfiltration': '#10b981',
  'Sensitive Access': '#14b8a6',
  'Others': '#6b7280',
};

export default function Dashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [trend, setTrend] = useState<TrendResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [currentFile, setCurrentFile] = useState<string | null>(null);
  const [currentJobId, setCurrentJobId] = useState<number | null>(null);
  const [showProgress, setShowProgress] = useState(false);
  const [isUploadExpanded, setIsUploadExpanded] = useState(false);

  const fetchData = async () => {
    try {
      const [statsData, trendData] = await Promise.all([
        api.getDashboardStats(),
        api.getTrend({ interval_minutes: 60 }),
      ]);
      setStats(statsData);
      setTrend(trendData);
      
      // 调试信息
      if (trendData) {
        console.log('Trend data received:', {
          dataLength: trendData.data?.length || 0,
          interval: trendData.interval,
          firstPoint: trendData.data?.[0],
        });
      } else {
        console.warn('Trend data is null or undefined');
      }
    } catch (error) {
      console.error('Failed to fetch dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    // 每30秒刷新一次数据
    const interval = setInterval(fetchData, 30000);
    
    // 监听分析完成事件
    const cleanup = AnalysisEvents.onAnalysisComplete(() => {
      fetchData();
    });
    
    return () => {
      clearInterval(interval);
      cleanup();
    };
  }, []);

  const handleUploadSuccess = (filename: string, jobId: number) => {
    setCurrentFile(filename);
    setCurrentJobId(jobId);
    setShowProgress(true);
  };

  const handleAnalysisComplete = () => {
    // 分析完成后刷新数据
    fetchData();
    // 触发跨页面事件，通知其他页面刷新
    AnalysisEvents.triggerAnalysisComplete();
    // 延迟隐藏进度条
    setTimeout(() => {
      setShowProgress(false);
    }, 3000);
  };

  const handleAnalysisError = (error: string) => {
    console.error('分析失败:', error);
    setShowProgress(false);
  };

  if (loading) {
    return (
      <div className="space-y-6">
        {/* 文件上传区域（可折叠） */}
        <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 overflow-hidden">
          <button
            onClick={() => setIsUploadExpanded(!isUploadExpanded)}
            className="w-full flex items-center justify-between p-4 hover:bg-zinc-800/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Upload className="h-5 w-5 text-zinc-400" />
              <h2 className="text-lg font-semibold text-white">上传日志文件</h2>
              {currentFile && (
                <span className="text-sm text-blue-400 font-medium">({currentFile})</span>
              )}
            </div>
            {isUploadExpanded ? (
              <ChevronUp className="h-5 w-5 text-zinc-400" />
            ) : (
              <ChevronDown className="h-5 w-5 text-zinc-400" />
            )}
          </button>
          
          {isUploadExpanded && (
            <div className="px-6 pb-6 space-y-4 border-t border-zinc-800">
              <FileUpload onUploadSuccess={handleUploadSuccess} />
              {currentFile && (
                <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg">
                  <p className="text-sm text-blue-400">
                    <span className="font-medium">当前分析文件:</span> {currentFile}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
        <div className="flex h-full items-center justify-center">
          <div className="text-zinc-400">加载中...</div>
        </div>
      </div>
    );
  }

  // 如果没有数据
  if (!stats) {
    return (
      <div className="space-y-6">
        {/* 文件上传区域（可折叠） */}
        <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 overflow-hidden">
          <button
            onClick={() => setIsUploadExpanded(!isUploadExpanded)}
            className="w-full flex items-center justify-between p-4 hover:bg-zinc-800/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Upload className="h-5 w-5 text-zinc-400" />
              <h2 className="text-lg font-semibold text-white">上传日志文件</h2>
              {currentFile && !showProgress && (
                <span className="text-sm text-blue-400 font-medium">({currentFile})</span>
              )}
            </div>
            {isUploadExpanded ? (
              <ChevronUp className="h-5 w-5 text-zinc-400" />
            ) : (
              <ChevronDown className="h-5 w-5 text-zinc-400" />
            )}
          </button>
          
          {isUploadExpanded && (
            <div className="px-6 pb-6 space-y-4 border-t border-zinc-800">
              <p className="text-sm text-zinc-400">
                上传 Nginx 或 Apache 日志文件（Common 或 Combined 格式）开始分析
              </p>
              <FileUpload onUploadSuccess={handleUploadSuccess} />
              
              {/* 分析进度 */}
              {showProgress && currentJobId && (
                <AnalysisProgress
                  jobId={currentJobId}
                  filename={currentFile || '未知文件'}
                  onComplete={handleAnalysisComplete}
                  onError={handleAnalysisError}
                />
              )}

              {/* 当前文件信息（分析完成后显示） */}
              {currentFile && !showProgress && (
                <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg">
                  <p className="text-sm text-blue-400">
                    <span className="font-medium">当前分析文件:</span> {currentFile}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
        <div className="flex items-center justify-center py-12">
          <div className="text-center">
            <p className="text-zinc-400 mb-2">暂无数据</p>
            <p className="text-sm text-zinc-500">请先上传日志文件进行分析</p>
          </div>
        </div>
      </div>
    );
  }

  // 准备严重程度分布数据（用于饼图）
  const severityData = Object.entries(stats.alerts_by_severity || {}).map(([severity, count]) => ({
    name: normalizeSeverity(severity),
    value: count,
  }));

  // 准备攻击类型分布数据（用于其他图表）
  const attackTypeData = Object.entries(stats.alerts_by_type || {}).map(([type, count]) => ({
    name: normalizeAttackType(type),
    value: count,
  }));

  // 准备时间序列数据，标记攻击点
  const trendData = trend?.data.map((point) => ({
    ...point,
    timestamp: new Date(point.timestamp).toLocaleTimeString('zh-CN', {
      hour: '2-digit',
      minute: '2-digit',
    }),
    hasAttack: point.attack_traffic > 0,
  })) || [];

  // 获取攻击点用于 ReferenceDot（只显示部分攻击点，避免过于密集）
  const attackPoints = trendData
    .map((point, index) => (point.hasAttack ? { index, ...point } : null))
    .filter(Boolean)
    .filter((_, idx) => idx % 3 === 0) as Array<{ index: number; timestamp: string; total_traffic: number; attack_traffic: number }>;

  return (
    <div className="space-y-6">
      {/* 文件上传区域（可折叠） */}
      <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 overflow-hidden">
        {/* 标题栏（可点击展开/收起） */}
        <button
          onClick={() => setIsUploadExpanded(!isUploadExpanded)}
          className="w-full flex items-center justify-between p-4 hover:bg-zinc-800/50 transition-colors"
        >
          <div className="flex items-center gap-3">
            <Upload className="h-5 w-5 text-zinc-400" />
            <h2 className="text-lg font-semibold text-white">上传日志文件</h2>
            {currentFile && !showProgress && (
              <span className="text-sm text-blue-400 font-medium">({currentFile})</span>
            )}
          </div>
          {isUploadExpanded ? (
            <ChevronUp className="h-5 w-5 text-zinc-400" />
          ) : (
            <ChevronDown className="h-5 w-5 text-zinc-400" />
          )}
        </button>
        
        {/* 折叠内容 */}
        {isUploadExpanded && (
          <div className="px-6 pb-6 space-y-4 border-t border-zinc-800">
            <FileUpload onUploadSuccess={handleUploadSuccess} />
            
            {/* 分析进度 */}
            {showProgress && currentJobId && (
              <AnalysisProgress
                jobId={currentJobId}
                filename={currentFile || '未知文件'}
                onComplete={handleAnalysisComplete}
                onError={handleAnalysisError}
              />
            )}

            {/* 当前文件信息（分析完成后显示） */}
            {currentFile && !showProgress && (
              <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-lg">
                <p className="text-sm text-blue-400">
                  <span className="font-medium">当前分析文件:</span> {currentFile}
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* 指标卡片 */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="总请求数"
          value={formatNumber(stats.total_requests)}
          icon={Activity}
          iconColor="text-blue-500"
        />
        <StatCard
          title="总告警数"
          value={formatNumber(stats.total_alerts)}
          icon={AlertTriangle}
          iconColor="text-red-500"
        />
        <StatCard
          title="唯一 IP 数"
          value={formatNumber(stats.unique_ips)}
          icon={Users}
          iconColor="text-green-500"
        />
        <StatCard
          title="告警率"
          value={`${stats.total_requests > 0 ? ((stats.total_alerts / stats.total_requests) * 100).toFixed(2) : 0}%`}
          icon={Globe}
          iconColor="text-yellow-500"
        />
      </div>

      {/* 主图：流量趋势 */}
      <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-6 shadow-lg">
        <h2 className="mb-4 text-lg font-semibold text-white">流量趋势</h2>
        {!trend || !trend.data || trend.data.length === 0 ? (
          <div className="flex h-[400px] items-center justify-center">
            <div className="text-center">
              <p className="text-zinc-400 mb-2">暂无趋势数据</p>
              <p className="text-sm text-zinc-500">请等待数据加载或上传日志文件</p>
            </div>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={400}>
            <AreaChart data={trendData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="colorTotal" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={chartColors.primary} stopOpacity={0.6} />
                <stop offset="95%" stopColor={chartColors.primary} stopOpacity={0.1} />
              </linearGradient>
              <linearGradient id="colorAttack" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={chartColors.attack} stopOpacity={0.9} />
                <stop offset="95%" stopColor={chartColors.attack} stopOpacity={0.3} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} strokeWidth={1} />
            <XAxis
              dataKey="timestamp"
              stroke={chartColors.axis}
              style={{ fontSize: '12px', fontWeight: 500 }}
              tick={{ fill: chartColors.text }}
            />
            <YAxis 
              stroke={chartColors.axis} 
              style={{ fontSize: '12px', fontWeight: 500 }}
              tick={{ fill: chartColors.text }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#09090b',
                border: '1px solid #3f3f46',
                borderRadius: '8px',
                color: '#fff',
                boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.3)',
              }}
              labelStyle={{ color: '#e4e4e7', fontWeight: 600 }}
            />
            <Legend
              wrapperStyle={{ color: chartColors.text, fontSize: '14px' }}
              iconType="circle"
              iconSize={10}
            />
            <Area
              type="monotone"
              dataKey="total_traffic"
              stroke={chartColors.primary}
              strokeWidth={2}
              fillOpacity={0.4}
              fill="url(#colorTotal)"
              name="总流量"
            />
            <Area
              type="monotone"
              dataKey="attack_traffic"
              stroke={chartColors.attackLine}
              strokeWidth={3}
              fillOpacity={0.7}
              fill="url(#colorAttack)"
              name="攻击流量"
            />
            {/* 标记攻击点 */}
            {attackPoints.map((point, idx) => (
              <ReferenceDot
                key={idx}
                x={point.timestamp}
                y={point.attack_traffic || point.total_traffic}
                r={8}
                fill={chartColors.attackLine}
                stroke="#fff"
                strokeWidth={2}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
        )}
      </div>

      {/* 副图：Top Attacking IPs 和 Attack Types Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Top Attacking IPs */}
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-6 shadow-lg">
          <h2 className="mb-4 text-lg font-semibold text-white">Top 5 攻击源 IP</h2>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart
              data={stats.top_attackers}
              layout="vertical"
              margin={{ top: 5, right: 30, left: 20, bottom: 5 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke={chartColors.grid} />
              <XAxis type="number" stroke={chartColors.text} style={{ fontSize: '12px' }} />
              <YAxis
                dataKey="ip_address"
                type="category"
                stroke={chartColors.text}
                style={{ fontSize: '12px' }}
                width={120}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#18181b',
                  border: '1px solid #27272a',
                  borderRadius: '8px',
                  color: '#fff',
                }}
              />
              <Bar dataKey="alert_count" fill={chartColors.primary} name="告警数" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Severity Distribution */}
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-6 shadow-lg">
          <h2 className="mb-4 text-lg font-semibold text-white">告警严重程度分布</h2>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={severityData}
                cx="50%"
                cy="50%"
                labelLine={false}
                label={({ name, percent, value }) => `${name}: ${(percent * 100).toFixed(0)}% (${value})`}
                outerRadius={80}
                fill="#8884d8"
                dataKey="value"
                labelStyle={{ 
                  fill: '#fff', 
                  fontSize: '12px', 
                  fontWeight: 600,
                  textShadow: '0 1px 3px rgba(0, 0, 0, 0.9)'
                }}
              >
                {severityData.map((entry, index) => (
                  <Cell
                    key={`cell-${index}`}
                    fill={
                      entry.name === 'Critical'
                        ? '#ff3333'      // 更亮的红色
                        : entry.name === 'High'
                        ? '#ff6b35'      // 更亮的橙色
                        : entry.name === 'Medium'
                        ? '#ffd700'      // 更亮的黄色（金色）
                        : entry.name === 'Low'
                        ? '#4a9eff'      // 更亮的蓝色
                        : '#9ca3af'      // 更亮的灰色 - Others
                    }
                    stroke="#09090b"
                    strokeWidth={2}
                  />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: '#09090b',
                  border: '1px solid #3f3f46',
                  borderRadius: '8px',
                  color: '#fff',
                  boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.3)',
                }}
                labelStyle={{ color: '#e4e4e7', fontWeight: 600 }}
              />
              <Legend
                wrapperStyle={{ color: chartColors.text, fontSize: '14px' }}
                iconType="circle"
                iconSize={10}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

