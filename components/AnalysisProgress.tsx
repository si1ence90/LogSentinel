/**
 * 分析进度展示组件
 */
'use client';

import { useEffect, useState } from 'react';
import { Loader2, CheckCircle, AlertCircle, FileText } from 'lucide-react';
import { api } from '@/lib/api';
import { JobStatusResponse } from '@/lib/types';
import { cn } from '@/lib/utils';

interface AnalysisProgressProps {
  jobId: number;
  filename: string;
  onComplete?: () => void;
  onError?: (error: string) => void;
}

export function AnalysisProgress({
  jobId,
  filename,
  onComplete,
  onError,
}: AnalysisProgressProps) {
  const [status, setStatus] = useState<JobStatusResponse | null>(null);
  const [isPolling, setIsPolling] = useState(true);

  useEffect(() => {
    if (!jobId || !isPolling) return;

    const pollStatus = async () => {
      try {
        const jobStatus = await api.getJobStatus(jobId);
        setStatus(jobStatus);

        if (jobStatus.status === 'completed') {
          setIsPolling(false);
          onComplete?.();
        } else if (jobStatus.status === 'failed') {
          setIsPolling(false);
          onError?.(jobStatus.error_message || '分析失败');
        }
      } catch (error: any) {
        console.error('获取任务状态失败:', error);
        // 继续轮询，不中断
      }
    };

    // 立即获取一次状态
    pollStatus();

    // 每2秒轮询一次
    const interval = setInterval(pollStatus, 2000);

    return () => {
      clearInterval(interval);
    };
  }, [jobId, isPolling, onComplete, onError]);

  if (!status) {
    return (
      <div className="flex items-center gap-2 text-zinc-400">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span className="text-sm">正在获取任务状态...</span>
      </div>
    );
  }

  const getStatusIcon = () => {
    switch (status.status) {
      case 'pending':
        return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />;
      case 'processing':
        return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />;
      case 'completed':
        return <CheckCircle className="h-5 w-5 text-green-500" />;
      case 'failed':
        return <AlertCircle className="h-5 w-5 text-red-500" />;
      default:
        return <FileText className="h-5 w-5 text-zinc-400" />;
    }
  };

  const getStatusText = () => {
    switch (status.status) {
      case 'pending':
        return '等待处理';
      case 'processing':
        return '正在分析';
      case 'completed':
        return '分析完成';
      case 'failed':
        return '分析失败';
      default:
        return '未知状态';
    }
  };

  const getStatusColor = () => {
    switch (status.status) {
      case 'pending':
        return 'text-blue-400';
      case 'processing':
        return 'text-blue-400';
      case 'completed':
        return 'text-green-400';
      case 'failed':
        return 'text-red-400';
      default:
        return 'text-zinc-400';
    }
  };

  return (
    <div className="bg-zinc-900/50 rounded-lg border border-zinc-800 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          {getStatusIcon()}
          <div>
            <p className="text-sm font-medium text-white">{filename}</p>
            <p className={cn('text-xs', getStatusColor())}>{getStatusText()}</p>
          </div>
        </div>
        {status.status === 'processing' && (
          <div className="text-xs text-zinc-400">
            {status.processed_logs !== null && status.total_logs !== null
              ? `已处理 ${status.processed_logs.toLocaleString()} / ${status.total_logs.toLocaleString()} 条日志`
              : status.processed_logs
              ? `已处理 ${status.processed_logs.toLocaleString()} 条日志`
              : '解析中...'}
          </div>
        )}
      </div>

      {/* 进度信息 */}
      {status.status === 'processing' && (
        <div className="space-y-2">
          {/* 日志处理进度 */}
          {status.processed_logs !== null && status.total_logs !== null && (
            <div>
              <div className="flex justify-between text-xs text-zinc-400 mb-1">
                <span>日志处理进度</span>
                <span>
                  {status.total_logs > 0
                    ? `${Math.round((status.processed_logs / status.total_logs) * 100)}%`
                    : '0%'}
                </span>
              </div>
              <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 transition-all duration-300"
                  style={{
                    width:
                      status.total_logs > 0
                        ? `${Math.min((status.processed_logs / status.total_logs) * 100, 100)}%`
                        : '0%',
                  }}
                />
              </div>
            </div>
          )}
          {/* 文件处理进度 */}
          {status.processed_bytes !== null && status.file_size !== null && status.file_size > 0 && (
            <div>
              <div className="flex justify-between text-xs text-zinc-400 mb-1">
                <span>文件处理进度</span>
                <span>
                  {`${(status.processed_bytes / 1024 / 1024).toFixed(2)} MB / ${(status.file_size / 1024 / 1024).toFixed(2)} MB`}
                </span>
              </div>
              <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-green-500 transition-all duration-300"
                  style={{
                    width: `${Math.min((status.processed_bytes / status.file_size) * 100, 100)}%`,
                  }}
                />
              </div>
            </div>
          )}
          {(!status.processed_logs && !status.processed_bytes) && (
            <div className="text-xs text-zinc-400">
              正在解析和检测威胁...
            </div>
          )}
        </div>
      )}

      {/* 完成信息 */}
      {status.status === 'completed' && (
        <div className="space-y-2 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-zinc-400">总日志数:</span>
            <span className="text-white font-medium">{status.total_logs || 0}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-zinc-400">检测到告警:</span>
            <span className="text-red-400 font-medium">{status.total_alerts || 0}</span>
          </div>
        </div>
      )}

      {/* 错误信息 */}
      {status.status === 'failed' && status.error_message && (
        <div className="p-3 bg-red-500/10 border border-red-500/20 rounded-lg">
          <p className="text-sm text-red-400">{status.error_message}</p>
        </div>
      )}
    </div>
  );
}

