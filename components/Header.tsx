/**
 * 顶部栏组件
 */
'use client';

import { FileText } from 'lucide-react';

interface HeaderProps {
  currentFile?: string;
}

export function Header({ currentFile }: HeaderProps) {
  return (
    <header className="flex h-16 items-center border-b border-zinc-800 bg-zinc-950 px-6">
      {/* Header 内容已隐藏，文件信息在 Dashboard 页面显示 */}
    </header>
  );
}

