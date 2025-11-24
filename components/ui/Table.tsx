/**
 * 表格组件
 */
import { cn } from '@/lib/utils';

interface TableProps {
  children: React.ReactNode;
  className?: string;
}

export function Table({ children, className }: TableProps) {
  return (
    <div className="relative w-full overflow-auto">
      <table className={cn('w-full caption-bottom text-sm', className)}>
        {children}
      </table>
    </div>
  );
}

export function TableHeader({ children, className }: TableProps) {
  return (
    <thead className={cn('[&_tr]:border-b border-zinc-800', className)}>
      {children}
    </thead>
  );
}

export function TableBody({ children, className }: TableProps) {
  return (
    <tbody className={cn('[&_tr:last-child]:border-0', className)}>
      {children}
    </tbody>
  );
}

export function TableRow({
  children,
  className,
  onClick,
}: TableProps & { onClick?: () => void }) {
  return (
    <tr
      className={cn(
        'border-b border-zinc-800 transition-colors',
        onClick && 'hover:bg-zinc-900/50 cursor-pointer',
        className
      )}
      onClick={onClick}
    >
      {children}
    </tr>
  );
}

export function TableHead({
  children,
  className,
  onClick,
}: TableProps & { onClick?: () => void }) {
  return (
    <th
      className={cn(
        'h-12 px-4 text-left align-middle font-medium text-zinc-400',
        onClick && 'cursor-pointer hover:bg-zinc-800/50 transition-colors select-none',
        className
      )}
      onClick={onClick}
    >
      {children}
    </th>
  );
}

export function TableCell({
  children,
  className,
}: TableProps) {
  return (
    <td className={cn('p-4 align-middle text-zinc-300', className)}>
      {children}
    </td>
  );
}

