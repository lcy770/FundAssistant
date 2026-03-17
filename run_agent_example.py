"""Agent使用示例"""
import sys
import json

# 确保UTF-8输出（Windows）
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from agent.llm_agent import run_agent
from agent.perception import ConversationContext

def main():
    # 创建对话上下文（支持多轮对话）
    context = ConversationContext()
    
    # 示例1：基金健康体检
    print("=" * 50)
    print("示例1：基金健康体检")
    print("=" * 50)
    result = run_agent(
        query="帮我体检一下010057这个基金风险如何",
        fund_code="010057",
        context=context
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print()
    
    # 示例2：下跌归因分析（使用上下文指代）
    print("=" * 50)
    print("示例2：下跌归因分析（使用上下文）")
    print("=" * 50)
    result = run_agent(
        query="那它为什么跌了？",  # 使用"那"指代之前提到的基金
        fund_code="010057",
        context=context
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print()
    
    # 示例3：基金概览
    print("=" * 50)
    print("示例3：基金概览")
    print("=" * 50)
    result = run_agent(
        query="010057这个基金的基本信息",
        fund_code="010057",
        context=context
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

