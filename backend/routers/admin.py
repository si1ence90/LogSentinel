"""
管理路由
提供数据管理功能（重置数据等）
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import delete, text
from pathlib import Path
import logging
import shutil

from ..database import get_db
from ..models import LogEntryDB, AlertDB, AnalysisJobDB

router = APIRouter(prefix="/api/admin", tags=["admin"])

logger = logging.getLogger(__name__)

# 上传文件目录
UPLOAD_DIR = Path(__file__).parent.parent.parent / "data" / "uploads"


@router.delete("/reset-all")
def reset_all_data(db: Session = Depends(get_db)):
    """
    重置所有数据（删除所有日志、告警、分析任务和上传的文件）
    
    注意：这是一个危险操作，会删除所有数据！
    
    Returns:
        删除结果
    """
    deleted_files_count = 0
    deleted_files_size = 0
    
    try:
        # 1. 删除所有上传的文件
        if UPLOAD_DIR.exists():
            for file_path in UPLOAD_DIR.glob("*.log"):
                try:
                    file_size = file_path.stat().st_size
                    file_path.unlink()
                    deleted_files_count += 1
                    deleted_files_size += file_size
                    logger.info(f"已删除上传文件: {file_path}")
                except Exception as e:
                    logger.warning(f"删除文件失败 {file_path}: {e}")
        
        # 2. 删除所有告警
        alerts_count = db.query(AlertDB).count()
        db.execute(delete(AlertDB))
        logger.info(f"已删除 {alerts_count} 条告警")
        
        # 3. 删除所有日志条目
        logs_count = db.query(LogEntryDB).count()
        db.execute(delete(LogEntryDB))
        logger.info(f"已删除 {logs_count} 条日志")
        
        # 4. 删除所有分析任务
        jobs_count = db.query(AnalysisJobDB).count()
        db.execute(delete(AnalysisJobDB))
        logger.info(f"已删除 {jobs_count} 个分析任务")
        
        # 5. 提交事务
        db.commit()
        
        # 6. 优化数据库（VACUUM）- 可选，但有助于回收空间
        # 注意：VACUUM 需要独占访问，在事务提交后执行
        try:
            # 使用数据库引擎直接执行 VACUUM
            from ..database import engine
            with engine.begin() as conn:
                conn.execute(text("VACUUM"))
            logger.info("数据库已优化（VACUUM）")
        except Exception as e:
            # VACUUM 失败不影响整体操作
            logger.warning(f"数据库优化失败（可忽略）: {e}")
        
        return {
            "success": True,
            "message": "所有数据已成功重置",
            "deleted": {
                "alerts": alerts_count,
                "logs": logs_count,
                "jobs": jobs_count,
                "files": deleted_files_count,
                "files_size_mb": round(deleted_files_size / 1024 / 1024, 2)
            }
        }
    except Exception as e:
        db.rollback()
        logger.error(f"重置数据时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"重置数据失败: {str(e)}")

