/**
 * 会话提供者组件
 * 管理会话生命周期，仅在关闭浏览器/标签页时清理数据
 * 页面刷新时保持会话数据
 */
'use client';

import { useEffect, useRef } from 'react';
import { getSessionId, clearSessionId } from '@/lib/session';

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const sessionIdRef = useRef<string | null>(null);
  const isUnloadingRef = useRef(false);

  useEffect(() => {
    // 初始化会话ID
    const sessionId = getSessionId();
    sessionIdRef.current = sessionId;
    
    // 页面隐藏时检查是否是真正的关闭
    const handlePageHide = (e: PageTransitionEvent) => {
      // 如果页面被缓存（bfcache），说明是刷新，不清理会话
      if (e.persisted) {
        return;
      }
      
      // 如果标记为正在卸载，说明是关闭浏览器/标签页
      if (isUnloadingRef.current && sessionIdRef.current) {
        // 使用 sendBeacon 确保请求能发送（页面关闭时 fetch 可能失败）
        try {
          const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
          const url = `${API_BASE_URL}/api/session/${sessionIdRef.current}/clear`;
          
          // 使用 sendBeacon 发送 POST 请求（sendBeacon 只支持 POST）
          const blob = new Blob([], { type: 'application/json' });
          navigator.sendBeacon(url, blob);
        } catch (error) {
          console.error('清理会话数据失败:', error);
        }
        clearSessionId();
      }
    };

    // 页面卸载前标记（用于区分刷新和关闭）
    const handleBeforeUnload = () => {
      // 标记为正在卸载
      // 注意：在 beforeunload 中无法区分刷新和关闭
      // 真正的判断在 pagehide 事件中通过 persisted 标志进行
      isUnloadingRef.current = true;
    };

    // 页面可见性变化（用于检测标签页切换）
    const handleVisibilityChange = () => {
      // 如果页面变为可见，重置卸载标记
      if (!document.hidden) {
        isUnloadingRef.current = false;
      }
    };

    // 监听事件
    window.addEventListener('beforeunload', handleBeforeUnload);
    window.addEventListener('pagehide', handlePageHide);
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
      window.removeEventListener('pagehide', handlePageHide);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, []);

  return <>{children}</>;
}

