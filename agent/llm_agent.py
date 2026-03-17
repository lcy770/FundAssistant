"""Agent流程编排"""
from __future__ import annotations

import os
from typing import Dict, Any

from agent.router import handle_query
from agent.perception import classify_intent_llm, ConversationContext, _get_openai_client
from agent.reasoning import build_drawdown_fusion_reasoning
PROMPTS = {
    "health_check": """你是一名基金投研助理，请基于以下健康报告，用中文给出简明结论：
- 总结健康度得分、风险等级和标签
- 用2-3句话指出主要风险点和注意事项
- 如果有舆情偏负面，提醒关注
健康报告JSON：
{health_report_json}
""",
    "explain_drawdown": """你是一名基金投研助理，请结合近期净值走势和相关新闻，解释下跌原因：
- 先描述最近的净值/回撤情况
- 结合新闻标题与摘要归因（行业/宏观/个股/事件）
- 如原因不确定，说明可能性并提示继续跟踪
数据：
概览JSON：{overview_json}
新闻JSON：{news_json}
融合推理JSON：{fusion_reasoning_json}
""",
    "fund_comparison": """你是一名基金投研助理，请对比分析以下多只基金，用中文给出简明结论：
- 对比各基金的收益表现（近1年、近3年收益）
- 对比风险指标（波动率、最大回撤）
- 对比健康度得分和风险等级
- 给出投资建议（哪只基金更适合什么类型的投资者）
基金数据JSON：
{fund_data_json}
""",
    "overview": """请根据基金概览JSON，给出简明中文介绍：
- 基金名称、类型（如有）、最新净值、近1年收益、波动/回撤
- 业绩基准信息（如有）
- 资产配置要点（如有）
基金概览JSON：
{overview_json}
""",
}
def summarize_with_llm(intent: str, payload: Dict[str, Any]) -> str:
    client = _get_openai_client()
    prompt = PROMPTS.get(intent, PROMPTS["overview"])
    overview_json = payload.get("overview")
    news_json = payload.get("news")
    health = payload.get("health_report") or payload.get("health") or payload.get("report")
    fusion = payload.get("fusion_reasoning")
    fund_data_json = payload.get("fund_data")
    prompt_filled = prompt.format(
        overview_json=overview_json,
        news_json=news_json,
        health_report_json=health,
        fusion_reasoning_json=fusion,
        fund_data_json=fund_data_json,
    )
    resp = client.chat.completions.create(
        model=os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role": "user", "content": prompt_filled}],
        temperature=0.3,
    )
    return resp.choices[0].message.content
def run_agent(query: str, fund_code: str, context: ConversationContext | None = None) -> Dict[str, Any]:
    """入口函数"""
    intent_result = classify_intent_llm(query, context=context)
    intent = intent_result.intent
    data = handle_query(
        query=query,
        fund_code=fund_code,
        intent=intent,
        entities=intent_result.entities,
    )
    if not data.get("success"):
        return data
    data["intent_result"] = intent_result.to_dict()
    try:
        if intent == "health_check":
            summary_payload = {
                "health_report": data.get("health_report") or data.get("overview"),
                "overview": data.get("overview"),
                "news": data.get("news"),
            }
        elif intent == "explain_drawdown":
            fusion = build_drawdown_fusion_reasoning(
                overview=data.get("overview") or {},
                news=data.get("news") or {},
            )
            data["fusion_reasoning"] = fusion
            summary_payload = {
                "overview": data.get("overview"),
                "news": data.get("news"),
                "fusion_reasoning": fusion,
            }
        elif intent == "fund_comparison":
            summary_payload = {
                "fund_data": data.get("fund_data"),
            }
        else:
            summary_payload = {
                "overview": data.get("overview"),
                "news": data.get("news"),
            }

        summary = summarize_with_llm(intent, summary_payload)
        data["summary"] = summary
    except Exception as e:
        data["summary_error"] = str(e)
    return data
if __name__ == "__main__":
    import json
    try:
        resp = run_agent("帮我体检一下这个基金风险如何", "010057")
        print(json.dumps(resp, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"[WARN] LLM run skipped or failed: {e}")



