"""
数据模型定义
使用 Pydantic 定义日志条目、告警和分析摘要的数据结构
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class Severity(str, Enum):
    """告警严重程度级别"""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    OTHERS = "Others"


class AttackType(str, Enum):
    """攻击类型枚举"""
    SQL_INJECTION = "SQL Injection"
    XSS = "Cross-Site Scripting"
    RCE = "Remote Code Execution"
    LFI = "Local File Inclusion"
    PATH_TRAVERSAL = "Path Traversal"
    WEBSHELL = "Webshell"
    SCANNER = "Scanner"
    BRUTE_FORCE = "Brute Force"
    DATA_EXFILTRATION = "Data Exfiltration"
    SENSITIVE_ACCESS = "Sensitive Access"
    OTHERS = "Others"


class LogEntry(BaseModel):
    """单条日志条目模型"""
    timestamp: datetime
    ip_address: str = Field(..., description="客户端 IP 地址")
    method: str = Field(..., description="HTTP 方法 (GET, POST, etc.)")
    url: str = Field(..., description="请求 URL")
    status_code: int = Field(..., description="HTTP 状态码")
    response_size: Optional[int] = Field(None, description="响应体大小（字节）")
    referer: Optional[str] = Field(None, description="Referer 头")
    user_agent: Optional[str] = Field(None, description="User-Agent 头")
    request_body: Optional[str] = Field(None, description="请求体内容")
    raw_log: Optional[str] = Field(None, description="原始日志行")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class Alert(BaseModel):
    """安全告警模型"""
    id: Optional[str] = Field(None, description="告警唯一标识")
    timestamp: datetime = Field(..., description="告警时间戳")
    severity: Severity = Field(..., description="严重程度")
    attack_type: AttackType = Field(..., description="攻击类型")
    ip_address: str = Field(..., description="攻击者 IP")
    url: str = Field(..., description="被攻击的 URL")
    method: str = Field(..., description="HTTP 方法")
    matched_substring: str = Field(..., description="匹配到的攻击载荷子串")
    description: str = Field(..., description="告警描述")
    log_entry: Optional[LogEntry] = Field(None, description="关联的日志条目")
    context_logs: Optional[List[LogEntry]] = Field(None, description="上下文日志（前后5分钟）")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AnalysisSummary(BaseModel):
    """分析摘要模型"""
    total_logs: int = Field(..., description="总日志条数")
    total_alerts: int = Field(..., description="总告警数")
    time_range_start: datetime = Field(..., description="时间范围开始")
    time_range_end: datetime = Field(..., description="时间范围结束")
    alerts_by_severity: Dict[Severity, int] = Field(..., description="按严重程度分组的告警数")
    alerts_by_type: Dict[AttackType, int] = Field(..., description="按攻击类型分组的告警数")
    top_attackers: List[Dict[str, Any]] = Field(..., description="Top N 攻击者")
    top_victim_urls: List[Dict[str, Any]] = Field(..., description="Top N 受害 URL")
    status_code_distribution: Dict[int, int] = Field(..., description="状态码分布")
    unique_ips: int = Field(..., description="唯一 IP 数量")
    total_requests: int = Field(..., description="总请求数")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

