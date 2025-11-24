"""
告警查询路由
"""
from fastapi import APIRouter, Depends, Query, Header
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..services import AlertService
from ..schemas import AlertListResponse, AlertResponse
from ..models import AlertDB, LogEntryDB
from analysis_engine.models import Severity, AttackType

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
def get_alerts(
    severity: Optional[Severity] = Query(None, description="严重程度筛选"),
    attack_type: Optional[AttackType] = Query(None, description="攻击类型筛选"),
    source_ip: Optional[str] = Query(None, description="源 IP 筛选"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None, description="会话ID"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页大小"),
    sort_by: Optional[str] = Query(None, description="排序字段（severity 或 timestamp）"),
    sort_order: Optional[str] = Query('desc', description="排序方向（asc 或 desc）"),
    db: Session = Depends(get_db)
):
    """
    查询告警列表（支持筛选和分页）
    
    Args:
        severity: 严重程度筛选
        attack_type: 攻击类型筛选
        source_ip: 源 IP 筛选
        page: 页码
        page_size: 每页大小
        db: 数据库会话
        
    Returns:
        告警列表和分页信息
    """
    actual_session_id = x_session_id or session_id
    service = AlertService(db)
    result = service.get_alerts(
        severity=severity,
        attack_type=attack_type,
        source_ip=source_ip,
        session_id=actual_session_id,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    # 转换为响应模型
    from ..models import LogEntryDB
    alert_items = []
    for alert in result["items"]:
        raw_log = None
        if alert.log_entry_id:
            log_entry = db.query(LogEntryDB).filter(LogEntryDB.id == alert.log_entry_id).first()
            if log_entry:
                raw_log = log_entry.raw_log
        
        alert_items.append(
            AlertResponse(
                id=alert.id,
                timestamp=alert.timestamp,
                severity=alert.severity,
                attack_type=alert.attack_type,
                ip_address=alert.ip_address,
                url=alert.url,
                method=alert.method,
                matched_substring=alert.matched_substring,
                description=alert.description,
                log_entry_id=alert.log_entry_id,
                raw_log=raw_log
            )
        )
    
    return AlertListResponse(
        items=alert_items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"]
    )


@router.get("/filter-options")
def get_filter_options(
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None, description="会话ID"),
    db: Session = Depends(get_db)
):
    """
    获取可用的筛选选项（基于当前数据）
    
    Returns:
        包含可用选项的字典
    """
    actual_session_id = x_session_id or session_id
    service = AlertService(db)
    options = service.get_filter_options(session_id=actual_session_id)
    return options

