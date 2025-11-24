import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * 格式化数字（添加千位分隔符）
 */
export function formatNumber(num: number): string {
  return new Intl.NumberFormat('zh-CN').format(num);
}

/**
 * 格式化日期时间
 */
export function formatDateTime(date: string | Date): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(d);
}

/**
 * 规范化严重程度值（向后兼容：将 Unknown 映射为 Others）
 */
export function normalizeSeverity(severity: string): string {
  if (severity === 'Unknown') {
    return 'Others';
  }
  return severity;
}

/**
 * 规范化攻击类型值（向后兼容：将 Unknown 映射为 Others）
 */
export function normalizeAttackType(attackType: string): string {
  if (attackType === 'Unknown') {
    return 'Others';
  }
  return attackType;
}

/**
 * 获取严重程度的颜色
 */
export function getSeverityColor(severity: string): string {
  const normalized = normalizeSeverity(severity);
  switch (normalized) {
    case 'Critical':
      return 'text-red-500';
    case 'High':
      return 'text-orange-500';
    case 'Medium':
      return 'text-yellow-500';
    case 'Low':
      return 'text-blue-500';
    case 'Others':
      return 'text-gray-500';
    default:
      return 'text-gray-500';
  }
}

/**
 * 获取严重程度的背景颜色
 */
export function getSeverityBgColor(severity: string): string {
  const normalized = normalizeSeverity(severity);
  switch (normalized) {
    case 'Critical':
      return 'bg-red-500/10 border-red-500/20';
    case 'High':
      return 'bg-orange-500/10 border-orange-500/20';
    case 'Medium':
      return 'bg-yellow-500/10 border-yellow-500/20';
    case 'Low':
      return 'bg-blue-500/10 border-blue-500/20';
    case 'Others':
      return 'bg-gray-500/10 border-gray-500/20';
    default:
      return 'bg-gray-500/10 border-gray-500/20';
  }
}

