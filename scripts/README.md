# 工具脚本

此目录包含用于诊断和检查 LogSentinel 系统的工具脚本。

## 脚本列表

### check_port.py
检查指定端口是否被占用。

**使用方法：**
```bash
# 检查默认端口 8000
python scripts/check_port.py

# 检查指定端口
python scripts/check_port.py 8001
```

### check_analysis.py
检查分析任务状态和数据库数据。

**使用方法：**
```bash
python scripts/check_analysis.py
```

**功能：**
- 检查系统状态
- 显示分析任务列表
- 显示告警统计
- 显示日志统计

**前置要求：**
- 后端服务必须运行在 `http://localhost:8000`
- 需要安装 `requests` 库：`pip install requests`

### check_db_data.py
直接检查 SQLite 数据库中的数据。

**使用方法：**
```bash
python scripts/check_db_data.py
```

**功能：**
- 显示数据库文件信息
- 统计各表的数据量
- 显示告警分布
- 显示日志统计

**前置要求：**
- 数据库文件必须位于 `data/logsentinel.db`

