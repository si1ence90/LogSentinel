"""
威胁检测器
包含基于签名的攻击检测和基于行为的异常检测
"""
import re
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
import warnings

from .models import AttackType, Severity

logger = logging.getLogger(__name__)


class AttackDetector:
    """
    基于签名的攻击检测器
    使用正则表达式模式检测已知的攻击载荷
    """
    
    # 攻击模式字典：{攻击类型: [(正则模式, 严重程度, 描述), ...]}
    ATTACK_PATTERNS: Dict[AttackType, List[Tuple[re.Pattern, Severity, str]]] = {
        # SQL 注入攻击
        AttackType.SQL_INJECTION: [
            # UNION SELECT 注入（增强版）
            (re.compile(r'(?i)(union\s+(all\s+)?select\s+[\w\s,()*]+from)', re.IGNORECASE), Severity.CRITICAL, "UNION SELECT SQL 注入"),
            (re.compile(r'(?i)(union\s+select\s+null)', re.IGNORECASE), Severity.HIGH, "UNION SELECT 空值测试"),
            # 布尔盲注（增强版）
            (re.compile(r'(?i)(\'\s*(or|and)\s*[\'"]?\d+[\'"]?\s*=\s*[\'"]?\d+)', re.IGNORECASE), Severity.HIGH, "布尔盲注 SQL 注入"),
            (re.compile(r'(?i)(\'\s*(or|and)\s*[\'"]?1[\'"]?\s*=\s*[\'"]?1)', re.IGNORECASE), Severity.HIGH, "布尔盲注恒真条件"),
            (re.compile(r'(?i)(\'\s*(or|and)\s*[\'"]?1[\'"]?\s*=\s*[\'"]?2)', re.IGNORECASE), Severity.HIGH, "布尔盲注恒假条件"),
            # 时间盲注（增强版）
            (re.compile(r'(?i)(sleep\s*\(|waitfor\s+delay|benchmark\s*\()', re.IGNORECASE), Severity.HIGH, "时间盲注 SQL 注入"),
            (re.compile(r'(?i)(pg_sleep\s*\(|dbms_pipe\.receive_message)', re.IGNORECASE), Severity.HIGH, "数据库特定时间函数"),
            # 注释符注入（增强版）
            (re.compile(r'(?i)(--\s|/\*|\*/|#)', re.IGNORECASE), Severity.MEDIUM, "SQL 注释符注入"),
            (re.compile(r'(?i)(/\*.*?\*/)', re.IGNORECASE | re.DOTALL), Severity.MEDIUM, "SQL 多行注释"),
            # 堆叠查询（增强版）
            (re.compile(r'(?i)(;\s*(drop|delete|update|insert|alter|create|exec|execute|truncate)\s+)', re.IGNORECASE), Severity.CRITICAL, "堆叠查询 SQL 注入"),
            (re.compile(r'(?i)(;\s*(xp_cmdshell|sp_executesql|openrowset))', re.IGNORECASE), Severity.CRITICAL, "SQL Server 命令执行"),
            # 函数调用注入（增强版）
            (re.compile(r'(?i)(concat\s*\(|group_concat\s*\(|load_file\s*\()', re.IGNORECASE), Severity.HIGH, "SQL 函数注入"),
            (re.compile(r'(?i)(into\s+outfile|into\s+dumpfile)', re.IGNORECASE), Severity.CRITICAL, "SQL 文件写入"),
            (re.compile(r'(?i)(information_schema|sys\.|pg_catalog)', re.IGNORECASE), Severity.MEDIUM, "SQL 信息收集"),
            # 报错注入
            (re.compile(r'(?i)(extractvalue\s*\(|updatexml\s*\(|exp\s*\()', re.IGNORECASE), Severity.HIGH, "SQL 报错注入"),
            (re.compile(r'(?i)(floor\s*\(.*rand\s*\()', re.IGNORECASE), Severity.HIGH, "SQL 双查询注入"),
            # 宽字节注入
            (re.compile(r'(?i)(%df[\'"]|%5c%27)', re.IGNORECASE), Severity.MEDIUM, "宽字节 SQL 注入"),
            # 二次注入特征
            (re.compile(r'(?i)(\'\'\s*(or|and))', re.IGNORECASE), Severity.MEDIUM, "SQL 二次注入特征"),
        ],
        
        # XSS 跨站脚本攻击
        AttackType.XSS: [
            # <script> 标签（增强版）
            (re.compile(r'(?i)(<script[^>]*>.*?</script>)', re.IGNORECASE | re.DOTALL), Severity.HIGH, "Script 标签 XSS"),
            (re.compile(r'(?i)(<script[^>]*src\s*=)', re.IGNORECASE), Severity.HIGH, "外部脚本 XSS"),
            # 事件处理器（增强版）
            (re.compile(r'(?i)(on\w+\s*=)', re.IGNORECASE), Severity.HIGH, "事件处理器 XSS"),
            (re.compile(r'(?i)(onerror\s*=|onclick\s*=|onload\s*=|onmouseover\s*=)', re.IGNORECASE), Severity.HIGH, "常见事件处理器 XSS"),
            (re.compile(r'(?i)(onfocus\s*=|onblur\s*=|onchange\s*=)', re.IGNORECASE), Severity.MEDIUM, "表单事件处理器 XSS"),
            # JavaScript: 协议（增强版）
            (re.compile(r'(?i)(javascript\s*:)', re.IGNORECASE), Severity.MEDIUM, "JavaScript 协议 XSS"),
            (re.compile(r'(?i)(data\s*:\s*text/html)', re.IGNORECASE), Severity.MEDIUM, "Data URI XSS"),
            (re.compile(r'(?i)(vbscript\s*:)', re.IGNORECASE), Severity.MEDIUM, "VBScript 协议 XSS"),
            # HTML 标签（增强版）
            (re.compile(r'(?i)(<iframe|<img|<svg|<object|<embed)', re.IGNORECASE), Severity.MEDIUM, "HTML 标签 XSS"),
            (re.compile(r'(?i)(<iframe[^>]*src\s*=)', re.IGNORECASE), Severity.HIGH, "Iframe 注入 XSS"),
            (re.compile(r'(?i)(<img[^>]*src\s*=\s*[^>]*onerror)', re.IGNORECASE), Severity.HIGH, "Img onerror XSS"),
            (re.compile(r'(?i)(<svg[^>]*onload)', re.IGNORECASE), Severity.HIGH, "SVG onload XSS"),
            (re.compile(r'(?i)(<body[^>]*onload)', re.IGNORECASE), Severity.MEDIUM, "Body onload XSS"),
            # JavaScript 函数（增强版）
            (re.compile(r'(?i)(alert\s*\(|prompt\s*\(|confirm\s*\()', re.IGNORECASE), Severity.MEDIUM, "JavaScript 弹窗 XSS"),
            (re.compile(r'(?i)(eval\s*\(|setTimeout\s*\(|setInterval\s*\()', re.IGNORECASE), Severity.HIGH, "代码执行 XSS"),
            (re.compile(r'(?i)(Function\s*\(|new\s+Function)', re.IGNORECASE), Severity.HIGH, "Function 构造函数 XSS"),
            (re.compile(r'(?i)(document\.write\s*\(|document\.writeln\s*\()', re.IGNORECASE), Severity.HIGH, "Document.write XSS"),
            (re.compile(r'(?i)(innerHTML\s*=|outerHTML\s*=)', re.IGNORECASE), Severity.MEDIUM, "DOM 操作 XSS"),
            # DOM XSS 特征
            (re.compile(r'(?i)(location\.(href|hash|search))', re.IGNORECASE), Severity.MEDIUM, "DOM XSS 特征"),
            (re.compile(r'(?i)(window\.name|document\.referrer)', re.IGNORECASE), Severity.MEDIUM, "DOM 源 XSS"),
            # 编码绕过
            (re.compile(r'(?i)(%3Cscript|%3cscript|&#60;script)', re.IGNORECASE), Severity.MEDIUM, "URL 编码 XSS"),
            (re.compile(r'(?i)(\\x3cscript|\\u003cscript)', re.IGNORECASE), Severity.MEDIUM, "Unicode 编码 XSS"),
        ],
        
        # 远程代码执行 (RCE)
        AttackType.RCE: [
            # 系统命令执行（增强版）
            (re.compile(r'(?i)(system\s*\(|exec\s*\(|shell_exec\s*\(|passthru\s*\(|proc_open\s*\()', re.IGNORECASE), Severity.CRITICAL, "系统命令执行"),
            (re.compile(r'(?i)(popen\s*\(|proc_get_status|proc_terminate)', re.IGNORECASE), Severity.CRITICAL, "进程控制函数"),
            (re.compile(r'(?i)(pcntl_exec\s*\(|pcntl_fork)', re.IGNORECASE), Severity.CRITICAL, "进程控制扩展"),
            # 反引号命令执行（增强版）
            (re.compile(r'(`[^`]+`)', re.IGNORECASE), Severity.CRITICAL, "反引号命令执行"),
            # eval, assert（增强版）
            (re.compile(r'(?i)(eval\s*\(|assert\s*\(|preg_replace\s*\([^,]+,\s*[\'"]/e)', re.IGNORECASE), Severity.CRITICAL, "代码执行函数"),
            (re.compile(r'(?i)(create_function\s*\(|call_user_func)', re.IGNORECASE), Severity.HIGH, "动态函数调用"),
            (re.compile(r'(?i)(\$_(GET|POST|REQUEST|COOKIE)\s*\[.*?\]\s*\()', re.IGNORECASE), Severity.CRITICAL, "变量函数调用"),
            # 文件包含（增强版）
            (re.compile(r'(?i)(include\s*\(|require\s*\(|include_once\s*\(|require_once\s*\()', re.IGNORECASE), Severity.HIGH, "文件包含"),
            (re.compile(r'(?i)(file_get_contents\s*\(.*?php://)', re.IGNORECASE), Severity.HIGH, "PHP 流包装器"),
            # 反序列化（增强版）
            (re.compile(r'(?i)(unserialize\s*\(|__destruct|__wakeup)', re.IGNORECASE), Severity.HIGH, "反序列化攻击"),
            (re.compile(r'(?i)(__toString|__invoke|__call)', re.IGNORECASE), Severity.HIGH, "PHP 魔术方法"),
            (re.compile(r'(?i)(pickle\.loads|yaml\.load|marshal\.loads)', re.IGNORECASE), Severity.HIGH, "Python 反序列化"),
            (re.compile(r'(?i)(ObjectInputStream|readObject)', re.IGNORECASE), Severity.HIGH, "Java 反序列化"),
            # 模板注入
            (re.compile(r'(?i)(\{\{.*?\}\}|\{%.*?%\})', re.IGNORECASE), Severity.HIGH, "模板注入特征"),
            (re.compile(r'(?i)(smarty|twig|jinja2|freemarker)', re.IGNORECASE), Severity.MEDIUM, "模板引擎特征"),
            # 表达式注入
            (re.compile(r'(?i)(spel|ognl|mvel|el\s*\$)', re.IGNORECASE), Severity.HIGH, "表达式注入"),
        ],
        
        # 本地文件包含 (LFI) / 路径遍历
        AttackType.PATH_TRAVERSAL: [
            # 路径遍历
            (re.compile(r'(\.\./|\.\.\\|\.\.%2f|\.\.%5c)', re.IGNORECASE), Severity.HIGH, "路径遍历攻击"),
            # /etc/passwd, /etc/shadow 等敏感文件
            (re.compile(r'(?i)(/etc/(passwd|shadow|hosts)|/proc/self/environ|/windows/system32)', re.IGNORECASE), Severity.HIGH, "敏感文件访问"),
            # 绝对路径
            (re.compile(r'(?i)(file://|phar://|zip://|data://)', re.IGNORECASE), Severity.MEDIUM, "文件协议利用"),
        ],
        
        # Webshell 特征
        AttackType.WEBSHELL: [
            # 常见的 webshell 文件名
            (re.compile(r'(?i)(cmd\.(jsp|php|asp)|shell\.(jsp|php|asp)|c99|r57|wso)', re.IGNORECASE), Severity.CRITICAL, "Webshell 文件名"),
            # 可疑的 PHP 函数组合
            (re.compile(r'(?i)(\$_GET\[|\$_POST\[|\$_REQUEST\[).*?(system|exec|eval|shell_exec)', re.IGNORECASE), Severity.CRITICAL, "Webshell 代码模式"),
            # Base64 编码的可疑代码
            (re.compile(r'(?i)(base64_decode\s*\([^)]+\)|eval\s*\(\s*base64_decode)', re.IGNORECASE), Severity.HIGH, "Base64 编码 Webshell"),
            # 一句话木马特征
            (re.compile(r'(?i)(eval\s*\(\s*\$_(GET|POST|REQUEST))', re.IGNORECASE), Severity.CRITICAL, "一句话木马"),
        ],
        
        # 扫描器指纹
        AttackType.SCANNER: [
            # SQL 注入扫描器
            (re.compile(r'(?i)(sqlmap|sqlmap/[\d.]+)', re.IGNORECASE), Severity.MEDIUM, "Sqlmap 扫描器"),
            (re.compile(r'(?i)(havij|pangolin|sqlninja)', re.IGNORECASE), Severity.MEDIUM, "SQL 注入工具"),
            # 端口扫描器
            (re.compile(r'(?i)(nmap|nmap/[\d.]+)', re.IGNORECASE), Severity.MEDIUM, "Nmap 扫描器"),
            (re.compile(r'(?i)(masscan|zmap|unicornscan)', re.IGNORECASE), Severity.LOW, "端口扫描工具"),
            # Web 漏洞扫描器
            (re.compile(r'(?i)(nikto|nikto/[\d.]+)', re.IGNORECASE), Severity.MEDIUM, "Nikto 扫描器"),
            (re.compile(r'(?i)(acunetix|wvs)', re.IGNORECASE), Severity.MEDIUM, "Acunetix 扫描器"),
            (re.compile(r'(?i)(nessus|tenable)', re.IGNORECASE), Severity.MEDIUM, "Nessus 扫描器"),
            (re.compile(r'(?i)(burpsuite|burp)', re.IGNORECASE), Severity.LOW, "Burp Suite"),
            (re.compile(r'(?i)(owasp|zap|w3af)', re.IGNORECASE), Severity.LOW, "OWASP 工具"),
            (re.compile(r'(?i)(appscan|webinspect|netsparker)', re.IGNORECASE), Severity.MEDIUM, "商业扫描器"),
            # 爬虫和目录扫描器
            (re.compile(r'(?i)(dirbuster|gobuster|dirb)', re.IGNORECASE), Severity.LOW, "目录扫描工具"),
            (re.compile(r'(?i)(scanner|spider|crawler)', re.IGNORECASE), Severity.LOW, "通用扫描器标识"),
            # 自动化工具
            (re.compile(r'(?i)(python-requests|curl|wget|libwww)', re.IGNORECASE), Severity.LOW, "HTTP 客户端工具"),
            (re.compile(r'(?i)(bot|crawler|spider)', re.IGNORECASE), Severity.LOW, "爬虫标识"),
        ],
        
        # SSRF (Server-Side Request Forgery) - 归类到 RCE，因为可能导致远程代码执行
        AttackType.RCE: [
            # SSRF 协议利用
            (re.compile(r'(?i)(file://|gopher://|dict://|ldap://)', re.IGNORECASE), Severity.HIGH, "SSRF 协议利用"),
            (re.compile(r'(?i)(127\.0\.0\.1|localhost|0\.0\.0\.0)', re.IGNORECASE), Severity.MEDIUM, "SSRF 内网探测"),
            (re.compile(r'(?i)(169\.254\.169\.254|metadata)', re.IGNORECASE), Severity.HIGH, "云元数据服务 SSRF"),
            (re.compile(r'(?i)(file_get_contents\s*\(.*?http|curl_exec\s*\(.*?http)', re.IGNORECASE), Severity.MEDIUM, "PHP SSRF 特征"),
        ],
        
        # XXE (XML External Entity) - 归类到 RCE
        AttackType.RCE: [
            # XXE 实体声明
            (re.compile(r'(?i)(<!ENTITY.*?SYSTEM)', re.IGNORECASE), Severity.HIGH, "XXE 实体声明"),
            (re.compile(r'(?i)(<!DOCTYPE.*?\[.*?<!ENTITY)', re.IGNORECASE | re.DOTALL), Severity.HIGH, "XXE DOCTYPE"),
            (re.compile(r'(?i)(file://|php://|expect://|jar://)', re.IGNORECASE), Severity.CRITICAL, "XXE 协议利用"),
        ],
        
        # 文件上传漏洞 - 归类到 RCE
        AttackType.RCE: [
            # 可执行文件上传
            (re.compile(r'(?i)(\.(php|jsp|asp|aspx|sh|bat|cmd)\?|\.php\.)', re.IGNORECASE), Severity.HIGH, "可执行文件上传"),
            (re.compile(r'(?i)(multipart/form-data.*filename.*\.(php|jsp|asp|aspx|sh))', re.IGNORECASE), Severity.HIGH, "文件上传请求"),
            (re.compile(r'(?i)(Content-Type:\s*(application/x-php|text/x-php|application/x-sh))', re.IGNORECASE), Severity.MEDIUM, "危险文件类型上传"),
        ],
        
        # JWT/Token 攻击 - 归类到 RCE
        AttackType.RCE: [
            # JWT Token 特征
            (re.compile(r'(?i)(eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)', re.IGNORECASE), Severity.MEDIUM, "JWT Token"),
            (re.compile(r'(?i)(alg\s*:\s*["\']?none["\']?)', re.IGNORECASE), Severity.HIGH, "JWT None 算法"),
            (re.compile(r'(?i)(Authorization:\s*Bearer)', re.IGNORECASE), Severity.LOW, "Bearer Token"),
        ],
        
        # API 安全 - GraphQL 注入归类到 SQL_INJECTION（类似注入攻击）
        AttackType.SQL_INJECTION: [
            # GraphQL 注入和内省
            (re.compile(r'(?i)(query\s*\{|mutation\s*\{)', re.IGNORECASE), Severity.MEDIUM, "GraphQL 查询"),
            (re.compile(r'(?i)(__schema|__type|__typename)', re.IGNORECASE), Severity.MEDIUM, "GraphQL 内省"),
        ],
    }
    
    def __init__(self):
        """初始化攻击检测器"""
        pass
    
    def _scan_column(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """
        扫描指定列中的攻击模式
        
        Args:
            df: 输入 DataFrame
            column: 要扫描的列名
            
        Returns:
            包含检测结果的 DataFrame（is_attack, attack_type, severity, matched_substring）
        """
        if column not in df.columns:
            return pd.DataFrame({
                'is_attack': [False] * len(df),
                'attack_type': [None] * len(df),
                'severity': [None] * len(df),
                'matched_substring': [None] * len(df)
            })
        
        # 初始化结果列
        results = pd.DataFrame({
            'is_attack': [False] * len(df),
            'attack_type': [None] * len(df),
            'severity': [None] * len(df),
            'matched_substring': [None] * len(df)
        }, index=df.index)
        
        # 将列转换为字符串，处理 NaN
        column_data = df[column].astype(str).fillna('')
        
        # 遍历所有攻击类型和模式
        for attack_type, patterns in self.ATTACK_PATTERNS.items():
            for pattern, severity, description in patterns:
                # 处理已编译的正则表达式
                # pandas str.contains() 不能对已编译的正则表达式使用 case 参数
                # 抑制警告：正则表达式模式中的捕获组不会影响 str.contains() 的功能
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore', message='.*match groups.*', category=UserWarning)
                    
                    if isinstance(pattern, re.Pattern):
                        # 提取 pattern 字符串
                        pattern_str = pattern.pattern
                        # 检查 flags 是否包含 IGNORECASE
                        has_ignorecase = (pattern.flags & re.IGNORECASE) != 0
                        # 如果正则表达式已经包含 IGNORECASE，使用 case=False
                        # 否则使用 case=True（保持大小写敏感）
                        matches = column_data.str.contains(pattern_str, case=not has_ignorecase, na=False, regex=True)
                    else:
                        # 如果是字符串模式，直接使用（默认忽略大小写）
                        matches = column_data.str.contains(pattern, case=False, na=False, regex=True)
                
                if matches.any():
                    # 提取匹配的子串（使用 apply 和 re.search 获取第一个匹配）
                    def extract_match(text):
                        # 确保 text 是标量值，不是 Series
                        if isinstance(text, pd.Series):
                            if len(text) == 0:
                                return None
                            text = text.iloc[0]
                        
                        # 检查是否为 None 或空字符串
                        if text is None:
                            return None
                        
                        # 检查是否为 NaN
                        try:
                            if pd.isna(text):
                                return None
                        except (TypeError, ValueError):
                            # 如果 pd.isna 失败，继续处理
                            pass
                        
                        # 转换为字符串并检查是否为空
                        text_str = str(text)
                        if not text_str:
                            return None
                        
                        # 使用正则表达式搜索匹配
                        match = pattern.search(text_str)
                        return match.group(0) if match else None
                    
                    # 只对匹配的行提取匹配的子串
                    matched_rows = column_data[matches]
                    matched_substrings_dict = {}
                    
                    # 使用 iteritems() 或直接迭代，确保获取标量值
                    for idx, text_value in matched_rows.items():
                        # items() 方法保证返回 (index, value) 对，value 是标量
                        matched_substrings_dict[idx] = extract_match(text_value)
                    
                    # 创建一个与 column_data 相同索引的 Series
                    matched_substrings = pd.Series(matched_substrings_dict, index=column_data.index)
                    
                    # 更新结果（只更新尚未标记为攻击的行）
                    mask = matches & (~results['is_attack'])
                    results.loc[mask, 'is_attack'] = True
                    results.loc[mask, 'attack_type'] = attack_type.value
                    results.loc[mask, 'severity'] = severity.value
                    # 使用 loc 直接赋值，pandas 会自动对齐索引
                    results.loc[mask, 'matched_substring'] = matched_substrings.loc[mask]
        
        return results
    
    def scan(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        扫描 DataFrame 中的攻击模式
        检查 URL、User-Agent、请求体等列
        
        Args:
            df: 输入的日志 DataFrame
            
        Returns:
            包含检测结果的 DataFrame，新增列：
            - is_attack: 是否为攻击
            - attack_type: 攻击类型
            - severity: 严重程度
            - matched_substring: 匹配到的子串
        """
        if df.empty:
            return df.copy()
        
        logger.info(f"开始扫描攻击模式，共 {len(df)} 条日志")
        
        # 初始化结果列
        result_df = df.copy()
        result_df['is_attack'] = False
        result_df['attack_type'] = None
        result_df['severity'] = None
        result_df['matched_substring'] = None
        
        # 扫描各个列
        columns_to_scan = []
        if 'url' in df.columns:
            columns_to_scan.append('url')
        if 'user_agent' in df.columns:
            columns_to_scan.append('user_agent')
        if 'request_body' in df.columns:
            columns_to_scan.append('request_body')
        if 'referer' in df.columns:
            columns_to_scan.append('referer')
        
        # 合并所有列的扫描结果（取最高严重程度）
        all_results = []
        for col in columns_to_scan:
            col_results = self._scan_column(df, col)
            all_results.append(col_results)
        
        # 合并结果：如果任一列检测到攻击，则标记为攻击
        if all_results:
            combined_is_attack = pd.concat([r['is_attack'] for r in all_results], axis=1).any(axis=1)
            result_df['is_attack'] = combined_is_attack
            
            # 对于检测到攻击的行，选择最高严重程度的攻击类型
            severity_order = {Severity.CRITICAL: 4, Severity.HIGH: 3, Severity.MEDIUM: 2, Severity.LOW: 1}
            
            for idx in result_df[result_df['is_attack']].index:
                best_attack = None
                best_severity = 0
                best_substring = None
                
                for r in all_results:
                    # 使用 at[] 确保获取标量值，如果失败则使用 loc[] 并处理 Series
                    is_attack_value = False  # 默认值
                    try:
                        value = r.at[idx, 'is_attack']
                        # 确保是标量值
                        if isinstance(value, pd.Series):
                            is_attack_value = value.iloc[0] if len(value) > 0 else False
                        else:
                            is_attack_value = value
                    except (KeyError, ValueError):
                        # 如果 at[] 失败（可能因为重复索引），使用 loc[] 并处理
                        try:
                            value = r.loc[idx, 'is_attack']
                            if isinstance(value, pd.Series):
                                # 如果是 Series，取第一个值
                                is_attack_value = value.iloc[0] if len(value) > 0 else False
                            else:
                                is_attack_value = value
                        except Exception:
                            is_attack_value = False
                    
                    # 安全转换为布尔值（避免对 Series 调用 bool()）
                    if isinstance(is_attack_value, pd.Series):
                        # 如果仍然是 Series，取第一个值
                        is_attack_value = is_attack_value.iloc[0] if len(is_attack_value) > 0 else False
                    
                    # 现在确保是布尔值（再次检查是否为 Series）
                    if isinstance(is_attack_value, pd.Series):
                        # 如果仍然是 Series，取第一个值
                        is_attack_value = is_attack_value.iloc[0] if len(is_attack_value) > 0 else False
                    
                    # 转换为布尔值
                    if pd.isna(is_attack_value):
                        is_attack_value = False
                    elif isinstance(is_attack_value, bool):
                        pass  # 已经是布尔值
                    elif isinstance(is_attack_value, (int, float)):
                        is_attack_value = bool(is_attack_value)
                    elif isinstance(is_attack_value, (np.integer, np.floating)):
                        is_attack_value = bool(is_attack_value.item())
                    elif isinstance(is_attack_value, str):
                        is_attack_value = is_attack_value.lower() in ('true', '1', 'yes')
                    else:
                        # 对于其他类型，尝试安全转换
                        try:
                            if hasattr(is_attack_value, 'item'):
                                is_attack_value = bool(is_attack_value.item())
                            elif hasattr(is_attack_value, '__bool__'):
                                # 避免直接调用 bool()，使用 __bool__ 方法
                                is_attack_value = is_attack_value.__bool__()
                            else:
                                # 最后尝试：如果是 numpy 数组或类似结构
                                if hasattr(is_attack_value, 'shape') and is_attack_value.shape == ():
                                    is_attack_value = bool(is_attack_value.item())
                                else:
                                    # 如果所有方法都失败，默认为 False
                                    is_attack_value = False
                        except (ValueError, TypeError, AttributeError):
                            is_attack_value = False
                    
                    if is_attack_value:
                        # 获取其他字段，同样使用 at[] 确保标量值
                        attack_type = None
                        severity = None
                        substring = None
                        
                        try:
                            value = r.at[idx, 'attack_type']
                            attack_type = value.iloc[0] if isinstance(value, pd.Series) else value
                        except (KeyError, ValueError):
                            try:
                                value = r.loc[idx, 'attack_type']
                                attack_type = value.iloc[0] if isinstance(value, pd.Series) else value
                            except Exception:
                                attack_type = None
                        
                        try:
                            value = r.at[idx, 'severity']
                            severity = value.iloc[0] if isinstance(value, pd.Series) else value
                        except (KeyError, ValueError):
                            try:
                                value = r.loc[idx, 'severity']
                                severity = value.iloc[0] if isinstance(value, pd.Series) else value
                            except Exception:
                                severity = None
                        
                        try:
                            value = r.at[idx, 'matched_substring']
                            substring = value.iloc[0] if isinstance(value, pd.Series) else value
                        except (KeyError, ValueError):
                            try:
                                value = r.loc[idx, 'matched_substring']
                                substring = value.iloc[0] if isinstance(value, pd.Series) else value
                            except Exception:
                                substring = None
                        
                        # 安全检查 severity（确保是标量值）
                        if severity is not None and not pd.isna(severity):
                            # 确保 severity 是标量
                            if isinstance(severity, pd.Series):
                                severity = severity.iloc[0] if len(severity) > 0 else None
                            
                            if severity is not None:
                                try:
                                    # 尝试转换为 Severity 枚举
                                    severity_enum = Severity(severity) if isinstance(severity, str) else severity
                                    current_severity = severity_order.get(severity_enum, 0)
                                    if current_severity > best_severity:
                                        best_severity = current_severity
                                        best_attack = attack_type
                                        best_substring = substring
                                except (ValueError, TypeError, KeyError):
                                    # 如果转换失败，跳过这条记录
                                    pass
                
                # 确保 best_attack 是标量值
                if best_attack is not None:
                    # 确保 best_attack 不是 Series
                    if isinstance(best_attack, pd.Series):
                        best_attack = best_attack.iloc[0] if len(best_attack) > 0 else None
                    if isinstance(best_substring, pd.Series):
                        best_substring = best_substring.iloc[0] if len(best_substring) > 0 else None
                    
                    if best_attack is not None:
                        result_df.loc[idx, 'attack_type'] = best_attack
                        result_df.loc[idx, 'severity'] = list(severity_order.keys())[best_severity - 1].value
                        result_df.loc[idx, 'matched_substring'] = best_substring
        
        attack_count = result_df['is_attack'].sum()
        logger.info(f"扫描完成，检测到 {attack_count} 条攻击日志")
        
        return result_df


class AnomalyDetector:
    """
    基于行为的异常检测器
    使用统计和启发式方法检测异常行为
    """
    
    def __init__(
        self,
        scanner_404_threshold: int = 10,
        scanner_time_window_minutes: int = 5,
        high_freq_rpm_threshold: int = 60,
        high_freq_time_window_minutes: int = 1
    ):
        """
        初始化异常检测器
        
        Args:
            scanner_404_threshold: 扫描器检测的 404 阈值（时间窗口内的数量）
            scanner_time_window_minutes: 扫描器检测的时间窗口（分钟）
            high_freq_rpm_threshold: 高频请求的 RPM 阈值
            high_freq_time_window_minutes: 高频请求的时间窗口（分钟）
        """
        self.scanner_404_threshold = scanner_404_threshold
        self.scanner_time_window_minutes = scanner_time_window_minutes
        self.high_freq_rpm_threshold = high_freq_rpm_threshold
        self.high_freq_time_window_minutes = high_freq_time_window_minutes
        
        # 敏感路径模式
        self.sensitive_paths = [
            r'(?i)/admin',
            r'(?i)/config',
            r'(?i)/\.env',
            r'(?i)/\.git',
            r'(?i)/\.svn',
            r'(?i)/wp-admin',
            r'(?i)/wp-config',
            r'(?i)/phpmyadmin',
            r'(?i)/\.htaccess',
            r'(?i)/\.htpasswd',
            r'(?i)/backup',
            r'(?i)/database',
            r'(?i)/sql',
            r'(?i)/\.ssh',
            r'(?i)/\.aws',
            r'(?i)/api/keys',
            r'(?i)/api/token',
        ]
        self.sensitive_path_pattern = re.compile('|'.join(self.sensitive_paths))
    
    def detect_scanners(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        检测扫描器行为：短时间内产生大量 404 错误的 IP
        
        Args:
            df: 输入的日志 DataFrame，必须包含 ip_address 和 status_code 列
            
        Returns:
            包含扫描器检测结果的 DataFrame，新增列：
            - is_scanner: 是否为扫描器
            - scanner_404_count: 时间窗口内的 404 数量
        """
        if df.empty or 'ip_address' not in df.columns or 'status_code' not in df.columns:
            return df.copy()
        
        logger.info("开始检测扫描器行为")
        
        result_df = df.copy()
        result_df['is_scanner'] = False
        result_df['scanner_404_count'] = 0
        
        # 按 IP 分组
        for ip, ip_group in df.groupby('ip_address'):
            # 按时间排序
            ip_group = ip_group.sort_index()
            
            # 使用滑动窗口检测
            window_size = pd.Timedelta(minutes=self.scanner_time_window_minutes)
            
            for idx in ip_group.index:
                # 计算时间窗口
                window_start = idx - window_size
                window_end = idx
                
                # 获取窗口内的日志
                window_logs = ip_group.loc[(ip_group.index >= window_start) & (ip_group.index <= window_end)]
                
                # 统计 404 数量
                count_404 = (window_logs['status_code'] == 404).sum()
                
                if count_404 >= self.scanner_404_threshold:
                    result_df.loc[idx, 'is_scanner'] = True
                    result_df.loc[idx, 'scanner_404_count'] = count_404
        
        scanner_count = result_df['is_scanner'].sum()
        logger.info(f"扫描器检测完成，检测到 {scanner_count} 条扫描器行为")
        
        return result_df
    
    def detect_high_freq(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        检测高频请求：RPM (Requests Per Minute) 超过阈值的 IP
        
        Args:
            df: 输入的日志 DataFrame，必须包含 ip_address 列
            
        Returns:
            包含高频请求检测结果的 DataFrame，新增列：
            - is_high_freq: 是否为高频请求
            - rpm: 每分钟请求数
        """
        if df.empty or 'ip_address' not in df.columns:
            return df.copy()
        
        logger.info("开始检测高频请求")
        
        result_df = df.copy()
        result_df['is_high_freq'] = False
        result_df['rpm'] = 0.0
        
        # 按 IP 分组
        for ip, ip_group in df.groupby('ip_address'):
            # 按时间排序
            ip_group = ip_group.sort_index()
            
            # 使用滑动窗口检测
            window_size = pd.Timedelta(minutes=self.high_freq_time_window_minutes)
            
            for idx in ip_group.index:
                # 计算时间窗口
                window_start = idx - window_size
                window_end = idx
                
                # 获取窗口内的日志
                window_logs = ip_group.loc[(ip_group.index >= window_start) & (ip_group.index <= window_end)]
                
                # 计算 RPM
                if len(window_logs) > 0:
                    time_span_minutes = (window_end - window_start).total_seconds() / 60.0
                    if time_span_minutes > 0:
                        rpm = len(window_logs) / time_span_minutes
                        result_df.loc[idx, 'rpm'] = rpm
                        
                        if rpm >= self.high_freq_rpm_threshold:
                            result_df.loc[idx, 'is_high_freq'] = True
        
        high_freq_count = result_df['is_high_freq'].sum()
        logger.info(f"高频请求检测完成，检测到 {high_freq_count} 条高频请求")
        
        return result_df
    
    def detect_sensitive_access(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        检测敏感路径访问：访问 /admin, /config, .env 等敏感路径
        
        Args:
            df: 输入的日志 DataFrame，必须包含 url 列
            
        Returns:
            包含敏感路径访问检测结果的 DataFrame，新增列：
            - is_sensitive_access: 是否为敏感路径访问
            - sensitive_path: 匹配到的敏感路径
        """
        if df.empty or 'url' not in df.columns:
            return df.copy()
        
        logger.info("开始检测敏感路径访问")
        
        result_df = df.copy()
        result_df['is_sensitive_access'] = False
        result_df['sensitive_path'] = None
        
        # 检查 URL 列
        url_column = df['url'].astype(str).fillna('')
        
        # 处理已编译的正则表达式
        # pandas str.contains() 不能对已编译的正则表达式使用 case 参数
        # 注意：所有敏感路径模式都使用了 (?i) 标志，所以应该忽略大小写
        if isinstance(self.sensitive_path_pattern, re.Pattern):
            # 提取 pattern 字符串
            pattern_str = self.sensitive_path_pattern.pattern
            # 检查 flags 是否包含 IGNORECASE，或者模式本身包含 (?i)
            has_ignorecase = (self.sensitive_path_pattern.flags & re.IGNORECASE) != 0 or '(?i)' in pattern_str
            # 如果正则表达式已经包含 IGNORECASE 或 (?i)，使用 case=False
            # 否则使用 case=True（保持大小写敏感）
            matches = url_column.str.contains(pattern_str, case=not has_ignorecase, na=False, regex=True)
        else:
            # 如果是字符串模式，直接使用（默认忽略大小写）
            matches = url_column.str.contains(self.sensitive_path_pattern, case=False, na=False, regex=True)
        
        if matches.any():
            # 提取匹配的敏感路径
            matched_paths = url_column[matches].str.extract(
                f'({"|".join(self.sensitive_paths)})',
                expand=False
            )
            
            result_df.loc[matches, 'is_sensitive_access'] = True
            result_df.loc[matches, 'sensitive_path'] = matched_paths[matches]
        
        sensitive_count = result_df['is_sensitive_access'].sum()
        logger.info(f"敏感路径访问检测完成，检测到 {sensitive_count} 条敏感路径访问")
        
        return result_df
    
    def detect_data_exfiltration(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        检测数据泄露：响应体大小显著大于平均值的异常行为
        
        Args:
            df: 输入的日志 DataFrame，必须包含 response_size, url 列
            
        Returns:
            包含数据泄露检测结果的 DataFrame，新增列：
            - is_data_exfiltration: 是否为数据泄露
            - exfiltration_ratio: 响应大小与平均值的比率
        """
        if df.empty or 'response_size' not in df.columns or 'url' not in df.columns:
            return df.copy()
        
        logger.info("开始检测数据泄露")
        
        result_df = df.copy()
        result_df['is_data_exfiltration'] = False
        result_df['exfiltration_ratio'] = 1.0
        
        # 按 URL 分组计算平均响应大小
        url_avg_size = df.groupby('url')['response_size'].mean()
        
        # 检测异常大的响应
        threshold_ratio = 5.0  # 超过平均值 5 倍认为是异常
        
        for idx, row in df.iterrows():
            url = row['url']
            response_size = row['response_size']
            
            if url in url_avg_size.index and response_size > 0:
                avg_size = url_avg_size[url]
                if avg_size > 0:
                    ratio = response_size / avg_size
                    result_df.loc[idx, 'exfiltration_ratio'] = ratio
                    
                    if ratio >= threshold_ratio and response_size > 1024 * 100:  # 至少 100KB
                        result_df.loc[idx, 'is_data_exfiltration'] = True
        
        exfiltration_count = result_df['is_data_exfiltration'].sum()
        logger.info(f"数据泄露检测完成，检测到 {exfiltration_count} 条异常响应")
        
        return result_df
    
    def detect_rare_ip(self, df: pd.DataFrame, known_ips: Optional[set] = None) -> pd.DataFrame:
        """
        检测罕见 IP：访问敏感路径的从未见过的 IP
        
        Args:
            df: 输入的日志 DataFrame，必须包含 ip_address, url 列
            known_ips: 已知的 IP 集合（可选）
            
        Returns:
            包含罕见 IP 检测结果的 DataFrame，新增列：
            - is_rare_ip: 是否为罕见 IP
        """
        if df.empty or 'ip_address' not in df.columns or 'url' not in df.columns:
            return df.copy()
        
        logger.info("开始检测罕见 IP")
        
        result_df = df.copy()
        result_df['is_rare_ip'] = False
        
        # 如果没有提供已知 IP 集合，从历史数据中提取
        if known_ips is None:
            # 假设所有 IP 都是已知的（实际应用中应该从历史数据加载）
            known_ips = set(df['ip_address'].unique())
        
        # 敏感路径模式
        sensitive_patterns = [
            r'(?i)/admin',
            r'(?i)/api',
            r'(?i)/config',
            r'(?i)/\.env',
            r'(?i)/backup',
        ]
        sensitive_pattern = re.compile('|'.join(sensitive_patterns))
        
        url_column = df['url'].astype(str).fillna('')
        sensitive_access = url_column.str.contains(sensitive_pattern, case=False, na=False, regex=True)
        
        # 检测访问敏感路径的罕见 IP
        for idx in df[sensitive_access].index:
            ip = df.loc[idx, 'ip_address']
            if ip not in known_ips:
                result_df.loc[idx, 'is_rare_ip'] = True
        
        rare_ip_count = result_df['is_rare_ip'].sum()
        logger.info(f"罕见 IP 检测完成，检测到 {rare_ip_count} 条罕见 IP 访问")
        
        return result_df
    
    def detect_brute_force(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        检测暴力破解：高频 POST 请求到登录/管理端点 + 高失败率 (401/403)
        
        Args:
            df: 输入的日志 DataFrame，必须包含 ip_address, method, status_code, url 列
            
        Returns:
            包含暴力破解检测结果的 DataFrame，新增列：
            - is_brute_force: 是否为暴力破解
            - brute_force_failure_rate: 失败率
        """
        if df.empty or not all(col in df.columns for col in ['ip_address', 'method', 'status_code', 'url']):
            return df.copy()
        
        logger.info("开始检测暴力破解")
        
        result_df = df.copy()
        result_df['is_brute_force'] = False
        result_df['brute_force_failure_rate'] = 0.0
        
        # 登录/管理端点模式
        login_patterns = [
            r'(?i)/login',
            r'(?i)/admin',
            r'(?i)/auth',
            r'(?i)/signin',
            r'(?i)/wp-login',
        ]
        login_pattern = re.compile('|'.join(login_patterns))
        
        # 筛选 POST 请求到登录端点
        # 处理已编译的正则表达式
        url_column = df['url'].astype(str)
        if isinstance(login_pattern, re.Pattern):
            # 提取 pattern 字符串
            pattern_str = login_pattern.pattern
            # 检查 flags 是否包含 IGNORECASE，或者模式本身包含 (?i)
            has_ignorecase = (login_pattern.flags & re.IGNORECASE) != 0 or '(?i)' in pattern_str
            # 如果正则表达式已经包含 IGNORECASE 或 (?i)，使用 case=False
            login_url_match = url_column.str.contains(pattern_str, case=not has_ignorecase, na=False, regex=True)
        else:
            # 如果是字符串模式，直接使用（默认忽略大小写）
            login_url_match = url_column.str.contains(login_pattern, case=False, na=False, regex=True)
        
        login_requests = df[
            (df['method'].str.upper() == 'POST') &
            login_url_match
        ]
        
        if login_requests.empty:
            return result_df
        
        # 按 IP 分组分析
        window_size = pd.Timedelta(minutes=5)  # 5 分钟窗口
        
        for ip, ip_group in login_requests.groupby('ip_address'):
            ip_group = ip_group.sort_index()
            
            for idx in ip_group.index:
                window_start = idx - window_size
                window_end = idx
                
                window_logs = ip_group.loc[(ip_group.index >= window_start) & (ip_group.index <= window_end)]
                
                if len(window_logs) >= 5:  # 至少 5 次请求
                    # 计算失败率（401, 403）
                    failures = window_logs['status_code'].isin([401, 403]).sum()
                    failure_rate = failures / len(window_logs)
                    
                    result_df.loc[idx, 'brute_force_failure_rate'] = failure_rate
                    
                    if failure_rate >= 0.5:  # 失败率 >= 50%
                        result_df.loc[idx, 'is_brute_force'] = True
        
        brute_force_count = result_df['is_brute_force'].sum()
        logger.info(f"暴力破解检测完成，检测到 {brute_force_count} 条暴力破解行为")
        
        return result_df

