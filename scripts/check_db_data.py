"""
诊断脚本：检查数据库中的数据
"""
import sqlite3
from pathlib import Path
from collections import Counter

DATABASE_DIR = Path(__file__).parent.parent / "data"
DATABASE_PATH = DATABASE_DIR / "logsentinel.db"

def check_database():
    """检查数据库中的数据"""
    if not DATABASE_PATH.exists():
        print(f"错误: 数据库文件不存在: {DATABASE_PATH}")
        return
    
    print(f"数据库文件: {DATABASE_PATH}")
    print(f"文件大小: {DATABASE_PATH.stat().st_size / 1024 / 1024:.2f} MB\n")
    
    conn = sqlite3.connect(str(DATABASE_PATH))
    cursor = conn.cursor()
    
    try:
        # 检查表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        print(f"数据库表: {', '.join(tables)}\n")
        
        # 检查 log_entries 表
        if 'log_entries' in tables:
            cursor.execute("SELECT COUNT(*) FROM log_entries")
            total_logs = cursor.fetchone()[0]
            print(f"日志条目总数: {total_logs}")
            
            # 检查 session_id 分布
            cursor.execute("SELECT session_id, COUNT(*) FROM log_entries GROUP BY session_id")
            session_logs = cursor.fetchall()
            print(f"按 session_id 分布的日志:")
            for session_id, count in session_logs:
                session_display = session_id if session_id else "NULL"
                print(f"   - {session_display}: {count} 条")
            print()
        
        # 检查 alerts 表
        if 'alerts' in tables:
            cursor.execute("SELECT COUNT(*) FROM alerts")
            total_alerts = cursor.fetchone()[0]
            print(f"告警总数: {total_alerts}")
            
            # 检查 session_id 分布
            cursor.execute("SELECT session_id, COUNT(*) FROM alerts GROUP BY session_id")
            session_alerts = cursor.fetchall()
            print(f"按 session_id 分布的告警:")
            for session_id, count in session_alerts:
                session_display = session_id if session_id else "NULL"
                print(f"   - {session_display}: {count} 条")
            print()
        
        # 检查 analysis_jobs 表
        if 'analysis_jobs' in tables:
            cursor.execute("SELECT COUNT(*) FROM analysis_jobs")
            total_jobs = cursor.fetchone()[0]
            print(f"分析任务总数: {total_jobs}")
            
            # 检查最近的几个任务
            cursor.execute("""
                SELECT id, filename, status, session_id, created_at 
                FROM analysis_jobs 
                ORDER BY created_at DESC 
                LIMIT 5
            """)
            recent_jobs = cursor.fetchall()
            print(f"最近的 5 个任务:")
            for job_id, filename, status, session_id, created_at in recent_jobs:
                session_display = session_id if session_id else "NULL"
                print(f"   - ID: {job_id}, 文件: {filename}, 状态: {status}, session_id: {session_display}, 创建时间: {created_at}")
            print()
        
        # 检查是否有 session_id 为 NULL 的数据
        if 'log_entries' in tables:
            cursor.execute("SELECT COUNT(*) FROM log_entries WHERE session_id IS NULL")
            null_logs = cursor.fetchone()[0]
            if null_logs > 0:
                print(f"警告: 有 {null_logs} 条日志的 session_id 为 NULL")
        
        if 'alerts' in tables:
            cursor.execute("SELECT COUNT(*) FROM alerts WHERE session_id IS NULL")
            null_alerts = cursor.fetchone()[0]
            if null_alerts > 0:
                print(f"警告: 有 {null_alerts} 条告警的 session_id 为 NULL")
        
    except Exception as e:
        print(f"错误: 检查数据库时出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

if __name__ == "__main__":
    check_database()

