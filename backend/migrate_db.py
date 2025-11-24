"""
数据库迁移脚本
添加 session_id 字段到现有表
"""
import sqlite3
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# 数据库路径
DATABASE_DIR = Path(__file__).parent.parent / "data"
DATABASE_PATH = DATABASE_DIR / "logsentinel.db"

def migrate_database():
    """
    迁移数据库，添加 session_id 字段
    """
    if not DATABASE_PATH.exists():
        logger.info("数据库文件不存在，无需迁移")
        return
    
    logger.info(f"开始迁移数据库: {DATABASE_PATH}")
    
    conn = sqlite3.connect(str(DATABASE_PATH))
    cursor = conn.cursor()
    
    try:
        # 检查表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='analysis_jobs'")
        if not cursor.fetchone():
            logger.info("表不存在，无需迁移")
            conn.close()
            return
        
        # 检查 session_id 字段是否已存在
        cursor.execute("PRAGMA table_info(analysis_jobs)")
        columns = [row[1] for row in cursor.fetchall()]
        
        migrations = []
        
        # 为 analysis_jobs 表添加 session_id
        if 'session_id' not in columns:
            logger.info("为 analysis_jobs 表添加 session_id 字段...")
            cursor.execute("ALTER TABLE analysis_jobs ADD COLUMN session_id VARCHAR(64)")
            migrations.append("analysis_jobs.session_id")
        
        # 为 analysis_jobs 表添加进度跟踪字段
        if 'processed_logs' not in columns:
            logger.info("为 analysis_jobs 表添加 processed_logs 字段...")
            cursor.execute("ALTER TABLE analysis_jobs ADD COLUMN processed_logs INTEGER DEFAULT 0")
            migrations.append("analysis_jobs.processed_logs")
        
        if 'processed_bytes' not in columns:
            logger.info("为 analysis_jobs 表添加 processed_bytes 字段...")
            cursor.execute("ALTER TABLE analysis_jobs ADD COLUMN processed_bytes INTEGER DEFAULT 0")
            migrations.append("analysis_jobs.processed_bytes")
        
        if 'file_size' not in columns:
            logger.info("为 analysis_jobs 表添加 file_size 字段...")
            cursor.execute("ALTER TABLE analysis_jobs ADD COLUMN file_size INTEGER")
            migrations.append("analysis_jobs.file_size")
        
        # 检查 log_entries 表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='log_entries'")
        if cursor.fetchone():
            cursor.execute("PRAGMA table_info(log_entries)")
            columns = [row[1] for row in cursor.fetchall()]
            if 'session_id' not in columns:
                logger.info("为 log_entries 表添加 session_id 字段...")
                cursor.execute("ALTER TABLE log_entries ADD COLUMN session_id VARCHAR(64)")
                migrations.append("log_entries.session_id")
        
        # 检查 alerts 表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='alerts'")
        if cursor.fetchone():
            cursor.execute("PRAGMA table_info(alerts)")
            columns = [row[1] for row in cursor.fetchall()]
            if 'session_id' not in columns:
                logger.info("为 alerts 表添加 session_id 字段...")
                cursor.execute("ALTER TABLE alerts ADD COLUMN session_id VARCHAR(64)")
                migrations.append("alerts.session_id")
        
        # 创建索引
        logger.info("创建 session_id 索引...")
        try:
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analysis_jobs_session_id ON analysis_jobs(session_id)")
        except sqlite3.OperationalError as e:
            if "already exists" not in str(e).lower():
                logger.warning(f"创建索引失败（可能已存在）: {e}")
        
        try:
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_log_entries_session_id ON log_entries(session_id)")
        except sqlite3.OperationalError as e:
            if "already exists" not in str(e).lower():
                logger.warning(f"创建索引失败（可能已存在）: {e}")
        
        try:
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_alerts_session_id ON alerts(session_id)")
        except sqlite3.OperationalError as e:
            if "already exists" not in str(e).lower():
                logger.warning(f"创建索引失败（可能已存在）: {e}")
        
        conn.commit()
        
        if migrations:
            logger.info(f"✓ 迁移完成，添加了以下字段: {', '.join(migrations)}")
        else:
            logger.info("✓ 数据库已是最新版本，无需迁移")
        
    except Exception as e:
        conn.rollback()
        logger.error(f"❌ 迁移失败: {e}", exc_info=True)
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    migrate_database()

