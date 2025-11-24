"""
数据库 ORM 模型
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class LogEntryDB(Base):
    """
    日志条目数据库模型
    """
    __tablename__ = "log_entries"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), nullable=True, index=True)  # 会话ID，用于数据隔离
    timestamp = Column(DateTime, nullable=False, index=True)
    ip_address = Column(String(45), nullable=False, index=True)  # IPv6 最长 45 字符
    method = Column(String(10), nullable=False)
    url = Column(Text, nullable=False)
    status_code = Column(Integer, nullable=False, index=True)
    response_size = Column(Integer, nullable=True)
    referer = Column(Text, nullable=True)
    user_agent = Column(Text, nullable=True)
    request_body = Column(Text, nullable=True)
    raw_log = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联的告警
    alerts = relationship("AlertDB", back_populates="log_entry", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_timestamp_ip', 'timestamp', 'ip_address'),
        Index('idx_status_code', 'status_code'),
    )


class AlertDB(Base):
    """
    告警数据库模型
    """
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), nullable=True, index=True)  # 会话ID，用于数据隔离
    timestamp = Column(DateTime, nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    attack_type = Column(String(50), nullable=False, index=True)
    ip_address = Column(String(45), nullable=False, index=True)
    url = Column(Text, nullable=False)
    method = Column(String(10), nullable=False)
    matched_substring = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    log_entry_id = Column(Integer, ForeignKey("log_entries.id"), nullable=True, index=True)
    metadata_json = Column(Text, nullable=True)  # JSON 字符串存储额外元数据
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联的日志条目
    log_entry = relationship("LogEntryDB", back_populates="alerts")
    
    # 索引
    __table_args__ = (
        Index('idx_severity_type', 'severity', 'attack_type'),
        Index('idx_ip_timestamp', 'ip_address', 'timestamp'),
    )


class AnalysisJobDB(Base):
    """
    分析任务数据库模型（用于跟踪文件上传和分析状态）
    """
    __tablename__ = "analysis_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), nullable=True, index=True)  # 会话ID，用于数据隔离
    filename = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="pending")  # pending, processing, completed, failed
    total_logs = Column(Integer, nullable=True)
    total_alerts = Column(Integer, nullable=True)
    processed_logs = Column(Integer, nullable=True, default=0)  # 已处理的日志数
    processed_bytes = Column(Integer, nullable=True, default=0)  # 已处理的字节数
    file_size = Column(Integer, nullable=True)  # 文件总大小（字节）
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

