/**
 * 跨页面事件通信
 * 用于通知分析完成，触发数据刷新
 */

const STORAGE_KEY = 'logsentinel_analysis_complete';

export const AnalysisEvents = {
  /**
   * 触发分析完成事件
   */
  triggerAnalysisComplete: () => {
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY, Date.now().toString());
      // 触发自定义事件
      window.dispatchEvent(new CustomEvent('analysisComplete'));
    }
  },

  /**
   * 监听分析完成事件
   */
  onAnalysisComplete: (callback: () => void) => {
    if (typeof window === 'undefined') return () => {};

    const handleStorageChange = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY && e.newValue) {
        callback();
      }
    };

    const handleCustomEvent = () => {
      callback();
    };

    window.addEventListener('storage', handleStorageChange);
    window.addEventListener('analysisComplete', handleCustomEvent);

    // 返回清理函数
    return () => {
      window.removeEventListener('storage', handleStorageChange);
      window.removeEventListener('analysisComplete', handleCustomEvent);
    };
  },

  /**
   * 检查是否有新的分析完成（用于页面加载时检查）
   */
  checkForNewAnalysis: (lastCheckTime: number): boolean => {
    if (typeof window === 'undefined') return false;
    const lastCompleteTime = localStorage.getItem(STORAGE_KEY);
    if (lastCompleteTime) {
      return parseInt(lastCompleteTime) > lastCheckTime;
    }
    return false;
  },
};

