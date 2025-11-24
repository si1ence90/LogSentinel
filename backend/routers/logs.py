"""
日志时间线路由
"""
from fastapi import APIRouter, Depends, Query, Header
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from ..database import get_db
from ..services import TrendService, LogExplorerService
from ..schemas import TrendResponse, TimeSeriesPoint, LogListResponse, LogEntryResponse, FacetsResponse

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("/trend", response_model=TrendResponse)
def get_log_trend(
    interval_minutes: int = Query(60, ge=1, le=1440, description="时间间隔（分钟）"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取日志时间线趋势数据
    
    Args:
        interval_minutes: 时间间隔（分钟），默认 60 分钟
        start_time: 开始时间，默认最近 24 小时
        end_time: 结束时间，默认当前时间
        db: 数据库会话
        
    Returns:
        时间序列趋势数据
    """
    actual_session_id = x_session_id or session_id
    service = TrendService(db)
    trend_data = service.get_trend(
        interval_minutes=interval_minutes,
        start_time=start_time,
        end_time=end_time,
        session_id=actual_session_id
    )
    
    # 转换为响应模型
    time_series_points = [
        TimeSeriesPoint(
            timestamp=point["timestamp"],
            total_traffic=point["total_traffic"],
            attack_traffic=point["attack_traffic"]
        )
        for point in trend_data
    ]
    
    # 生成间隔字符串
    if interval_minutes < 60:
        interval_str = f"{interval_minutes}m"
    elif interval_minutes < 1440:
        interval_str = f"{interval_minutes // 60}h"
    else:
        interval_str = f"{interval_minutes // 1440}d"
    
    return TrendResponse(
        data=time_series_points,
        interval=interval_str
    )


@router.get("/explorer", response_model=LogListResponse)
def get_logs(
    search: Optional[str] = Query(None, description="全文搜索"),
    status_code: Optional[int] = Query(None, description="状态码筛选"),
    method: Optional[str] = Query(None, description="HTTP 方法筛选"),
    ip_address: Optional[str] = Query(None, description="IP 地址筛选"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    url: Optional[str] = Query(None, description="URL 筛选"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页大小"),
    db: Session = Depends(get_db)
):
    """
    查询日志条目（支持多种筛选条件）
    """
    actual_session_id = x_session_id or session_id
    service = LogExplorerService(db)
    result = service.get_logs(
        search=search,
        status_code=status_code,
        method=method,
        ip_address=ip_address,
        start_time=start_time,
        end_time=end_time,
        url=url,
        session_id=actual_session_id,
        page=page,
        page_size=page_size
    )
    
    # 转换为响应模型
    log_items = [
        LogEntryResponse(
            id=log.id,
            timestamp=log.timestamp,
            ip_address=log.ip_address,
            method=log.method,
            url=log.url,
            status_code=log.status_code,
            response_size=log.response_size,
            referer=log.referer,
            user_agent=log.user_agent,
            raw_log=log.raw_log
        )
        for log in result["items"]
    ]
    
    return LogListResponse(
        items=log_items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"]
    )


@router.get("/facets", response_model=FacetsResponse)
def get_facets(
    search: Optional[str] = Query(None, description="全文搜索"),
    status_code: Optional[int] = Query(None, description="状态码筛选"),
    method: Optional[str] = Query(None, description="HTTP 方法筛选"),
    ip_address: Optional[str] = Query(None, description="IP 地址筛选"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    url: Optional[str] = Query(None, description="URL 筛选"),
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    session_id: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=50, description="返回数量限制"),
    db: Session = Depends(get_db)
):
    """
    获取 Facets（Top IP 和 Top URL）
    """
    actual_session_id = x_session_id or session_id
    service = LogExplorerService(db)
    facets = service.get_facets(
        search=search,
        status_code=status_code,
        method=method,
        ip_address=ip_address,
        start_time=start_time,
        end_time=end_time,
        url=url,
        session_id=actual_session_id,
        limit=limit
    )
    
    return FacetsResponse(
        top_ips=facets["top_ips"],
        top_urls=facets["top_urls"]
    )

