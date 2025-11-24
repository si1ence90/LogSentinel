/**
 * 设置页面
 */
'use client';

import { useState } from 'react';
import { Trash2, AlertTriangle, Loader2 } from 'lucide-react';
import { api } from '@/lib/api';
import { cn } from '@/lib/utils';

export default function SettingsPage() {
  const [isResetting, setIsResetting] = useState(false);
  const [resetStatus, setResetStatus] = useState<{
    type: 'success' | 'error' | null;
    message: string;
  }>({ type: null, message: '' });
  const [showConfirm, setShowConfirm] = useState(false);

  const handleResetAllData = async () => {
    if (!showConfirm) {
      setShowConfirm(true);
      return;
    }

    setIsResetting(true);
    setResetStatus({ type: null, message: '' });

    try {
      const result = await api.resetAllData();
      const deleted = result.deleted || {};
      const message = result.message || '所有数据已成功重置';
      const details = [
        `日志: ${deleted.logs || 0} 条`,
        `告警: ${deleted.alerts || 0} 条`,
        `任务: ${deleted.jobs || 0} 个`,
        `文件: ${deleted.files || 0} 个`,
      ];
      if (deleted.files_size_mb) {
        details.push(`释放空间: ${deleted.files_size_mb} MB`);
      }
      
      setResetStatus({
        type: 'success',
        message: `${message}\n${details.join(', ')}`,
      });
      setShowConfirm(false);

      // 刷新页面以清除前端缓存
      setTimeout(() => {
        window.location.reload();
      }, 2000);
    } catch (error: any) {
      setResetStatus({
        type: 'error',
        message: error.message || '重置数据失败，请重试',
      });
      setShowConfirm(false);
    } finally {
      setIsResetting(false);
    }
  };

  return (
    <div className="flex-1 p-8">
      <div className="mx-auto max-w-4xl">
        <h1 className="mb-8 text-3xl font-bold text-white">设置</h1>

        {/* 数据管理 */}
        <div className="mb-8 rounded-lg border border-zinc-800 bg-zinc-900/50 p-6">
          <h2 className="mb-4 text-xl font-semibold text-white">数据管理</h2>
          <p className="mb-6 text-sm text-zinc-400">
            重置所有数据将删除所有日志条目、告警和分析任务。此操作不可恢复，请谨慎操作。
          </p>

          {!showConfirm ? (
            <button
              onClick={handleResetAllData}
              disabled={isResetting}
              className={cn(
                'flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2.5 text-sm font-medium text-white transition-colors',
                'hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50'
              )}
            >
              <Trash2 className="h-4 w-4" />
              {isResetting ? '重置中...' : '重置所有数据'}
            </button>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start gap-3 rounded-lg border border-yellow-600/50 bg-yellow-600/10 p-4">
                <AlertTriangle className="h-5 w-5 flex-shrink-0 text-yellow-500" />
                <div className="flex-1">
                  <p className="text-sm font-medium text-yellow-200">
                    确认重置所有数据？
                  </p>
                  <p className="mt-1 text-xs text-yellow-300/80">
                    此操作将永久删除所有日志、告警和分析任务，且无法恢复。
                  </p>
                </div>
              </div>

              <div className="flex gap-3">
                <button
                  onClick={handleResetAllData}
                  disabled={isResetting}
                  className={cn(
                    'flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2.5 text-sm font-medium text-white transition-colors',
                    'hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50'
                  )}
                >
                  {isResetting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      重置中...
                    </>
                  ) : (
                    <>
                      <Trash2 className="h-4 w-4" />
                      确认重置
                    </>
                  )}
                </button>

                <button
                  onClick={() => {
                    setShowConfirm(false);
                    setResetStatus({ type: null, message: '' });
                  }}
                  disabled={isResetting}
                  className={cn(
                    'rounded-lg border border-zinc-700 bg-zinc-800 px-4 py-2.5 text-sm font-medium text-zinc-300 transition-colors',
                    'hover:bg-zinc-700 hover:text-white disabled:cursor-not-allowed disabled:opacity-50'
                  )}
                >
                  取消
                </button>
              </div>
            </div>
          )}

          {resetStatus.type && (
            <div
              className={cn(
                'mt-4 rounded-lg p-4',
                resetStatus.type === 'success'
                  ? 'bg-green-600/10 border border-green-600/50'
                  : 'bg-red-600/10 border border-red-600/50'
              )}
            >
              <div
                className={cn(
                  'text-sm whitespace-pre-line',
                  resetStatus.type === 'success'
                    ? 'text-green-300'
                    : 'text-red-300'
                )}
              >
                {resetStatus.message.split('\n').map((line, index) => (
                  <p key={index}>{line}</p>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* 系统信息 */}
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-6">
          <h2 className="mb-4 text-xl font-semibold text-white">系统信息</h2>
          <div className="space-y-2 text-sm text-zinc-400">
            <p>版本: v1.0.0</p>
            <p>数据库: SQLite</p>
            <p>后端 API: {process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

