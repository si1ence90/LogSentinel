/**
 * Badge 组件（用于显示严重程度）
 */
import { cn } from '@/lib/utils';
import { getSeverityColor, getSeverityBgColor } from '@/lib/utils';

interface BadgeProps {
  children: React.ReactNode;
  severity?: string;
  variant?: 'default' | 'outline';
  className?: string;
}

export function Badge({
  children,
  severity,
  variant = 'default',
  className,
}: BadgeProps) {
  if (severity) {
    return (
      <span
        className={cn(
          'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium',
          getSeverityBgColor(severity),
          getSeverityColor(severity),
          className
        )}
      >
        {children}
      </span>
    );
  }

  return (
    <span
      className={cn(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium',
        variant === 'outline'
          ? 'border border-zinc-700 text-zinc-300'
          : 'bg-zinc-800 text-zinc-300',
        className
      )}
    >
      {children}
    </span>
  );
}

