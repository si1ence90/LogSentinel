"""
诊断脚本：检查分析任务状态和数据库数据
"""
import requests
import json
from datetime import datetime

API_BASE_URL = "http://localhost:8000"

def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def check_system_status():
    """检查系统状态"""
    print_section("系统状态检查")
    try:
        response = requests.get(f"{API_BASE_URL}/api/diagnostics/status")
        if response.status_code == 200:
            data = response.json()
            print(f"✓ 数据库连接正常")
            print(f"\n数据库记录数:")
            print(f"  - 日志条目: {data['database']['log_entries']}")
            print(f"  - 告警: {data['database']['alerts']}")
            print(f"  - 分析任务: {data['database']['analysis_jobs']}")
            
            print(f"\n最近的分析任务:")
            for job in data['recent_jobs']:
                status_icon = "✓" if job['status'] == 'completed' else "✗" if job['status'] == 'failed' else "⏳"
                print(f"  {status_icon} [{job['id']}] {job['filename']}")
                print(f"      状态: {job['status']}")
                print(f"      日志数: {job['total_logs'] or 0}")
                print(f"      告警数: {job['total_alerts'] or 0}")
                if job['error_message']:
                    print(f"      错误: {job['error_message']}")
                print(f"      创建时间: {job['created_at']}")
                if job['completed_at']:
                    print(f"      完成时间: {job['completed_at']}")
                print()
            return data
        else:
            print(f"✗ 获取系统状态失败: {response.status_code}")
            print(response.text)
            return None
    except Exception as e:
        print(f"✗ 连接失败: {e}")
        print("请确保后端服务器正在运行 (python run_server.py)")
        return None

def check_database():
    """测试数据库连接"""
    print_section("数据库连接测试")
    try:
        response = requests.get(f"{API_BASE_URL}/api/diagnostics/test-db")
        if response.status_code == 200:
            data = response.json()
            if data['status'] == 'ok':
                print(f"✓ {data['message']}")
            else:
                print(f"✗ {data['message']}")
        else:
            print(f"✗ 测试失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 连接失败: {e}")

def check_dashboard_stats():
    """检查仪表盘统计"""
    print_section("仪表盘统计数据")
    try:
        response = requests.get(f"{API_BASE_URL}/api/dashboard/stats")
        if response.status_code == 200:
            data = response.json()
            print(f"总请求数: {data['total_requests']}")
            print(f"总告警数: {data['total_alerts']}")
            print(f"唯一IP数: {data['unique_ips']}")
            print(f"告警率: {data['alert_rate']:.2f}%")
            print(f"\n按严重程度分布:")
            for severity, count in data['alerts_by_severity'].items():
                print(f"  {severity}: {count}")
            print(f"\n按攻击类型分布:")
            for attack_type, count in data['alerts_by_type'].items():
                print(f"  {attack_type}: {count}")
        else:
            print(f"✗ 获取统计数据失败: {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"✗ 连接失败: {e}")

def main():
    print("\n" + "=" * 60)
    print("  LogSentinel 诊断工具")
    print("=" * 60)
    
    # 检查数据库连接
    check_database()
    
    # 检查系统状态
    status_data = check_system_status()
    
    # 检查仪表盘统计
    check_dashboard_stats()
    
    # 给出建议
    print_section("诊断建议")
    if status_data:
        log_count = status_data['database']['log_entries']
        alert_count = status_data['database']['alerts']
        job_count = status_data['database']['analysis_jobs']
        
        if job_count == 0:
            print("⚠ 没有找到任何分析任务")
            print("  建议: 请先上传一个日志文件")
        elif log_count == 0:
            print("⚠ 数据库中没有日志条目")
            print("  可能的原因:")
            print("  1. 日志文件格式不正确，无法解析")
            print("  2. 分析任务执行失败（请查看后端日志）")
            print("  3. 数据写入数据库失败")
            print("\n  建议:")
            print("  1. 检查后端服务器的日志输出")
            print("  2. 确认日志文件格式为 Nginx/Apache Common 或 Combined 格式")
            print("  3. 查看最近任务的错误信息")
        elif alert_count == 0 and log_count > 0:
            print("✓ 日志已成功解析并存储")
            print("⚠ 但没有检测到安全告警")
            print("  这是正常的，如果日志中没有攻击模式")
        else:
            print("✓ 系统运行正常")
            print(f"  - 已处理 {log_count} 条日志")
            print(f"  - 检测到 {alert_count} 条告警")
    else:
        print("⚠ 无法连接到后端服务器")
        print("  请确保:")
        print("  1. 后端服务器正在运行 (python run_server.py)")
        print("  2. 服务器地址正确 (默认: http://localhost:8000)")

if __name__ == "__main__":
    main()

