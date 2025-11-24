"""
启动 FastAPI 服务器
"""
import uvicorn
import sys
import os

# 默认端口
DEFAULT_PORT = int(os.getenv("PORT", "8000"))

# 从命令行参数获取端口（如果提供）
port = DEFAULT_PORT
if len(sys.argv) > 1:
    try:
        port = int(sys.argv[1])
    except ValueError:
        print(f"警告: 无效的端口号 '{sys.argv[1]}', 使用默认端口 {DEFAULT_PORT}")

if __name__ == "__main__":
    try:
        uvicorn.run(
            "backend.main:app",
            host="127.0.0.1",  # 使用 localhost 而不是 0.0.0.0（Windows 兼容性更好）
            port=port,
            reload=True,  # 开发模式，代码变更自动重载
            log_level="info"
        )
    except OSError as e:
        if e.winerror == 10013:  # Windows 端口占用错误
            print(f"\n❌ 错误: 端口 {port} 已被占用或没有访问权限")
            print(f"\n解决方案:")
            print(f"1. 检查端口占用: netstat -ano | findstr :{port}")
            print(f"2. 使用其他端口: python run_server.py 8001")
            print(f"3. 以管理员身份运行命令提示符")
            print(f"4. 检查防火墙设置")
            sys.exit(1)
        else:
            raise

