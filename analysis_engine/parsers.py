"""
日志解析器
支持解析 Nginx/Apache 的 Common 和 Combined 日志格式
支持流式处理大文件
"""
import re
import pandas as pd
from datetime import datetime
from typing import Optional, Union, List, Iterator, Callable
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class LogParser:
    """
    日志解析器类
    支持 Nginx/Apache Common 和 Combined 格式
    支持流式处理大文件
    """
    
    # Common Log Format: IP - - [timestamp] "METHOD URL PROTOCOL" STATUS SIZE
    COMMON_PATTERN = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) ([^"]*)" (\d+) (\S+)$'
    )
    
    # Combined Log Format: IP - - [timestamp] "METHOD URL PROTOCOL" STATUS SIZE "REFERER" "USER-AGENT" [可选字段]
    # 支持标准格式和带额外字段的变体（如末尾的 "-" 或其他字段）
    COMBINED_PATTERN = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) ([^"]*)" (\d+) (\S+) "([^"]*)" "([^"]*)"(?:\s+(.+))?$'
    )
    
    # 常见的时间戳格式
    TIMESTAMP_FORMATS = [
        '%d/%b/%Y:%H:%M:%S %z',  # 25/Dec/2023:10:30:45 +0800
        '%d/%b/%Y:%H:%M:%S',     # 25/Dec/2023:10:30:45 (无时区)
        '%Y-%m-%d %H:%M:%S',     # 2023-12-25 10:30:45
        '%Y-%m-%dT%H:%M:%S%z',   # ISO 8601
        '%Y-%m-%dT%H:%M:%S',     # ISO 8601 (无时区)
    ]
    
    def __init__(self, log_format: str = "combined"):
        """
        初始化日志解析器
        
        Args:
            log_format: 日志格式，支持 "common" 或 "combined"
        """
        self.log_format = log_format.lower()
        if self.log_format not in ["common", "combined"]:
            raise ValueError(f"不支持的日志格式: {log_format}。支持: 'common', 'combined'")
    
    def parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """
        解析时间戳字符串
        
        Args:
            timestamp_str: 时间戳字符串
            
        Returns:
            datetime 对象，如果解析失败返回 None
        """
        timestamp_str = timestamp_str.strip()
        
        # 尝试各种时间格式
        for fmt in self.TIMESTAMP_FORMATS:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue
        
        # 如果都失败，尝试使用 pandas 的解析
        try:
            return pd.to_datetime(timestamp_str)
        except Exception as e:
            logger.warning(f"无法解析时间戳: {timestamp_str}, 错误: {e}")
            return None
    
    def parse_size(self, size_str: str) -> Optional[int]:
        """
        解析响应大小字符串（可能包含 "-" 表示无响应体）
        
        Args:
            size_str: 大小字符串
            
        Returns:
            整数大小（字节），如果为 "-" 则返回 None
        """
        if size_str == "-" or not size_str:
            return None
        try:
            return int(size_str)
        except ValueError:
            return None
    
    def parse_line(self, line: str) -> Optional[dict]:
        """
        解析单行日志
        
        Args:
            line: 日志行字符串
            
        Returns:
            解析后的字典，如果解析失败返回 None
        """
        line = line.strip()
        if not line:
            return None
        
        match = None
        if self.log_format == "combined":
            match = self.COMBINED_PATTERN.match(line)
        else:
            match = self.COMMON_PATTERN.match(line)
        
        if not match:
            logger.debug(f"无法匹配日志行: {line[:100]}...")
            return None
        
        try:
            if self.log_format == "combined":
                groups = match.groups()
                ip, timestamp_str, method, url, status, size_str, referer, user_agent = groups[:8]
                # 忽略额外的字段（如末尾的 "-" 或其他内容）
            else:
                ip, timestamp_str, method, url, status, size_str = match.groups()
                referer = None
                user_agent = None
            
            # 解析时间戳
            timestamp = self.parse_timestamp(timestamp_str)
            if timestamp is None:
                return None
            
            # 解析状态码
            try:
                status_code = int(status)
            except ValueError:
                return None
            
            # 解析响应大小
            response_size = self.parse_size(size_str)
            
            # 处理 URL（可能包含协议版本）
            url_parts = url.split()
            if len(url_parts) > 1:
                url = url_parts[0]  # 只取 URL 部分，忽略协议版本
            
            return {
                "timestamp": timestamp,
                "ip_address": ip,
                "method": method,
                "url": url,
                "status_code": status_code,
                "response_size": response_size,
                "referer": referer if referer != "-" else None,
                "user_agent": user_agent if user_agent != "-" else None,
                "raw_log": line
            }
        except Exception as e:
            logger.warning(f"解析日志行时出错: {e}, 行: {line[:100]}...")
            return None
    
    def parse_file_streaming(
        self, 
        file_path: Union[str, Path], 
        chunk_size: int = 10000,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Iterator[pd.DataFrame]:
        """
        流式解析日志文件（分批返回 DataFrame）
        
        Args:
            file_path: 日志文件路径
            chunk_size: 每批处理的日志行数
            progress_callback: 进度回调函数 (processed_lines, total_lines)
            
        Yields:
            包含解析后日志的 DataFrame（以 timestamp 为索引）
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"日志文件不存在: {file_path}")
        
        logger.info(f"开始流式解析日志文件: {file_path}")
        
        parsed_logs = []
        line_num = 0
        chunk_count = 0
        
        # 先统计总行数（用于进度显示）
        total_lines = 0
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                total_lines = sum(1 for _ in f)
        except Exception as e:
            logger.warning(f"无法统计总行数: {e}，将使用估算值")
            # 如果无法统计，使用文件大小估算（假设平均每行200字节）
            total_lines = int(file_path.stat().st_size / 200) if file_path.exists() else 0
        
        logger.info(f"文件总行数（估算）: {total_lines}")
        
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line_num += 1
                parsed = self.parse_line(line)
                if parsed:
                    parsed_logs.append(parsed)
                
                # 当达到批次大小时，生成 DataFrame
                if len(parsed_logs) >= chunk_size:
                    chunk_count += 1
                    df = pd.DataFrame(parsed_logs)
                    df.set_index('timestamp', inplace=True)
                    df.sort_index(inplace=True)
                    
                    logger.debug(f"生成批次 {chunk_count}: {len(df)} 条日志")
                    
                    # 调用进度回调
                    if progress_callback:
                        progress_callback(line_num, total_lines)
                    
                    yield df
                    
                    # 清空列表以释放内存
                    parsed_logs = []
                    del df
        
        # 处理剩余的日志
        if parsed_logs:
            chunk_count += 1
            df = pd.DataFrame(parsed_logs)
            df.set_index('timestamp', inplace=True)
            df.sort_index(inplace=True)
            
            logger.debug(f"生成最后批次 {chunk_count}: {len(df)} 条日志")
            
            if progress_callback:
                progress_callback(line_num, total_lines)
            
            yield df
        
        logger.info(f"流式解析完成: 共处理 {line_num} 行，生成 {chunk_count} 个批次")
    
    def parse_file(self, file_path: Union[str, Path]) -> pd.DataFrame:
        """
        解析日志文件（兼容旧接口，小文件使用）
        
        Args:
            file_path: 日志文件路径
            
        Returns:
            包含解析后日志的 DataFrame，以 timestamp 为索引
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"日志文件不存在: {file_path}")
        
        logger.info(f"开始解析日志文件: {file_path}")
        
        # 对于小文件（< 50MB），使用原有方法
        file_size = file_path.stat().st_size
        if file_size < 50 * 1024 * 1024:  # 50MB
            return self._parse_file_small(file_path)
        
        # 对于大文件，使用流式处理并合并
        logger.info(f"文件较大 ({file_size / 1024 / 1024:.2f} MB)，使用流式处理")
        chunks = []
        for df_chunk in self.parse_file_streaming(file_path, chunk_size=50000):
            chunks.append(df_chunk)
        
        if not chunks:
            return pd.DataFrame()
        
        # 合并所有批次
        df = pd.concat(chunks, ignore_index=False)
        df.sort_index(inplace=True)
        
        logger.info(f"解析完成: 共 {len(df)} 条日志，时间范围: {df.index.min()} 到 {df.index.max()}")
        
        return df
    
    def _parse_file_small(self, file_path: Path) -> pd.DataFrame:
        """小文件的解析方法（原有逻辑）"""
        parsed_logs = []
        failed_lines = []
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line_num, line in enumerate(f, 1):
                parsed = self.parse_line(line)
                if parsed:
                    parsed_logs.append(parsed)
                else:
                    # 记录前10个失败的行用于诊断
                    if len(failed_lines) < 10:
                        failed_lines.append((line_num, line.strip()[:200]))
                if line_num % 10000 == 0:
                    logger.debug(f"已处理 {line_num} 行，成功解析 {len(parsed_logs)} 条")
        
        if not parsed_logs:
            logger.warning("未解析到任何日志条目")
            if failed_lines:
                logger.warning("前几个无法解析的行示例:")
                for line_num, line_content in failed_lines[:5]:
                    logger.warning(f"  行 {line_num}: {line_content}")
            return pd.DataFrame()
        
        # 创建 DataFrame
        df = pd.DataFrame(parsed_logs)
        
        # 设置时间戳为索引并排序
        df.set_index('timestamp', inplace=True)
        df.sort_index(inplace=True)
        
        logger.info(f"解析完成: 共 {len(df)} 条日志，时间范围: {df.index.min()} 到 {df.index.max()}")
        
        return df
    
    def parse_lines(self, lines: List[str]) -> pd.DataFrame:
        """
        解析日志行列表
        
        Args:
            lines: 日志行字符串列表
            
        Returns:
            包含解析后日志的 DataFrame，以 timestamp 为索引
        """
        parsed_logs = []
        for line in lines:
            parsed = self.parse_line(line)
            if parsed:
                parsed_logs.append(parsed)
        
        if not parsed_logs:
            return pd.DataFrame()
        
        df = pd.DataFrame(parsed_logs)
        df.set_index('timestamp', inplace=True)
        df.sort_index(inplace=True)
        
        return df
    
    def parse_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        如果 DataFrame 已经是解析后的格式，进行标准化处理
        
        Args:
            df: 输入的 DataFrame
            
        Returns:
            标准化后的 DataFrame
        """
        # 确保 timestamp 是索引
        if 'timestamp' in df.columns:
            df.set_index('timestamp', inplace=True)
        
        # 确保索引是 datetime 类型
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        
        # 排序
        df.sort_index(inplace=True)
        
        return df
