"""
会话管理路由
用于清理会话数据
"""
from fastapi import APIRouter, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
import logging

from ..database import get_db
from ..models import LogEntryDB, AlertDB, AnalysisJobDB

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/session", tags=["session"])


@router.delete("/{session_id}")
@router.post("/{session_id}/clear")  # 支持 POST 请求（用于 sendBeacon）
def clear_session_data(
    session_id: str,
    db: Session = Depends(get_db)
):
    """
    清理指定会话的所有数据
    
    Args:
        session_id: 会话ID
        db: 数据库会话
        
    Returns:
        清理结果
    """
    try:
        # 删除该会话的所有日志条目
        log_count = db.query(LogEntryDB).filter(LogEntryDB.session_id == session_id).delete()
        
        # 删除该会话的所有告警
        alert_count = db.query(AlertDB).filter(AlertDB.session_id == session_id).delete()
        
        # 删除该会话的所有分析任务
        job_count = db.query(AnalysisJobDB).filter(AnalysisJobDB.session_id == session_id).delete()
        
        db.commit()
        
        logger.info(f"已清理会话 {session_id}: {log_count} 条日志, {alert_count} 条告警, {job_count} 个任务")
        
        return {
            "success": True,
            "session_id": session_id,
            "deleted_logs": log_count,
            "deleted_alerts": alert_count,
            "deleted_jobs": job_count,
            "message": f"已清理会话数据: {log_count} 条日志, {alert_count} 条告警, {job_count} 个任务"
        }
    except Exception as e:
        db.rollback()
        logger.error(f"清理会话数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"清理会话数据失败: {str(e)}")

