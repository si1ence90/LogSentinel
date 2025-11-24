/**
 * 会话管理工具
 * 使用 localStorage 存储会话ID，关闭浏览器标签页时自动清除
 * 页面刷新时保持会话ID不变
 */

const SESSION_ID_KEY = 'logsentinel_session_id';
const SESSION_TIMESTAMP_KEY = 'logsentinel_session_timestamp';

/**
 * 获取或创建会话ID
 */
export function getSessionId(): string {
  if (typeof window === 'undefined') {
    return '';
  }

  let sessionId = localStorage.getItem(SESSION_ID_KEY);
  
  if (!sessionId) {
    // 生成新的会话ID（使用时间戳 + 随机数）
    sessionId = `session_${Date.now()}_${Math.random().toString(36).substring(2, 15)}`;
    localStorage.setItem(SESSION_ID_KEY, sessionId);
    localStorage.setItem(SESSION_TIMESTAMP_KEY, Date.now().toString());
  } else {
    // 更新会话时间戳（表示会话仍然活跃）
    localStorage.setItem(SESSION_TIMESTAMP_KEY, Date.now().toString());
  }
  
  return sessionId;
}

/**
 * 清除会话ID
 */
export function clearSessionId(): void {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(SESSION_ID_KEY);
    localStorage.removeItem(SESSION_TIMESTAMP_KEY);
  }
}

/**
 * 获取请求头（包含会话ID）
 */
export function getSessionHeaders(): Record<string, string> {
  const sessionId = getSessionId();
  return sessionId ? { 'X-Session-ID': sessionId } : {};
}

