"""
诊断工具路由
用于调试和检查系统状态
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, text
import logging

from ..database import get_db
from ..models import LogEntryDB, AlertDB, AnalysisJobDB

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/diagnostics", tags=["diagnostics"])


@router.get("/status")
def get_system_status(db: Session = Depends(get_db)):
    """
    获取系统状态
    包括数据库记录数、最近的任务等
    """
    try:
        # 统计各表记录数
        log_count = db.query(func.count(LogEntryDB.id)).scalar() or 0
        alert_count = db.query(func.count(AlertDB.id)).scalar() or 0
        job_count = db.query(func.count(AnalysisJobDB.id)).scalar() or 0
        
        # 获取最近的任务
        recent_jobs = db.query(AnalysisJobDB).order_by(AnalysisJobDB.created_at.desc()).limit(5).all()
        jobs_info = [
            {
                "id": job.id,
                "filename": job.filename,
                "status": job.status,
                "total_logs": job.total_logs,
                "total_alerts": job.total_alerts,
                "error_message": job.error_message,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            }
            for job in recent_jobs
        ]
        
        # 获取最近的日志和告警
        recent_logs = db.query(LogEntryDB).order_by(LogEntryDB.timestamp.desc()).limit(5).all()
        recent_alerts = db.query(AlertDB).order_by(AlertDB.timestamp.desc()).limit(5).all()
        
        return {
            "database": {
                "log_entries": log_count,
                "alerts": alert_count,
                "analysis_jobs": job_count,
            },
            "recent_jobs": jobs_info,
            "recent_logs_count": len(recent_logs),
            "recent_alerts_count": len(recent_alerts),
        }
    except Exception as e:
        logger.error(f"获取系统状态失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取系统状态失败: {str(e)}")


@router.get("/test-db")
def test_database(db: Session = Depends(get_db)):
    """
    测试数据库连接
    """
    try:
        # 执行简单查询
        result = db.execute(text("SELECT 1")).scalar()
        return {
            "status": "ok",
            "message": "数据库连接正常",
            "test_query_result": result
        }
    except Exception as e:
        logger.error(f"数据库测试失败: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"数据库连接失败: {str(e)}"
        }

