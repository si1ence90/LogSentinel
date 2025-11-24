"""
仪表盘路由
"""
from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..services import DashboardService
from ..schemas import DashboardStats

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取仪表盘统计数据
    
    Args:
        x_session_id: 从请求头获取会话ID
        session_id: 从查询参数获取会话ID（兼容性）
        db: 数据库会话
        
    Returns:
        仪表盘统计数据
    """
    actual_session_id = x_session_id or session_id
    service = DashboardService(db)
    stats = service.get_stats(session_id=actual_session_id)
    
    return DashboardStats(**stats)

