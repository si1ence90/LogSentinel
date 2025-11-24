"""
Pydantic 响应和请求模型
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from analysis_engine.models import Severity, AttackType


class UploadResponse(BaseModel):
    """文件上传响应"""
    job_id: int = Field(..., description="分析任务 ID")
    filename: str = Field(..., description="文件名")
    status: str = Field(..., description="任务状态")
    message: str = Field(..., description="响应消息")


class JobStatusResponse(BaseModel):
    """分析任务状态响应"""
    job_id: int = Field(..., description="任务 ID")
    filename: str = Field(..., description="文件名")
    status: str = Field(..., description="任务状态: pending, processing, completed, failed")
    total_logs: Optional[int] = Field(None, description="总日志数")
    total_alerts: Optional[int] = Field(None, description="总告警数")
    processed_logs: Optional[int] = Field(None, description="已处理的日志数")
    processed_bytes: Optional[int] = Field(None, description="已处理的字节数")
    file_size: Optional[int] = Field(None, description="文件总大小（字节）")
    error_message: Optional[str] = Field(None, description="错误信息")
    started_at: Optional[datetime] = Field(None, description="开始时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    created_at: datetime = Field(..., description="创建时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class DashboardStats(BaseModel):
    """仪表盘统计数据"""
    total_requests: int = Field(..., description="总请求数")
    total_alerts: int = Field(..., description="总告警数")
    unique_ips: int = Field(..., description="唯一 IP 数")
    alerts_by_severity: Dict[str, int] = Field(..., description="按严重程度分布的告警数")
    alerts_by_type: Dict[str, int] = Field(..., description="按攻击类型分布的告警数")
    top_attackers: List[Dict[str, Any]] = Field(..., description="Top 5 攻击源 IP")


class AlertResponse(BaseModel):
    """告警响应模型"""
    id: int
    timestamp: datetime
    severity: str
    attack_type: str
    ip_address: str
    url: str
    method: str
    matched_substring: str
    description: Optional[str] = None
    log_entry_id: Optional[int] = None
    raw_log: Optional[str] = None  # 原始日志
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AlertListResponse(BaseModel):
    """告警列表响应（带分页）"""
    items: List[AlertResponse] = Field(..., description="告警列表")
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页大小")
    total_pages: int = Field(..., description="总页数")


class TimeSeriesPoint(BaseModel):
    """时间序列数据点"""
    timestamp: datetime = Field(..., description="时间点")
    total_traffic: int = Field(..., description="总流量")
    attack_traffic: int = Field(..., description="攻击流量")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TrendResponse(BaseModel):
    """时间线趋势响应"""
    data: List[TimeSeriesPoint] = Field(..., description="时间序列数据")
    interval: str = Field(..., description="时间间隔（如 '1h', '5m'）")


class AlertQueryParams(BaseModel):
    """告警查询参数"""
    severity: Optional[Severity] = None
    attack_type: Optional[AttackType] = None
    source_ip: Optional[str] = None
    page: int = Field(1, ge=1, description="页码")
    page_size: int = Field(20, ge=1, le=100, description="每页大小")


class LogEntryResponse(BaseModel):
    """日志条目响应模型"""
    id: int
    timestamp: datetime
    ip_address: str
    method: str
    url: str
    status_code: int
    response_size: Optional[int] = None
    referer: Optional[str] = None
    user_agent: Optional[str] = None
    raw_log: Optional[str] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class LogListResponse(BaseModel):
    """日志列表响应（带分页）"""
    items: List[LogEntryResponse] = Field(..., description="日志列表")
    total: int = Field(..., description="总记录数")
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页大小")
    total_pages: int = Field(..., description="总页数")


class FacetItem(BaseModel):
    """Facet 项"""
    value: str = Field(..., description="值")
    count: int = Field(..., description="计数")


class FacetsResponse(BaseModel):
    """Facets 响应"""
    top_ips: List[FacetItem] = Field(..., description="Top IP")
    top_urls: List[FacetItem] = Field(..., description="Top URL")
