"""
文件上传路由
"""
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, BackgroundTasks, Depends, HTTPException, Header, Query
from sqlalchemy.orm import Session
from datetime import datetime
import uuid
import logging

from ..database import get_db, SessionLocal
from ..models import AnalysisJobDB
from ..services import AnalysisService
from ..schemas import UploadResponse, JobStatusResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/upload", tags=["upload"])

# 临时文件目录
UPLOAD_DIR = Path(__file__).parent.parent.parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def save_upload_file(file: UploadFile) -> Path:
    """
    保存上传的文件到临时目录
    
    Args:
        file: 上传的文件
        
    Returns:
        保存后的文件路径
        
    Raises:
        HTTPException: 如果文件大小超过限制
    """
    # 生成唯一文件名
    file_ext = Path(file.filename).suffix
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = UPLOAD_DIR / unique_filename
    
    # 验证文件大小（限制 1GB）
    MAX_FILE_SIZE = 1024 * 1024 * 1024  # 1GB
    
    # 保存文件并检查大小
    total_size = 0
    with open(file_path, "wb") as buffer:
        while True:
            chunk = file.file.read(8192)  # 8KB chunks
            if not chunk:
                break
            total_size += len(chunk)
            if total_size > MAX_FILE_SIZE:
                # 删除部分上传的文件
                if file_path.exists():
                    file_path.unlink()
                raise HTTPException(
                    status_code=400, 
                    detail=f"文件大小不能超过 1GB，当前文件大小: {total_size / 1024 / 1024:.2f} MB"
                )
            buffer.write(chunk)
    
    # 重置文件指针（如果需要）
    file.file.seek(0)
    
    logger.info(f"文件已保存: {file_path}, 大小: {total_size / 1024 / 1024:.2f} MB")
    return file_path


@router.post("", response_model=UploadResponse)
async def upload_log_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    x_session_id: str = Header(None, alias="X-Session-ID"),  # 从请求头获取
    session_id: str = Query(None),  # 或从查询参数获取（兼容性）
    db: Session = Depends(get_db)
):
    """
    上传日志文件并启动异步分析
    
    Args:
        background_tasks: FastAPI 后台任务
        file: 上传的日志文件
        db: 数据库会话
        
    Returns:
        上传响应，包含任务 ID
    """
    # 验证文件类型
    if not file.filename.endswith('.log'):
        raise HTTPException(status_code=400, detail="只支持 .log 文件")
    
    # 注意：文件大小验证在保存文件后进行，因为 FastAPI 的 UploadFile 在流式上传时
    # 无法提前获取完整文件大小。我们会在保存文件后检查大小。
    
    # 获取 session_id（优先使用请求头，其次查询参数）
    actual_session_id = x_session_id or session_id
    
    try:
        # 保存文件
        file_path = save_upload_file(file)
        
        # 创建分析任务记录
        job = AnalysisJobDB(
            session_id=actual_session_id,
            filename=file.filename,
            file_path=str(file_path),
            status="pending"
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        
        # 添加后台任务（需要在后台任务中创建新的数据库会话）
        def process_in_background(file_path: Path, job_id: int, session_id: str):
            """后台处理函数，创建新的数据库会话"""
            db_session = SessionLocal()
            try:
                logger.info(f"后台任务开始: 任务ID={job_id}, 文件={file_path}, session_id={session_id}")
                analysis_service = AnalysisService(db_session)
                result = analysis_service.process_log_file(file_path, job_id, session_id)
                logger.info(f"后台任务完成: 任务ID={job_id}, 结果={result}")
            except Exception as e:
                logger.error(f"❌ 后台任务处理失败: 任务ID={job_id}, 错误={e}", exc_info=True)
                # 确保任务状态被更新为失败
                try:
                    job = db_session.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
                    if job:
                        job.status = "failed"
                        job.error_message = str(e)
                        db_session.commit()
                        logger.error(f"任务 {job_id} 状态已更新为 failed")
                except Exception as db_error:
                    logger.error(f"更新任务状态失败: {db_error}", exc_info=True)
            finally:
                db_session.close()
                logger.info(f"后台任务数据库会话已关闭: 任务ID={job_id}")
        
        background_tasks.add_task(process_in_background, file_path, job.id, actual_session_id)
        
        logger.info(f"已创建分析任务: {job.id}, 文件: {file.filename}")
        
        return UploadResponse(
            job_id=job.id,
            filename=file.filename,
            status=job.status,
            message="文件上传成功，分析任务已启动"
        )
        
    except Exception as e:
        logger.error(f"上传文件时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"上传文件失败: {str(e)}")


@router.get("/{job_id}/status", response_model=JobStatusResponse)
def get_job_status(job_id: int, db: Session = Depends(get_db)):
    """
    获取分析任务状态
    
    Args:
        job_id: 任务 ID
        db: 数据库会话
        
    Returns:
        任务状态信息
    """
    job = db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return JobStatusResponse(
        job_id=job.id,
        filename=job.filename,
        status=job.status,
        total_logs=job.total_logs,
        total_alerts=job.total_alerts,
        processed_logs=job.processed_logs,
        processed_bytes=job.processed_bytes,
        file_size=job.file_size,
        error_message=job.error_message,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at
    )

