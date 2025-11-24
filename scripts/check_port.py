"""
检查端口占用情况的工具脚本
"""
import socket
import sys

def check_port(port):
    """检查端口是否被占用"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('127.0.0.1', port))
    sock.close()
    return result == 0

if __name__ == "__main__":
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"错误: 无效的端口号 '{sys.argv[1]}'")
            sys.exit(1)
    
    if check_port(port):
        print(f"❌ 端口 {port} 已被占用")
        print(f"\n请执行以下命令查看占用进程:")
        print(f"  Windows: netstat -ano | findstr :{port}")
        print(f"  Linux/Mac: lsof -i :{port}")
        print(f"\n或使用其他端口启动:")
        print(f"  python run_server.py {port + 1}")
        sys.exit(1)
    else:
        print(f"✅ 端口 {port} 可用")

