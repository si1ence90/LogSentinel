/**
 * 日志高亮组件
 * 在原始日志中高亮显示匹配到的攻击特征
 */
'use client';

import { useMemo } from 'react';
import { cn } from '@/lib/utils';

interface LogHighlighterProps {
  rawLog: string;
  matchedSubstring: string;
  className?: string;
}

export function LogHighlighter({
  rawLog,
  matchedSubstring,
  className,
}: LogHighlighterProps) {
  const highlightedLog = useMemo(() => {
    if (!matchedSubstring || !rawLog) {
      return rawLog;
    }

    // 转义特殊字符用于正则表达式
    const escapedSubstring = matchedSubstring.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    
    // 创建正则表达式，不区分大小写
    const regex = new RegExp(`(${escapedSubstring})`, 'gi');
    
    // 分割日志并高亮匹配部分
    const parts = rawLog.split(regex);
    
    return parts.map((part, index) => {
      // 检查是否是匹配的部分（不区分大小写）
      if (part.toLowerCase() === matchedSubstring.toLowerCase()) {
        return (
          <mark
            key={index}
            className="bg-red-500/30 text-red-200 font-semibold px-1 rounded"
          >
            {part}
          </mark>
        );
      }
      return <span key={index}>{part}</span>;
    });
  }, [rawLog, matchedSubstring]);

  return (
    <div
      className={cn(
        'font-mono text-sm text-zinc-300 bg-zinc-900/50 p-4 rounded-lg border border-zinc-800 overflow-x-auto',
        className
      )}
    >
      <pre className="whitespace-pre-wrap break-words">{highlightedLog}</pre>
    </div>
  );
}

