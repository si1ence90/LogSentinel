/**
 * 告警详情抽屉组件
 * 从右侧滑出显示告警详细信息
 */
'use client';

import { useEffect, useState } from 'react';
import { X, Copy, Check } from 'lucide-react';
import { AlertResponse } from '@/lib/types';
import { LogHighlighter } from './LogHighlighter';
import { formatDateTime, getSeverityColor, getSeverityBgColor, cn, normalizeSeverity, normalizeAttackType } from '@/lib/utils';

interface AlertDetailDrawerProps {
  alert: AlertResponse | null;
  isOpen: boolean;
  onClose: () => void;
  rawLog?: string;
}

export function AlertDetailDrawer({
  alert,
  isOpen,
  onClose,
  rawLog,
}: AlertDetailDrawerProps) {
  const [decodedPayload, setDecodedPayload] = useState<string | null>(null);
  const [showDecoded, setShowDecoded] = useState(false);
  const [copied, setCopied] = useState(false);

  // 检查是否需要解码
  const needsDecoding = alert && (
    (alert.url && alert.url.includes('%')) ||
    (alert.matched_substring && (alert.matched_substring.includes('%') || /[A-Za-z0-9+/=]{20,}/.test(alert.matched_substring))) ||
    (rawLog && (rawLog.includes('%') || /[A-Za-z0-9+/=]{20,}/.test(rawLog)))
  );

  // 解码 URL 编码
  const decodeURL = (text: string): string => {
    try {
      return decodeURIComponent(text);
    } catch {
      try {
        return decodeURI(text);
      } catch {
        return text;
      }
    }
  };

  // 解码 Base64
  const decodeBase64 = (text: string): string | null => {
    try {
      // 尝试提取 Base64 部分（至少20个字符）
      const base64Match = text.match(/[A-Za-z0-9+/=]{20,}/);
      if (base64Match) {
        const base64Str = base64Match[0];
        // 验证是否是有效的 Base64
        if (base64Str.length % 4 === 0) {
          const decoded = atob(base64Str);
          // 检查解码后的内容是否可读
          if (decoded.length > 0) {
            return decoded;
          }
        }
      }
      return null;
    } catch {
      return null;
    }
  };

  // 执行解码
  useEffect(() => {
    if (alert && needsDecoding && showDecoded) {
      let decoded = '';
      
      // URL 解码
      if (alert.url && alert.url.includes('%')) {
        decoded += `URL Decoded: ${decodeURL(alert.url)}\n\n`;
      }
      
      if (alert.matched_substring && alert.matched_substring.includes('%')) {
        decoded += `Matched Substring (URL Decoded): ${decodeURL(alert.matched_substring)}\n\n`;
      }
      
      // Base64 解码
      if (alert.matched_substring) {
        const base64Decoded = decodeBase64(alert.matched_substring);
        if (base64Decoded) {
          decoded += `Base64 Decoded: ${base64Decoded}\n\n`;
        }
      }
      
      if (rawLog) {
        if (rawLog.includes('%')) {
          decoded += `Raw Log (URL Decoded): ${decodeURL(rawLog)}\n\n`;
        }
        const logBase64Decoded = decodeBase64(rawLog);
        if (logBase64Decoded) {
          decoded += `Raw Log (Base64 Decoded): ${logBase64Decoded}`;
        }
      }
      
      setDecodedPayload(decoded || '无法解码此载荷');
    } else {
      setDecodedPayload(null);
    }
  }, [alert, needsDecoding, showDecoded, rawLog]);

  // 复制到剪贴板
  const handleCopy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  if (!alert) return null;

  return (
    <>
      {/* 遮罩层 */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 transition-opacity"
          onClick={onClose}
        />
      )}

      {/* 抽屉 */}
      <div
        className={cn(
          'fixed right-0 top-0 h-full w-full max-w-2xl bg-zinc-950 border-l border-zinc-800 z-50 transform transition-transform duration-300 ease-in-out overflow-y-auto',
          isOpen ? 'translate-x-0' : 'translate-x-full'
        )}
      >
        {/* 头部 */}
        <div className="sticky top-0 bg-zinc-900 border-b border-zinc-800 p-6 flex items-center justify-between z-10">
          <div>
            <h2 className="text-xl font-bold text-white">告警详情</h2>
            <p className="text-sm text-zinc-400 mt-1">ID: {alert.id}</p>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-zinc-800 rounded-lg transition-colors"
          >
            <X className="h-5 w-5 text-zinc-400" />
          </button>
        </div>

        {/* 内容 */}
        <div className="p-6 space-y-6">
          {/* 基本信息 */}
          <div className="space-y-4">
            <div>
              <label className="text-sm font-medium text-zinc-400">时间</label>
              <p className="text-white mt-1">{formatDateTime(alert.timestamp)}</p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium text-zinc-400">严重程度</label>
                <div className="mt-1">
                  <span
                    className={cn(
                      'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium',
                      getSeverityBgColor(alert.severity),
                      getSeverityColor(alert.severity)
                    )}
                  >
                    {normalizeSeverity(alert.severity)}
                  </span>
                </div>
              </div>

              <div>
                <label className="text-sm font-medium text-zinc-400">攻击类型</label>
                <p className="text-white mt-1">{normalizeAttackType(alert.attack_type)}</p>
              </div>
            </div>

            <div>
              <label className="text-sm font-medium text-zinc-400">源 IP</label>
              <div className="mt-1 flex items-center gap-2">
                <p className="text-white font-mono">{alert.ip_address}</p>
                <button
                  onClick={() => handleCopy(alert.ip_address)}
                  className="p-1 hover:bg-zinc-800 rounded transition-colors"
                  title="复制 IP"
                >
                  {copied ? (
                    <Check className="h-4 w-4 text-green-500" />
                  ) : (
                    <Copy className="h-4 w-4 text-zinc-400" />
                  )}
                </button>
              </div>
            </div>

            <div>
              <label className="text-sm font-medium text-zinc-400">HTTP 方法</label>
              <p className="text-white mt-1 font-mono">{alert.method}</p>
            </div>

            <div>
              <label className="text-sm font-medium text-zinc-400">目标 URL</label>
              <div className="mt-1">
                <p className="text-white font-mono break-all">{alert.url}</p>
              </div>
            </div>

            {alert.description && (
              <div>
                <label className="text-sm font-medium text-zinc-400">描述</label>
                <p className="text-white mt-1">{alert.description}</p>
              </div>
            )}
          </div>

          {/* 匹配的攻击特征 */}
          <div>
            <label className="text-sm font-medium text-zinc-400 mb-2 block">
              匹配的攻击特征
            </label>
            <div className="bg-zinc-900/50 p-3 rounded-lg border border-zinc-800">
              <code className="text-red-300 font-mono text-sm break-all">
                {alert.matched_substring}
              </code>
            </div>
          </div>

          {/* 原始日志（高亮显示） */}
          <div>
            <label className="text-sm font-medium text-zinc-400 mb-2 block">
              原始日志
              {alert.matched_substring && (
                <span className="text-zinc-500 ml-2 text-xs">（已高亮攻击特征）</span>
              )}
            </label>
            {rawLog ? (
              <LogHighlighter
                rawLog={rawLog}
                matchedSubstring={alert.matched_substring || ''}
              />
            ) : (
              <div className="bg-zinc-900/50 p-4 rounded-lg border border-zinc-800">
                <p className="text-zinc-500 text-sm">暂无原始日志数据</p>
              </div>
            )}
          </div>

          {/* 解码工具 */}
          {needsDecoding && (
            <div>
              <label className="text-sm font-medium text-zinc-400 mb-2 block">
                载荷解码
              </label>
              <button
                onClick={() => setShowDecoded(!showDecoded)}
                className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors font-medium"
              >
                {showDecoded ? '隐藏解码内容' : '解码载荷'}
              </button>
              {showDecoded && decodedPayload && (
                <div className="mt-3 bg-zinc-900/50 p-4 rounded-lg border border-zinc-800">
                  <pre className="text-sm text-zinc-300 font-mono whitespace-pre-wrap break-words">
                    {decodedPayload}
                  </pre>
                </div>
              )}
            </div>
          )}

        </div>
      </div>
    </>
  );
}

