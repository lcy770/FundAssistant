"""交互式Agent"""
import sys
import json
import re

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from agent.llm_agent import run_agent
from agent.perception import ConversationContext

def extract_fund_code(query: str) -> str:
    """从查询中提取基金代码"""
    match = re.search(r'\d{6}', query)
    return match.group() if match else "010057"  # 默认基金代码

def main():
    context = ConversationContext()
    current_fund_code = "010057"  # 默认基金代码
    
    print("=" * 60)
    print("基金投研Agent - 交互式对话")
    print("=" * 60)
    print("输入 'quit' 或 'exit' 退出")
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
                print("再见！")
                break
            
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
                    print(f"\nAgent: {json.dumps(result, ensure_ascii=False, indent=2)}")
            else:
                error = result.get("error", {})
                print(f"\n[错误] {error.get('message', '未知错误')}")
            
            print()
            
        except KeyboardInterrupt:
            print("\n\n再见！")
            break
        except Exception as e:
            print(f"\n[错误] {e}")
            import traceback
            traceback.print_exc()
            print()

if __name__ == "__main__":
    main()

