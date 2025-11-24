"""
业务逻辑服务层
"""
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_, or_, case
import json
import logging

from .models import LogEntryDB, AlertDB, AnalysisJobDB
from analysis_engine import LogParser, AttackDetector, AnomalyDetector
from analysis_engine.models import Severity, AttackType
from analysis_engine.models import Severity, AttackType

logger = logging.getLogger(__name__)


class AnalysisService:
    """分析服务类"""
    
    def __init__(self, db: Session):
        self.db = db
        self.parser = LogParser(log_format="combined")
        self.attack_detector = AttackDetector()
        self.anomaly_detector = AnomalyDetector()
    
    def process_log_file(self, file_path: Path, job_id: int, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        处理日志文件：解析、检测、存储（支持大文件流式处理）
        
        Args:
            file_path: 日志文件路径
            job_id: 分析任务 ID
            session_id: 会话ID
            
        Returns:
            处理结果字典
        """
        try:
            logger.info(f"=== 开始处理任务 {job_id} ===")
            logger.info(f"文件路径: {file_path}")
            
            # 更新任务状态
            job = self.db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
            if not job:
                raise ValueError(f"任务 {job_id} 不存在")
            
            # 获取文件大小
            file_size = file_path.stat().st_size if file_path.exists() else 0
            job.status = "processing"
            job.started_at = datetime.utcnow()
            job.file_size = file_size
            job.processed_bytes = 0
            job.processed_logs = 0
            self.db.commit()
            logger.info(f"任务状态已更新为 processing，文件大小: {file_size / 1024 / 1024:.2f} MB")
            
            # 判断是否使用流式处理（大于50MB使用流式处理）
            use_streaming = file_size > 50 * 1024 * 1024  # 50MB
            
            if use_streaming:
                return self._process_log_file_streaming(file_path, job_id, session_id, file_size)
            else:
                return self._process_log_file_small(file_path, job_id, session_id)
            
        except Exception as e:
            logger.error(f"❌ 处理日志文件时出错: {e}", exc_info=True)
            # 更新任务状态为失败
            try:
                job = self.db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
                if job:
                    job.status = "failed"
                    job.error_message = str(e)
                    self.db.commit()
                    logger.error(f"任务 {job_id} 状态已更新为 failed")
            except Exception as db_error:
                logger.error(f"更新任务状态失败: {db_error}", exc_info=True)
            raise
    
    def _process_log_file_streaming(
        self, 
        file_path: Path, 
        job_id: int, 
        session_id: Optional[str], 
        file_size: int
    ) -> Dict[str, Any]:
        """流式处理大文件"""
        logger.info("使用流式处理模式")
        
        total_logs = 0
        total_alerts = 0
        chunk_size = 20000  # 每批处理2万条日志
        batch_size = 1000  # 数据库批量插入大小
        
        # 进度回调函数
        def update_progress(processed_lines: int, total_lines: int):
            """更新处理进度"""
            try:
                job = self.db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
                if job:
                    # 估算已处理的字节数（假设平均每行200字节）
                    estimated_bytes = int(processed_lines * 200)
                    job.processed_logs = processed_lines
                    job.processed_bytes = min(estimated_bytes, file_size)
                    self.db.commit()
            except Exception as e:
                logger.warning(f"更新进度失败: {e}")
        
        # 流式解析和处理
        chunk_count = 0
        for df_chunk in self.parser.parse_file_streaming(file_path, chunk_size=chunk_size, progress_callback=update_progress):
            chunk_count += 1
            logger.info(f"处理批次 {chunk_count}: {len(df_chunk)} 条日志")
            
            if df_chunk.empty:
                continue
            
            # 攻击检测
            df_chunk = self.attack_detector.scan(df_chunk)
            attack_logs_chunk = df_chunk[df_chunk['is_attack'] == True]
            
            # 异常检测
            df_chunk = self.anomaly_detector.detect_scanners(df_chunk)
            df_chunk = self.anomaly_detector.detect_high_freq(df_chunk)
            df_chunk = self.anomaly_detector.detect_sensitive_access(df_chunk)
            df_chunk = self.anomaly_detector.detect_brute_force(df_chunk)
            
            # 存储日志条目（分批）
            log_entries = []
            timestamp_to_log_entry = {}
            
            for idx, row in df_chunk.iterrows():
                raw_log_value = row.get('raw_log')
                if pd.isna(raw_log_value) or raw_log_value is None:
                    raw_log_value = None
                
                log_entry = LogEntryDB(
                    session_id=session_id,
                    timestamp=idx,
                    ip_address=row.get('ip_address', ''),
                    method=row.get('method', ''),
                    url=row.get('url', ''),
                    status_code=row.get('status_code', 0),
                    response_size=row.get('response_size'),
                    referer=row.get('referer'),
                    user_agent=row.get('user_agent'),
                    request_body=row.get('request_body'),
                    raw_log=raw_log_value
                )
                log_entries.append(log_entry)
                timestamp_to_log_entry[idx] = log_entry
            
            # 批量插入日志
            for i in range(0, len(log_entries), batch_size):
                batch = log_entries[i:i + batch_size]
                try:
                    self.db.add_all(batch)
                    self.db.flush()  # 刷新以获取ID
                    for log_entry in batch:
                        self.db.refresh(log_entry)
                    total_logs += len(batch)
                except Exception as e:
                    self.db.rollback()
                    logger.error(f"存储日志批次失败: {e}", exc_info=True)
                    raise
            
            self.db.commit()
            logger.info(f"已存储批次 {chunk_count} 的日志: {len(log_entries)} 条")
            
            # 存储告警（如果有）
            if not attack_logs_chunk.empty:
                alerts = []
                for idx, row in attack_logs_chunk.iterrows():
                    severity_value = row.get('severity')
                    if pd.isna(severity_value) or severity_value is None or severity_value == '':
                        severity_value = Severity.OTHERS.value
                    else:
                        severity_value = str(severity_value)
                    
                    attack_type_value = row.get('attack_type')
                    if pd.isna(attack_type_value) or attack_type_value is None or attack_type_value == '':
                        attack_type_value = AttackType.OTHERS.value
                    else:
                        attack_type_value = str(attack_type_value)
                    
                    log_entry_id = None
                    if idx in timestamp_to_log_entry:
                        log_entry = timestamp_to_log_entry[idx]
                        if log_entry.id:
                            log_entry_id = log_entry.id
                    
                    alert = AlertDB(
                        session_id=session_id,
                        timestamp=idx,
                        severity=severity_value,
                        attack_type=attack_type_value,
                        ip_address=str(row.get('ip_address', '')),
                        url=str(row.get('url', '')),
                        method=str(row.get('method', '')),
                        matched_substring=str(row.get('matched_substring', '')),
                        description=f"检测到 {attack_type_value} 攻击",
                        log_entry_id=log_entry_id,
                        metadata_json=json.dumps({
                            'is_scanner': bool(row.get('is_scanner', False)),
                            'is_high_freq': bool(row.get('is_high_freq', False)),
                            'is_sensitive_access': bool(row.get('is_sensitive_access', False)),
                            'is_brute_force': bool(row.get('is_brute_force', False)),
                        })
                    )
                    alerts.append(alert)
                
                # 批量插入告警
                for i in range(0, len(alerts), batch_size):
                    batch = alerts[i:i + batch_size]
                    try:
                        self.db.add_all(batch)
                        self.db.commit()
                        total_alerts += len(batch)
                    except Exception as e:
                        self.db.rollback()
                        logger.error(f"存储告警批次失败: {e}", exc_info=True)
                        raise
                
                logger.info(f"已存储批次 {chunk_count} 的告警: {len(alerts)} 条")
            
            # 释放内存
            del df_chunk, attack_logs_chunk, log_entries, timestamp_to_log_entry
        
        # 更新任务状态
        job = self.db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
        if job:
            job.status = "completed"
            job.total_logs = total_logs
            job.total_alerts = total_alerts
            job.processed_logs = total_logs
            job.processed_bytes = file_size
            job.completed_at = datetime.utcnow()
            self.db.commit()
            logger.info(f"✓ 任务 {job_id} 完成: {total_logs} 条日志, {total_alerts} 条告警")
        
        return {
            "success": True,
            "total_logs": total_logs,
            "total_alerts": total_alerts
        }
    
    def _process_log_file_small(
        self, 
        file_path: Path, 
        job_id: int, 
        session_id: Optional[str]
    ) -> Dict[str, Any]:
        """处理小文件（原有逻辑，保持兼容性）"""
        logger.info("使用小文件处理模式")
        
        # 解析日志文件
        df = self.parser.parse_file(file_path)
        
        if df.empty:
            error_msg = f"日志文件为空或无法解析: {file_path}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        total_logs = len(df)
        logger.info(f"解析完成，共 {total_logs} 条日志")
        
        # 攻击检测
        logger.info("开始攻击检测")
        df = self.attack_detector.scan(df)
        attack_logs = df[df['is_attack'] == True]
        total_alerts = len(attack_logs)
        logger.info(f"攻击检测完成，发现 {total_alerts} 条攻击")
        
        # 异常检测
        logger.info("开始异常检测")
        df = self.anomaly_detector.detect_scanners(df)
        df = self.anomaly_detector.detect_high_freq(df)
        df = self.anomaly_detector.detect_sensitive_access(df)
        df = self.anomaly_detector.detect_brute_force(df)
        
        # 存储日志条目
        logger.info(f"开始存储日志条目，共 {len(df)} 条")
        log_entries = []
        timestamp_to_log_entry = {}
        
        for idx, row in df.iterrows():
            raw_log_value = row.get('raw_log')
            if pd.isna(raw_log_value) or raw_log_value is None:
                raw_log_value = None
            
            log_entry = LogEntryDB(
                session_id=session_id,
                timestamp=idx,
                ip_address=row.get('ip_address', ''),
                method=row.get('method', ''),
                url=row.get('url', ''),
                status_code=row.get('status_code', 0),
                response_size=row.get('response_size'),
                referer=row.get('referer'),
                user_agent=row.get('user_agent'),
                request_body=row.get('request_body'),
                raw_log=raw_log_value
            )
            log_entries.append(log_entry)
            timestamp_to_log_entry[idx] = log_entry
        
        # 批量插入
        batch_size = 1000
        total_stored = 0
        for i in range(0, len(log_entries), batch_size):
            batch = log_entries[i:i + batch_size]
            try:
                self.db.add_all(batch)
                self.db.flush()
                for log_entry in batch:
                    self.db.refresh(log_entry)
                total_stored += len(batch)
            except Exception as e:
                self.db.rollback()
                logger.error(f"存储批次失败: {e}", exc_info=True)
                raise
        
        self.db.commit()
        logger.info(f"✓ 已存储 {total_stored} 条日志条目到数据库")
        
        # 存储告警
        logger.info("开始存储告警")
        alerts = []
        for idx, row in attack_logs.iterrows():
            severity_value = row.get('severity')
            if pd.isna(severity_value) or severity_value is None or severity_value == '':
                severity_value = Severity.OTHERS.value
            else:
                severity_value = str(severity_value)
            
            attack_type_value = row.get('attack_type')
            if pd.isna(attack_type_value) or attack_type_value is None or attack_type_value == '':
                attack_type_value = AttackType.OTHERS.value
            else:
                attack_type_value = str(attack_type_value)
            
            log_entry_id = None
            if idx in timestamp_to_log_entry:
                log_entry = timestamp_to_log_entry[idx]
                if log_entry.id:
                    log_entry_id = log_entry.id
            
            alert = AlertDB(
                session_id=session_id,
                timestamp=idx,
                severity=severity_value,
                attack_type=attack_type_value,
                ip_address=str(row.get('ip_address', '')),
                url=str(row.get('url', '')),
                method=str(row.get('method', '')),
                matched_substring=str(row.get('matched_substring', '')),
                description=f"检测到 {attack_type_value} 攻击",
                log_entry_id=log_entry_id,
                metadata_json=json.dumps({
                    'is_scanner': bool(row.get('is_scanner', False)),
                    'is_high_freq': bool(row.get('is_high_freq', False)),
                    'is_sensitive_access': bool(row.get('is_sensitive_access', False)),
                    'is_brute_force': bool(row.get('is_brute_force', False)),
                })
            )
            alerts.append(alert)
        
        # 批量插入告警
        if alerts:
            total_alerts_stored = 0
            for i in range(0, len(alerts), batch_size):
                batch = alerts[i:i + batch_size]
                try:
                    self.db.add_all(batch)
                    self.db.commit()
                    total_alerts_stored += len(batch)
                except Exception as e:
                    self.db.rollback()
                    logger.error(f"存储告警批次失败: {e}", exc_info=True)
                    raise
            logger.info(f"✓ 已存储 {total_alerts_stored} 条告警到数据库")
        
        # 更新任务状态
        job = self.db.query(AnalysisJobDB).filter(AnalysisJobDB.id == job_id).first()
        if job:
            job.status = "completed"
            job.total_logs = total_logs
            job.total_alerts = total_alerts
            job.processed_logs = total_logs
            job.processed_bytes = file_path.stat().st_size if file_path.exists() else 0
            job.completed_at = datetime.utcnow()
            self.db.commit()
            logger.info(f"✓ 任务 {job_id} 完成: {total_logs} 条日志, {total_alerts} 条告警")
        
        return {
            "success": True,
            "total_logs": total_logs,
            "total_alerts": total_alerts
        }


class DashboardService:
    """仪表盘服务类"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_stats(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        获取仪表盘统计数据
        
        Args:
            session_id: 会话ID，用于数据隔离
        
        Returns:
            统计数据字典
        """
        # 构建基础查询（如果提供了 session_id，则过滤）
        # 注意：为了向后兼容，如果 session_id 为 None，也查询 session_id 为 NULL 的数据
        log_query = self.db.query(LogEntryDB)
        alert_query = self.db.query(AlertDB)
        
        if session_id:
            # 查询匹配的 session_id 或 NULL（向后兼容旧数据）
            log_query = log_query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
            alert_query = alert_query.filter(
                (AlertDB.session_id == session_id) | (AlertDB.session_id.is_(None))
            )
        
        # 总请求数
        total_requests = log_query.count() or 0
        
        # 总告警数
        total_alerts = alert_query.count() or 0
        
        # 唯一 IP 数
        unique_ips_query = self.db.query(func.count(func.distinct(LogEntryDB.ip_address)))
        if session_id:
            # 向后兼容：也查询 session_id 为 NULL 的数据
            unique_ips_query = unique_ips_query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
        unique_ips = unique_ips_query.scalar() or 0
        
        # 按严重程度分布的告警数
        severity_query = alert_query.with_entities(AlertDB.severity, func.count(AlertDB.id))
        severity_counts = severity_query.group_by(AlertDB.severity).all()
        alerts_by_severity = {severity: count for severity, count in severity_counts}
        
        # 按攻击类型分布的告警数
        type_query = alert_query.with_entities(AlertDB.attack_type, func.count(AlertDB.id))
        type_counts = type_query.group_by(AlertDB.attack_type).all()
        alerts_by_type = {attack_type: count for attack_type, count in type_counts}
        
        # Top 5 攻击源 IP
        top_attackers_query = alert_query.with_entities(
            AlertDB.ip_address,
            func.count(AlertDB.id).label('alert_count')
        )
        top_attackers = (
            top_attackers_query
            .group_by(AlertDB.ip_address)
            .order_by(desc('alert_count'))
            .limit(5)
            .all()
        )
        
        top_attackers_list = [
            {
                "ip_address": ip,
                "alert_count": count
            }
            for ip, count in top_attackers
        ]
        
        return {
            "total_requests": total_requests,
            "total_alerts": total_alerts,
            "unique_ips": unique_ips,
            "alerts_by_severity": alerts_by_severity,
            "alerts_by_type": alerts_by_type,
            "top_attackers": top_attackers_list
        }


class AlertService:
    """告警服务类"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_alerts(
        self,
        severity: Optional[Severity] = None,
        attack_type: Optional[AttackType] = None,
        source_ip: Optional[str] = None,
        session_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = 'desc'
    ) -> Dict[str, Any]:
        """
        查询告警（支持筛选、分页和排序）
        
        Args:
            severity: 严重程度筛选
            attack_type: 攻击类型筛选
            source_ip: 源 IP 筛选
            session_id: 会话ID，用于数据隔离
            page: 页码
            page_size: 每页大小
            sort_by: 排序字段（'severity' 或 'timestamp'）
            sort_order: 排序方向（'asc' 或 'desc'）
            
        Returns:
            告警列表和分页信息
        """
        # 构建查询
        query = self.db.query(AlertDB)
        
        # 会话ID过滤（向后兼容：也查询 session_id 为 NULL 的数据）
        if session_id:
            query = query.filter(
                (AlertDB.session_id == session_id) | (AlertDB.session_id.is_(None))
            )
        
        if severity:
            query = query.filter(AlertDB.severity == severity.value)
        if attack_type:
            query = query.filter(AlertDB.attack_type == attack_type.value)
        if source_ip:
            query = query.filter(AlertDB.ip_address == source_ip)
        
        # 总数
        total = query.count()
        
        # 排序
        if sort_by == 'severity':
            # 严重程度排序：使用 CASE WHEN 实现自定义排序
            severity_order = case(
                (AlertDB.severity == 'Critical', 5),
                (AlertDB.severity == 'High', 4),
                (AlertDB.severity == 'Medium', 3),
                (AlertDB.severity == 'Low', 2),
                else_=1  # Others 和其他值
            )
            if sort_order == 'asc':
                query = query.order_by(severity_order.asc(), desc(AlertDB.timestamp))
            else:
                query = query.order_by(severity_order.desc(), desc(AlertDB.timestamp))
        elif sort_by == 'timestamp':
            if sort_order == 'asc':
                query = query.order_by(AlertDB.timestamp.asc())
            else:
                query = query.order_by(desc(AlertDB.timestamp))
        else:
            # 默认按严重程度降序排序
            severity_order = case(
                (AlertDB.severity == 'Critical', 5),
                (AlertDB.severity == 'High', 4),
                (AlertDB.severity == 'Medium', 3),
                (AlertDB.severity == 'Low', 2),
                else_=1
            )
            query = query.order_by(severity_order.desc(), desc(AlertDB.timestamp))
        
        # 分页
        offset = (page - 1) * page_size
        alerts = query.offset(offset).limit(page_size).all()
        
        # 计算总页数
        total_pages = (total + page_size - 1) // page_size
        
        return {
            "items": alerts,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        }
    
    def get_filter_options(self, session_id: Optional[str] = None) -> Dict[str, List[str]]:
        """
        获取可用的筛选选项（基于当前数据）
        
        Args:
            session_id: 会话ID，用于数据隔离
            
        Returns:
            包含可用选项的字典
        """
        # 构建基础查询
        query = self.db.query(AlertDB)
        
        # 会话ID过滤（向后兼容：也查询 session_id 为 NULL 的数据）
        if session_id:
            query = query.filter(
                (AlertDB.session_id == session_id) | (AlertDB.session_id.is_(None))
            )
        
        # 获取所有唯一的严重程度
        severities = (
            query.with_entities(AlertDB.severity)
            .distinct()
            .all()
        )
        severity_list = [s[0] for s in severities if s[0]]
        
        # 获取所有唯一的攻击类型
        attack_types = (
            query.with_entities(AlertDB.attack_type)
            .distinct()
            .all()
        )
        attack_type_list = [a[0] for a in attack_types if a[0]]
        
        # 获取所有唯一的源 IP
        source_ips = (
            query.with_entities(AlertDB.ip_address)
            .distinct()
            .all()
        )
        source_ip_list = [ip[0] for ip in source_ips if ip[0]]
        
        return {
            "severities": sorted(severity_list),
            "attack_types": sorted(attack_type_list),
            "source_ips": sorted(source_ip_list)
        }


class LogExplorerService:
    """日志浏览器服务类"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_logs(
        self,
        search: Optional[str] = None,
        status_code: Optional[int] = None,
        method: Optional[str] = None,
        ip_address: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        url: Optional[str] = None,
        session_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 50
    ) -> Dict[str, Any]:
        """
        查询日志条目（支持多种筛选条件）
        
        Args:
            search: 全文搜索（在 URL、User-Agent、Raw Log 中搜索）
            status_code: 状态码筛选
            method: HTTP 方法筛选
            ip_address: IP 地址筛选
            start_time: 开始时间
            end_time: 结束时间
            url: URL 筛选
            session_id: 会话ID，用于数据隔离
            page: 页码
            page_size: 每页大小
            
        Returns:
            日志列表和分页信息
        """
        # 构建查询
        query = self.db.query(LogEntryDB)
        
        # 会话ID过滤（向后兼容：也查询 session_id 为 NULL 的数据）
        if session_id:
            query = query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
        
        # 时间范围筛选
        if start_time:
            query = query.filter(LogEntryDB.timestamp >= start_time)
        if end_time:
            query = query.filter(LogEntryDB.timestamp <= end_time)
        
        # 状态码筛选
        if status_code:
            query = query.filter(LogEntryDB.status_code == status_code)
        
        # HTTP 方法筛选
        if method:
            query = query.filter(LogEntryDB.method == method.upper())
        
        # IP 地址筛选
        if ip_address:
            query = query.filter(LogEntryDB.ip_address == ip_address)
        
        # URL 筛选
        if url:
            query = query.filter(LogEntryDB.url.contains(url))
        
        # 全文搜索（在 URL、User-Agent、Raw Log 中搜索）
        if search:
            search_filter = or_(
                LogEntryDB.url.contains(search),
                LogEntryDB.user_agent.contains(search),
                LogEntryDB.raw_log.contains(search)
            )
            query = query.filter(search_filter)
        
        # 总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        logs = query.order_by(desc(LogEntryDB.timestamp)).offset(offset).limit(page_size).all()
        
        # 计算总页数
        total_pages = (total + page_size - 1) // page_size
        
        return {
            "items": logs,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        }
    
    def get_facets(
        self,
        status_code: Optional[int] = None,
        method: Optional[str] = None,
        ip_address: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        url: Optional[str] = None,
        search: Optional[str] = None,
        session_id: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        获取 Facets（Top IP 和 Top URL）
        基于当前筛选条件统计
        
        Args:
            status_code: 状态码筛选
            method: HTTP 方法筛选
            ip_address: IP 地址筛选（如果指定，则不统计 IP Facet）
            start_time: 开始时间
            end_time: 结束时间
            url: URL 筛选（如果指定，则不统计 URL Facet）
            search: 全文搜索
            session_id: 会话ID，用于数据隔离
            limit: 返回数量限制
            
        Returns:
            Facets 数据
        """
        # 构建基础查询（与 get_logs 相同的筛选条件）
        query = self.db.query(LogEntryDB)
        
        # 会话ID过滤（向后兼容：也查询 session_id 为 NULL 的数据）
        if session_id:
            query = query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
        
        # 时间范围筛选
        if start_time:
            query = query.filter(LogEntryDB.timestamp >= start_time)
        if end_time:
            query = query.filter(LogEntryDB.timestamp <= end_time)
        if status_code:
            query = query.filter(LogEntryDB.status_code == status_code)
        if method:
            query = query.filter(LogEntryDB.method == method.upper())
        if url:
            query = query.filter(LogEntryDB.url.contains(url))
        if search:
            search_filter = or_(
                LogEntryDB.url.contains(search),
                LogEntryDB.user_agent.contains(search),
                LogEntryDB.raw_log.contains(search)
            )
            query = query.filter(search_filter)
        
        # Top IP（如果未指定 IP 筛选）
        top_ips = []
        if not ip_address:
            ip_counts = (
                query.with_entities(LogEntryDB.ip_address, func.count(LogEntryDB.id).label('count'))
                .group_by(LogEntryDB.ip_address)
                .order_by(desc('count'))
                .limit(limit)
                .all()
            )
            top_ips = [{"value": ip, "count": count} for ip, count in ip_counts]
        
        # Top URL（如果未指定 URL 筛选）
        top_urls = []
        if not url:
            url_counts = (
                query.with_entities(LogEntryDB.url, func.count(LogEntryDB.id).label('count'))
                .group_by(LogEntryDB.url)
                .order_by(desc('count'))
                .limit(limit)
                .all()
            )
            top_urls = [{"value": url, "count": count} for url, count in url_counts]
        
        return {
            "top_ips": top_ips,
            "top_urls": top_urls
        }


class TrendService:
    """时间线趋势服务类"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_trend(
        self,
        interval_minutes: int = 60,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        session_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        获取时间序列趋势数据
        
        Args:
            interval_minutes: 时间间隔（分钟）
            start_time: 开始时间
            end_time: 结束时间
            session_id: 会话ID，用于数据隔离
            
        Returns:
            时间序列数据点列表
        """
        # 如果没有指定时间范围，查询数据库中的所有数据
        # 先获取数据的时间范围
        base_log_query = self.db.query(LogEntryDB)
        if session_id:
            base_log_query = base_log_query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
        
        # 获取最早和最晚的时间戳
        earliest = base_log_query.order_by(LogEntryDB.timestamp.asc()).first()
        latest = base_log_query.order_by(LogEntryDB.timestamp.desc()).first()
        
        if not earliest or not latest:
            return []
        
        # 如果没有指定时间范围，使用数据的时间范围
        if not start_time:
            start_time = earliest.timestamp
        if not end_time:
            end_time = latest.timestamp
        
        # 查询日志条目（按时间间隔聚合）
        # 使用 SQLite 的 datetime 函数进行时间聚合
        interval_seconds = interval_minutes * 60
        
        # 构建查询：按时间间隔分组统计总流量和攻击流量
        # 注意：SQLite 的时间函数有限，这里使用 Python 进行聚合会更灵活
        
        # 先获取所有日志条目
        log_query = self.db.query(LogEntryDB).filter(
            LogEntryDB.timestamp >= start_time,
            LogEntryDB.timestamp <= end_time
        )
        
        # 会话ID过滤
        if session_id:
            # 向后兼容：也查询 session_id 为 NULL 的数据
            log_query = log_query.filter(
                (LogEntryDB.session_id == session_id) | (LogEntryDB.session_id.is_(None))
            )
        
        # 获取所有告警
        alert_query = self.db.query(AlertDB).filter(
            AlertDB.timestamp >= start_time,
            AlertDB.timestamp <= end_time
        )
        
        # 会话ID过滤（向后兼容：也查询 session_id 为 NULL 的数据）
        if session_id:
            alert_query = alert_query.filter(
                (AlertDB.session_id == session_id) | (AlertDB.session_id.is_(None))
            )
        
        # 转换为 DataFrame 进行聚合（更灵活）
        # 直接使用查询结果转换为 DataFrame（兼容 SQLAlchemy 2.0）
        logs = log_query.all()
        alerts = alert_query.all()
        
        if not logs:
            return []
        
        # 将日志条目转换为字典列表
        logs_data = [
            {
                'timestamp': log.timestamp,
                'id': log.id,
            }
            for log in logs
        ]
        
        alerts_data = [
            {
                'timestamp': alert.timestamp,
                'id': alert.id,
            }
            for alert in alerts
        ]
        
        # 创建 DataFrame
        logs_df = pd.DataFrame(logs_data)
        alerts_df = pd.DataFrame(alerts_data) if alerts_data else pd.DataFrame()
        
        # 设置时间戳为索引
        logs_df['timestamp'] = pd.to_datetime(logs_df['timestamp'])
        logs_df.set_index('timestamp', inplace=True)
        
        if not alerts_df.empty:
            alerts_df['timestamp'] = pd.to_datetime(alerts_df['timestamp'])
            alerts_df.set_index('timestamp', inplace=True)
        
        # 按时间间隔重采样
        interval_str = f"{interval_minutes}min"
        total_traffic = logs_df.resample(interval_str).size()
        
        if not alerts_df.empty:
            attack_traffic = alerts_df.resample(interval_str).size()
        else:
            attack_traffic = pd.Series(dtype=int)
        
        # 合并数据
        result = []
        for timestamp in total_traffic.index:
            result.append({
                "timestamp": timestamp.to_pydatetime(),
                "total_traffic": int(total_traffic[timestamp]),
                "attack_traffic": int(attack_traffic.get(timestamp, 0))
            })
        
        return result
