"""Agent路由器和编排器"""
from __future__ import annotations

import asyncio
from typing import Dict, Any, Optional, List

from agent.mcp_client import get_mcp_client, get_tool_registry
from agent.reasoning import ToolSelectionReasoner, ToolCallPlanner
INTENT_HEALTH = "health_check"
INTENT_DROP = "explain_drawdown"
INTENT_OVERVIEW = "overview"
def classify_intent(query: str) -> str:
    q = query.lower()
    if any(k in q for k in ["体检", "健康", "风险", "合不合适", "稳不稳"]):
        return INTENT_HEALTH
    if any(k in q for k in ["跌", "回撤", "为什么跌", "下跌原因"]):
        return INTENT_DROP
    return INTENT_OVERVIEW
async def _resolve_tool_name(
    tool_registry: Any,
    preferred_name: str,
    keywords: List[str],
) -> Optional[str]:
    if tool_registry.has_tool(preferred_name):
        return preferred_name
    for keyword in keywords:
        matches = tool_registry.find_tool_by_keyword(keyword)
        if matches:
            return matches[0]
    return None
async def async_handle_query(
    query: str,
    fund_code: str,
    intent: Optional[str] = None,
    entities: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:

    if intent is None:
        intent = classify_intent(query)
    entities = entities or {}

    mcp_client = get_mcp_client()
    tool_registry = get_tool_registry(mcp_client)
    await tool_registry.discover_tools()
    available_tools = tool_registry.get_all_tool_names()
    reasoner = ToolSelectionReasoner(use_llm=True, available_tools=available_tools)
    tool_plan = reasoner.reason_tool_selection(intent, {"fund_code": fund_code, "entities": entities})
    from agent.reasoning import ToolCallSpec
    tools_specs = []
    for t in tool_plan.get("tools", []):
        depends_on = t.get("depends_on", [])
        if depends_on is None:
            depends_on = []
        tools_specs.append(ToolCallSpec(
            name=t.get("name"),
            parallel=t.get("parallel", False),
            params=t.get("params", {}),
            depends_on=depends_on,
        ))
    planner = ToolCallPlanner()
    execution_plan = planner.plan_execution(tools_specs)
    tool_plan["execution_plan"] = execution_plan
    if intent == INTENT_HEALTH:
        tool_name = await _resolve_tool_name(
            tool_registry,
            "get_fund_health_report",
            ["health", "健康", "体检", "report"],
        )
        if not tool_name:
            return {
                "success": False,
                "error": {
                    "code": "TOOL_NOT_FOUND",
                    "message": "未找到基金健康报告工具，请检查MCP服务器是否正常运行",
                },
                "intent": intent,
                "tool_plan": tool_plan,
            }
        result = await mcp_client.call_tool(
            tool_name,
            {"fund_code": fund_code},
            use_cache=True,
        )
        result.setdefault("success", True)
        result["intent"] = intent
        result["tool_plan"] = tool_plan
        return result
    if intent == INTENT_DROP:
        overview_tool = await _resolve_tool_name(
            tool_registry,
            "get_fund_overview",
            ["overview", "概览", "summary"],
        )
        news_tool = await _resolve_tool_name(
            tool_registry,
            "get_fund_news_with_content",
            ["news", "新闻", "content"],
        )
        if not overview_tool or not news_tool:
            return {
                "success": False,
                "error": {
                    "code": "TOOL_NOT_FOUND",
                    "message": f"未找到所需工具: overview={overview_tool}, news={news_tool}",
                },
                "intent": intent,
                "tool_plan": tool_plan,
            }
        overview, news = await mcp_client.call_tools_parallel(
            [
                {
                    "name": overview_tool,
                    "arguments": {"fund_code": fund_code},
                },
                {
                    "name": news_tool,
                    "arguments": {
                        "fund_code": fund_code,
                        "num": 10,
                        "fetch_content": True,
                        "timeout": 15,
                    },
                },
            ],
            use_cache=True,
        )
        return {
            "success": True,
            "intent": intent,
            "tool_plan": tool_plan,
            "overview": overview,
            "news": news,
        }
    if intent == "fund_comparison":
        fund_codes = entities.get("fund_codes", [])
        if not fund_codes and fund_code:
            fund_codes = [fund_code]
        if len(fund_codes) < 2:
            return {
                "success": False,
                "error": {"code": "INVALID_INPUT", "message": "多基金对比需要至少2只基金代码"},
            }
        overview_tool = await _resolve_tool_name(
            tool_registry,
            "get_fund_overview",
            ["overview", "概览", "summary"],
        )
        health_tool = await _resolve_tool_name(
            tool_registry,
            "get_fund_health_report",
            ["health", "健康", "体检", "report"],
        )
        if not overview_tool or not health_tool:
            return {
                "success": False,
                "error": {
                    "code": "TOOL_NOT_FOUND",
                    "message": f"未找到所需工具: overview={overview_tool}, health={health_tool}",
                },
                "intent": intent,
                "tool_plan": tool_plan,
            }
        async def _get_fund_data(code: str):
            overview, health = await mcp_client.call_tools_parallel(
                [
                    {"name": overview_tool, "arguments": {"fund_code": code}},
                    {"name": health_tool, "arguments": {"fund_code": code}},
                ],
                use_cache=True,
            )
            return {"code": code, "overview": overview, "health": health}
        fund_data_list = await asyncio.gather(*[_get_fund_data(code) for code in fund_codes[:5]])
        return {
            "success": True,
            "intent": intent,
            "tool_plan": tool_plan,
            "fund_codes": fund_codes,
            "fund_data": fund_data_list,
        }

    overview_tool = await _resolve_tool_name(
        tool_registry,
        "get_fund_overview",
        ["overview", "概览", "summary"],
    )
    if not overview_tool:
        return {
            "success": False,
            "error": {
                "code": "TOOL_NOT_FOUND",
                "message": "未找到基金概览工具，请检查MCP服务器是否正常运行",
            },
            "intent": intent,
            "tool_plan": tool_plan,
        }
    overview = await mcp_client.call_tool(
        overview_tool,
        {"fund_code": fund_code},
        use_cache=True,
    )
    return {
        "success": True,
        "intent": intent,
        "tool_plan": tool_plan,
        "overview": overview,
    }
def handle_query(
    query: str,
    fund_code: str,
    intent: Optional[str] = None,
    entities: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return asyncio.run(
        async_handle_query(query=query, fund_code=fund_code, intent=intent, entities=entities)
    )
if __name__ == "__main__":
    import json
    q = "帮我体检一下这个基金风险如何"
    code = "010057"
    resp = handle_query(q, code)
    print(json.dumps(resp, ensure_ascii=False, indent=2))



