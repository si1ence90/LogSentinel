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
    
    # 更宽松的Common格式（支持引号内包含未转义引号的情况）
    # 使用非贪婪匹配和更灵活的URL匹配
    COMMON_PATTERN_LOOSE = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+)\s+(.*?)\s+HTTP/[^"]*" (\d+) (\S+)$'
    )
    
    # 更宽松的Combined格式
    COMBINED_PATTERN_LOOSE = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+)\s+(.*?)\s+HTTP/[^"]*" (\d+) (\S+) "([^"]*)" "([^"]*)"(?:\s+(.+))?$'
    )
    
    # 最宽松的格式（用于处理引号内包含引号等异常情况）
    # 使用更智能的方法：匹配到下一个空格+数字（状态码）为止
    COMMON_PATTERN_FALLBACK = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+)\s+(.*?)(?:\s+HTTP/[^\s"]*)?".*?\s+(\d+)\s+(\S+)$'
    )
    
    COMBINED_PATTERN_FALLBACK = re.compile(
        r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+)\s+(.*?)(?:\s+HTTP/[^\s"]*)?".*?\s+(\d+)\s+(\S+)\s+"([^"]*)"\s+"([^"]*)"(?:\s+(.+))?$'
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
    
    def _parse_manual_fallback(self, line: str) -> Optional[dict]:
        """
        手动解析fallback方法，用于处理引号内包含未转义引号等极端情况
        使用字符串操作而非正则表达式
        """
        try:
            # 查找IP地址（第一个字段）
            parts = line.split(None, 3)
            if len(parts) < 4:
                return None
            
            ip = parts[0]
            
            # 查找时间戳 [timestamp]
            timestamp_start = line.find('[')
            timestamp_end = line.find(']', timestamp_start)
            if timestamp_start == -1 or timestamp_end == -1:
                return None
            timestamp_str = line[timestamp_start + 1:timestamp_end]
            
            # 查找请求部分 "METHOD URL ..."
            request_start = line.find('"', timestamp_end)
            if request_start == -1:
                return None
            
            # 查找请求的结束（下一个引号或状态码前的空格）
            # 先尝试找到状态码（数字）
            status_match = re.search(r'\s+(\d{3})\s+', line[request_start:])
            if not status_match:
                return None
            
            # 提取请求字符串（从第一个引号到状态码前）
            request_end_pos = request_start + status_match.start()
            request_str = line[request_start + 1:request_end_pos].strip()
            
            # 解析请求字符串：METHOD URL [HTTP/version]
            request_parts = request_str.split(None, 1)
            if len(request_parts) < 1:
                return None
            method = request_parts[0]
            url = request_parts[1] if len(request_parts) > 1 else ""
            
            # 移除URL末尾的HTTP版本
            url = re.sub(r'\s+HTTP/[\d.]+$', '', url).strip()
            
            # 提取状态码和大小
            status_match_full = re.search(r'\s+(\d{3})\s+(\S+)', line[request_end_pos:])
            if not status_match_full:
                return None
            status = status_match_full.group(1)
            size_str = status_match_full.group(2)
            
            # 尝试提取Referer和User-Agent（如果存在）
            remaining = line[request_end_pos + status_match_full.end():].strip()
            referer = None
            user_agent = None
            
            # 查找Referer
            referer_match = re.match(r'"([^"]*)"', remaining)
            if referer_match:
                referer = referer_match.group(1) if referer_match.group(1) != "-" else None
                remaining = remaining[referer_match.end():].strip()
                
                # 查找User-Agent
                user_agent_match = re.match(r'"([^"]*)"', remaining)
                if user_agent_match:
                    user_agent = user_agent_match.group(1) if user_agent_match.group(1) != "-" else None
            
            # 解析时间戳
            timestamp = self.parse_timestamp(timestamp_str)
            if timestamp is None:
                return None
            
            # 解析状态码和大小
            try:
                status_code = int(status)
            except ValueError:
                return None
            
            response_size = self.parse_size(size_str)
            
            return {
                "timestamp": timestamp,
                "ip_address": ip,
                "method": method,
                "url": url,
                "status_code": status_code,
                "response_size": response_size,
                "referer": referer,
                "user_agent": user_agent,
                "raw_log": line
            }
        except Exception as e:
            logger.debug(f"手动解析失败: {e}, 行: {line[:100]}...")
            return None
    
    def parse_line(self, line: str) -> Optional[dict]:
        """
        解析单行日志
        支持多种日志格式，从严格到宽松依次尝试
        
        Args:
            line: 日志行字符串
            
        Returns:
            解析后的字典，如果解析失败返回 None
        """
        line = line.strip()
        if not line:
            return None
        
        # 尝试多种解析模式（从严格到宽松）
        match = None
        is_combined = False
        
        # 首先尝试标准格式
        if self.log_format == "combined":
            match = self.COMBINED_PATTERN.match(line)
            is_combined = True
            if not match:
                # 尝试宽松的Combined格式
                match = self.COMBINED_PATTERN_LOOSE.match(line)
                if not match:
                    # 尝试最宽松的Fallback格式
                    match = self.COMBINED_PATTERN_FALLBACK.match(line)
        else:
            match = self.COMMON_PATTERN.match(line)
            if not match:
                # 尝试宽松的Common格式
                match = self.COMMON_PATTERN_LOOSE.match(line)
                if not match:
                    # 尝试最宽松的Fallback格式
                    match = self.COMMON_PATTERN_FALLBACK.match(line)
        
        # 如果标准格式都失败，尝试自动检测格式
        if not match:
            # 尝试Combined格式（可能包含Referer和User-Agent）
            match = self.COMBINED_PATTERN.match(line)
            if match:
                is_combined = True
            else:
                match = self.COMBINED_PATTERN_LOOSE.match(line)
                if match:
                    is_combined = True
                else:
                    match = self.COMBINED_PATTERN_FALLBACK.match(line)
                    if match:
                        is_combined = True
                    else:
                        # 最后尝试Common格式
                        match = self.COMMON_PATTERN.match(line)
                        if not match:
                            match = self.COMMON_PATTERN_LOOSE.match(line)
                        if not match:
                            match = self.COMMON_PATTERN_FALLBACK.match(line)
        
        # 如果所有正则都失败，尝试手动解析
        if not match:
            return self._parse_manual_fallback(line)
        
        try:
            groups = match.groups()
            
            if is_combined or (len(groups) >= 8):
                # Combined格式：IP, timestamp, method, url, status, size, referer, user_agent, [extra]
                if len(groups) >= 8:
                    ip, timestamp_str, method, url, status, size_str, referer, user_agent = groups[:8]
                else:
                    # Fallback格式可能组数不同
                    ip = groups[0] if len(groups) > 0 else ""
                    timestamp_str = groups[1] if len(groups) > 1 else ""
                    method = groups[2] if len(groups) > 2 else ""
                    url = groups[3] if len(groups) > 3 else ""
                    status = groups[4] if len(groups) > 4 else "0"
                    size_str = groups[5] if len(groups) > 5 else "-"
                    referer = groups[6] if len(groups) > 6 else "-"
                    user_agent = groups[7] if len(groups) > 7 else "-"
            else:
                # Common格式：IP, timestamp, method, url, status, size
                ip, timestamp_str, method, url, status, size_str = groups[:6]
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
            
            # 处理 URL（清理可能包含的协议版本和其他内容）
            # 移除URL末尾可能存在的 "HTTP/1.1" 等
            url = url.strip()
            # 如果URL包含空格，只取第一部分（URL部分）
            url_parts = url.split()
            if len(url_parts) > 1:
                # 检查最后一部分是否是HTTP版本
                if url_parts[-1].startswith('HTTP/'):
                    url = ' '.join(url_parts[:-1])
                else:
                    url = url_parts[0]
            
            # 清理URL中的多余引号（如果存在）
            url = url.strip('"')
            
            return {
                "timestamp": timestamp,
                "ip_address": ip,
                "method": method,
                "url": url,
                "status_code": status_code,
                "response_size": response_size,
                "referer": referer if referer and referer != "-" else None,
                "user_agent": user_agent if user_agent and user_agent != "-" else None,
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
