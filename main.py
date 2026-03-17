"""基金投研Agent - 主入口"""
import sys
import json
import subprocess
import time
import signal
import os
from typing import Optional

# 确保UTF-8输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from agent.llm_agent import run_agent
from agent.perception import ConversationContext
from agent.mcp_client import get_mcp_client

# 全局变量：MCP服务器进程
_mcp_server_process: Optional[subprocess.Popen] = None

def check_mcp_server(url: str = "http://localhost:3333/mcp") -> bool:
    """检查MCP服务器是否运行"""
    try:
        import httpx
        # FastMCP使用JSON-RPC协议
        jsonrpc_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {}
        }
        response = httpx.post(
            url,
            json=jsonrpc_payload,
            headers={"Content-Type": "application/json"},
            timeout=2
        )
        return response.status_code == 200
    except Exception:
        return False

def start_mcp_server(port: int = 3333) -> Optional[subprocess.Popen]:
    """在后台启动MCP服务器"""
    try:
        print(f"[系统] 正在启动MCP服务器（端口{port}）...")
        # 使用subprocess启动，不显示窗口（Windows）或后台运行（Linux/Mac）
        if sys.platform == "win32":
            # Windows: 使用CREATE_NO_WINDOW标志隐藏窗口
            process = subprocess.Popen(
                [sys.executable, "-m", "mcp_server.server", "--transport", "http", "--port", str(port)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )
        else:
            # Linux/Mac: 后台运行
            process = subprocess.Popen(
                [sys.executable, "-m", "mcp_server.server", "--transport", "http", "--port", str(port)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True
            )
        
        # 等待服务器启动
        max_wait = 10
        for i in range(max_wait):
            time.sleep(0.5)
            if check_mcp_server(f"http://localhost:{port}/mcp"):
                print(f"[系统] MCP服务器已启动（端口{port}）")
                return process
            if process.poll() is not None:
                # 进程已退出，启动失败
                stderr = process.stderr.read().decode('utf-8', errors='ignore')
                print(f"[错误] MCP服务器启动失败: {stderr}")
                return None
        
        print(f"[警告] MCP服务器启动超时，但继续尝试连接...")
        return process
    except Exception as e:
        print(f"[错误] 无法启动MCP服务器: {e}")
        return None

def ensure_mcp_server(port: int = 3333) -> bool:
    """确保MCP服务器正在运行"""
    global _mcp_server_process
    
    url = f"http://localhost:{port}/mcp"
    
    # 检查服务器是否已运行
    if check_mcp_server(url):
        print(f"[系统] MCP服务器已运行（端口{port}）")
        return True
    
    # 尝试启动服务器
    _mcp_server_process = start_mcp_server(port)
    if _mcp_server_process is None:
        print(f"[错误] 无法启动MCP服务器，请手动启动：")
        print(f"  python -m mcp_server.server --transport http --port {port}")
        return False
    
    # 再次检查
    time.sleep(1)
    if check_mcp_server(url):
        return True
    
    print(f"[警告] MCP服务器可能未正常启动，但继续尝试...")
    return True  # 仍然返回True，让Agent尝试连接

def cleanup():
    """清理资源"""
    global _mcp_server_process
    if _mcp_server_process:
        try:
            _mcp_server_process.terminate()
            _mcp_server_process.wait(timeout=3)
        except Exception:
            try:
                _mcp_server_process.kill()
            except Exception:
                pass
        _mcp_server_process = None

def signal_handler(signum, frame):
    """信号处理（Ctrl+C）"""
    print("\n[系统] 正在关闭...")
    cleanup()
    sys.exit(0)

# 注册信号处理
if sys.platform != "win32":
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

def interactive_mode():
    """交互式模式"""
    import re
    
    context = ConversationContext()
    current_fund_code = "010057"
    
    print("=" * 60)
    print("基金投研Agent - 交互式对话")
    print("=" * 60)
    print("输入 'quit' 或 'exit' 退出")
    print("输入 'help' 查看帮助")
    print("示例查询：")
    print("  - 帮我体检一下010057这个基金风险如何")
    print("  - 010057为什么跌了？")
    print("  - 那它的基本信息是什么？")
    print("=" * 60)
    print()
    
    while True:
        try:
            query = input("您: ").strip()
            
            if query.lower() in ['quit', 'exit', '退出']:
                break
            
            if query.lower() == 'help':
                print("\n帮助信息：")
                print("  - 直接输入问题，Agent会自动识别意图")
                print("  - 可以包含基金代码（6位数字），如：010057")
                print("  - 可以使用指代，如：'那'、'它'、'这个基金'")
                print("  - 支持意图：健康体检、下跌归因、基金概览、基金对比")
                print()
                continue
            
            if not query:
                continue
            
            # 尝试从查询中提取基金代码
            code_match = re.search(r'\d{6}', query)
            if code_match:
                current_fund_code = code_match.group()
            
            # 调用Agent
            print("\n[Agent处理中...]")
            result = run_agent(
                query=query,
                fund_code=current_fund_code,
                context=context
            )
            
            # 显示结果
            if result.get("success"):
                if "summary" in result:
                    print(f"\nAgent: {result['summary']}")
                else:
                    print(f"\n[结果] {json.dumps(result, ensure_ascii=False, indent=2)}")
            else:
                error = result.get("error", {})
                print(f"\n[错误] {error.get('message', '未知错误')}")
            
            print()
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"\n[错误] {e}")
            import traceback
            traceback.print_exc()
            print()

def single_query_mode(query: str, fund_code: str = "010057"):
    """单次查询模式"""
    # 从查询中提取基金代码
    import re
    code_match = re.search(r'\d{6}', query)
    if code_match:
        fund_code = code_match.group()
    
    context = ConversationContext()
    
    print(f"[查询] {query}")
    print(f"[基金代码] {fund_code}")
    print("[处理中...]\n")
    
    result = run_agent(query=query, fund_code=fund_code, context=context)
    
    if result.get("success"):
        if "summary" in result:
            print(result["summary"])
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        error = result.get("error", {})
        print(f"[错误] {error.get('message', '未知错误')}")
        print(json.dumps(result, ensure_ascii=False, indent=2))

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='基金投研Agent - 智能基金分析助手',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 交互式模式
  python main.py

  # 单次查询
  python main.py -q "帮我体检一下010057这个基金风险如何"

  # 指定基金代码
  python main.py -q "这个基金怎么样" -c 010057
        """
    )
    
    parser.add_argument(
        '-q', '--query',
        type=str,
        help='查询问题（如果提供，则单次查询模式；否则进入交互式模式）'
    )
    
    parser.add_argument(
        '-c', '--code',
        type=str,
        default="010057",
        help='基金代码（默认：010057）'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        default=3333,
        help='MCP服务器端口（默认：3333）'
    )
    
    parser.add_argument(
        '--no-auto-start',
        action='store_true',
        help='不自动启动MCP服务器（需要手动启动）'
    )
    
    args = parser.parse_args()
    
    # 确保MCP服务器运行
    if not args.no_auto_start:
        if not ensure_mcp_server(args.port):
            print("\n[提示] 如果MCP服务器已在其他终端运行，可以使用 --no-auto-start 跳过自动启动")
            sys.exit(1)
    else:
        if not check_mcp_server(f"http://localhost:{args.port}/mcp"):
            print(f"[错误] MCP服务器未运行，请先启动：")
            print(f"  python -m mcp_server.server --transport http --port {args.port}")
            sys.exit(1)
    
    try:
        # 运行模式
        if args.query:
            single_query_mode(args.query, args.code)
        else:
            interactive_mode()
    finally:
        cleanup()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[系统] 已取消")
        cleanup()
        sys.exit(0)

