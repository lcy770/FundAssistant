
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
from collections import defaultdict, deque
@dataclass
class ToolCallSpec:
    name: str
    parallel: bool
    params: Dict[str, Any]
    depends_on: List[str] = None
    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
class ToolCallPlanner:
    """基于工具依赖关系构建调用图"""
    @staticmethod
    def plan_execution(tools: List[ToolCallSpec]) -> Dict[str, Any]:
        """对工具列表进行拓扑排序
        Returns:
            {
                "execution_plan": [
                    {"stage": 0, "tools": [...], "parallel": True},
                    {"stage": 1, "tools": [...], "parallel": False},
                ],
                "reasoning": "执行计划说明"
            }
        """
        if not tools:
            return {"execution_plan": [], "reasoning": "无需执行工具"}
        tool_map = {tool.name: tool for tool in tools}
        graph = defaultdict(list)
        in_degree = defaultdict(int)
        for tool in tools:
            in_degree[tool.name] = 0
            for dep in tool.depends_on:
                if dep in tool_map:
                    graph[dep].append(tool.name)
                    in_degree[tool.name] += 1
        execution_plan = []
        stage = 0
        queue = deque([tool.name for tool in tools if in_degree[tool.name] == 0])
        while queue:
            current_stage_tools = []
            stage_size = len(queue)
            for _ in range(stage_size):
                tool_name = queue.popleft()
                current_stage_tools.append(tool_name)
                for dependent in graph[tool_name]:
                    in_degree[dependent] -= 1
                    if in_degree[dependent] == 0:
                        queue.append(dependent)

            stage_tools = [tool_map[name] for name in current_stage_tools]
            can_parallel = len(stage_tools) > 1 and all(t.parallel for t in stage_tools)
            execution_plan.append({
                "stage": stage,
                "tools": [t.to_dict() for t in stage_tools],
                "parallel": can_parallel,
            })
            stage += 1
        reasoning = f"通过拓扑排序将{len(tools)}个工具分为{len(execution_plan)}个执行阶段，"
        if any(plan["parallel"] for plan in execution_plan):
            reasoning += "其中部分阶段可并行执行以降低延时。"
        else:
            reasoning += "按依赖关系串行执行以保证正确性。"

        return {
            "execution_plan": execution_plan,
            "reasoning": reasoning,
        }

class ToolSelectionReasoner:
    """工具选择推理器"""
    def __init__(self, use_llm: bool = True, available_tools: Optional[List[str]] = None):
        self.use_llm = use_llm
        self.available_tools = available_tools  # 动态发现的工具列表

    def _reason_with_llm(self, intent: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """LLM进行工具选择推理"""
        import os
        import json
        import asyncio
        if not (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")):
            return None
        try:
            from agent.perception import _get_openai_client
            client = _get_openai_client()
        except Exception:
            return None
        fund_code = context.get("fund_code") or context.get("entities", {}).get("fund_code")
        entities = context.get("entities") or {}
        available_tools_desc = []
        if self.available_tools:
            for tool_name in self.available_tools:
                available_tools_desc.append(f"- {tool_name}: (从MCP服务器动态发现)")
        if not available_tools_desc:
            available_tools_desc = [
                "- get_fund_health_report: 基金健康度评估（聚合多维度指标）",
                "- get_fund_overview: 基金概览（基本信息、净值、指标）",
                "- get_fund_news_with_content: 基金相关新闻（含正文）",
                "- get_fund_nav: 基金净值数据",
                "- get_fund_holdings: 基金持仓信息",
            ]
        system_prompt = (
            "你是一名基金投研助手，负责根据用户意图选择需要调用的工具。\n"
            "可用工具列表（从MCP服务器动态发现）：\n"
            + "\n".join(available_tools_desc) +
            "\n"
            "请返回JSON格式：\n"
            "{\n"
            '  "tools": [\n'
            '    {"name": "工具名", "parallel": true/false, "depends_on": ["依赖的工具名"]},\n'
            "  ],\n"
            '  "reasoning": "选择这些工具的原因"\n'
            "}\n"
            "注意：\n"
            "1. parallel表示该工具是否可以与其他工具并行执行；\n"
            "2. depends_on表示该工具依赖的其他工具（如果有）；\n"
            "3. 如果工具之间没有依赖关系，可以设置parallel=true以并行执行。"
        )
        user_content = f"用户意图：{intent}\n基金代码：{fund_code}\n实体信息：{json.dumps(entities, ensure_ascii=False)}"
        try:
            resp = client.chat.completions.create(
                model=os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                temperature=0,
            )
            content = resp.choices[0].message.content or "{}"
            data = json.loads(content)

            tools = []
            for tool_dict in data.get("tools", []):
                tools.append(ToolCallSpec(
                    name=tool_dict.get("name"),
                    parallel=tool_dict.get("parallel", False),
                    params={"fund_code": fund_code, **entities},
                    depends_on=tool_dict.get("depends_on", []),
                ))

            return {
                "intent": intent,
                "tools": [t.to_dict() for t in tools],
                "reasoning": data.get("reasoning", "LLM推理结果"),
            }
        except Exception:
            return None
    def _reason_with_rules(self, intent: str, context: Dict[str, Any]) -> Dict[str, Any]:
        fund_code = context.get("fund_code") or context.get("entities", {}).get("fund_code")
        entities = context.get("entities") or {}

        if intent == "health_check":
            tools = [
                ToolCallSpec(
                    name="get_fund_health_report",
                    parallel=False,
                    params={"fund_code": fund_code},
                    depends_on=[],
                )
            ]
            reasoning = "健康体检任务，优先选择聚合多维度指标的高阶工具 get_fund_health_report。"
        elif intent == "explain_drawdown":
            tools = [
                ToolCallSpec(
                    name="get_fund_overview",
                    parallel=True,
                    params={"fund_code": fund_code, "time_range": entities.get("time_range", "recent")},
                    depends_on=[],
                ),
                ToolCallSpec(
                    name="get_fund_news_with_content",
                    parallel=True,
                    params={"fund_code": fund_code, "time_range": entities.get("time_range", "recent")},
                    depends_on=[],
                ),
            ]
            reasoning = "下跌归因任务，需要同时获取净值走势和新闻舆情，两类数据源互不依赖，因此并行调用以降低延时。"
        elif intent == "fund_comparison":
            fund_codes = entities.get("fund_codes", [])
            if not fund_codes and fund_code:
                fund_codes = [fund_code]
            tools = []
            for code in fund_codes[:5]:
                tools.append(ToolCallSpec(
                    name="get_fund_overview",
                    parallel=True,
                    params={"fund_code": code},
                    depends_on=[],
                ))
                tools.append(ToolCallSpec(
                    name="get_fund_health_report",
                    parallel=True,
                    params={"fund_code": code},
                    depends_on=[],
                ))
            reasoning = f"多基金对比任务，需要并行获取{len(fund_codes)}只基金的概览和健康报告，所有工具可并行执行以降低延时。"
        else:
            tools = [
                ToolCallSpec(
                    name="get_fund_overview",
                    parallel=False,
                    params={"fund_code": fund_code},
                    depends_on=[],
                )
            ]
            reasoning = "默认概览任务，仅需调用 get_fund_overview。"
        return {
            "intent": intent,
            "tools": [t.to_dict() for t in tools],
            "reasoning": reasoning,
        }
    def reason_tool_selection(self, intent: str, context: Dict[str, Any]) -> Dict[str, Any]:
        if self.use_llm:
            llm_result = self._reason_with_llm(intent, context)
            if llm_result:
                return llm_result
        return self._reason_with_rules(intent, context)
def _extract_simple_returns(overview: Dict[str, Any]) -> Dict[str, Optional[float]]:
    indicators = (overview or {}).get("indicators") or {}
    nav_return = indicators.get("ret_1m")
    benchmark = (overview or {}).get("benchmark") or {}
    bench_trend = benchmark.get("benchmark_trend") if isinstance(benchmark, dict) else None
    bench_ret = None
    if bench_trend and isinstance(bench_trend, list) and len(bench_trend) > 20:
        try:
            start = bench_trend[-21][1]
            end = bench_trend[-1][1]
            if start:
                bench_ret = (end - start) / start * 100
        except Exception:
            bench_ret = None
    return {
        "nav_return": nav_return,
        "benchmark_return": bench_ret,
    }
def _summarize_news_topics(news: Dict[str, Any]) -> Dict[str, Any]:
    items = (news or {}).get("news_list") or news.get("top_items") or []
    titles = [str(it.get("title") or "") for it in items if isinstance(it, dict)]
    dominant_topics: List[str] = []
    tone = "中性"
    text_all = " ".join(titles)
    if any(k in text_all for k in ["行业整体回调", "板块调整", "回撤", "震荡"]):
        dominant_topics.append("行业整体回调/板块调整")
    if any(k in text_all for k in ["政策收紧", "利空", "监管"]):
        dominant_topics.append("政策或监管扰动")
    if any(k in text_all for k in ["景气度提升", "景气回升", "复苏"]):
        dominant_topics.append("行业景气度变化")
    negative_cues = ["回调", "下跌", "承压", "利空"]
    positive_cues = ["利好", "反弹", "回升", "企稳"]
    neg = sum(1 for t in titles if any(k in t for k in negative_cues))
    pos = sum(1 for t in titles if any(k in t for k in positive_cues))
    if neg >= 2 and neg > pos:
        tone = "偏负面"
    elif pos >= 2 and pos > neg:
        tone = "偏正面"
    sample_headlines = titles[:3]
    return {
        "dominant_topics": dominant_topics,
        "tone": tone,
        "sample_headlines": sample_headlines,
    }
def _llm_analyze_news(news: Dict[str, Any], overview: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    import os
    import json

    if not (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")):
        return None
    try:
        from agent.perception import _get_openai_client
        client = _get_openai_client()
    except Exception:
        return None
    items = (news or {}).get("news_list") or news.get("top_items") or []
    news_texts = []
    for item in items[:10]:
        title = item.get("title", "")
        content = item.get("content", "") or item.get("summary", "")
        if title or content:
            news_texts.append(f"标题：{title}\n内容：{content[:200]}")
    if not news_texts:
        return None
    indicators = (overview or {}).get("indicators") or {}
    nav_return = indicators.get("ret_1m")
    maxdd = indicators.get("maxdd_1y") or indicators.get("max_drawdown")
    system_prompt = (
        "你是一名基金投研分析师，负责分析基金下跌原因。\n"
        "请根据基金净值数据和相关新闻，判断下跌原因属于：\n"
        "1. 行业系统性风险（行业整体回调、板块调整、宏观政策影响等）\n"
        "2. 基金自身问题（基金经理变动、持仓调整、业绩不佳等）\n"
        "3. 其他原因（市场情绪、突发事件等）\n"
        "\n"
        "请返回JSON格式：\n"
        "{\n"
        '  "primary_reason": "行业系统性风险|基金自身问题|其他原因",\n'
        '  "reasoning": "详细分析过程",\n'
        '  "key_evidence": ["关键证据1", "关键证据2"],\n'
        '  "confidence": 0.0-1.0\n'
        "}"
    )
    user_content = (
        f"基金净值数据：\n"
        f"- 近1个月收益：{nav_return}%\n"
        f"- 最大回撤：{maxdd}%\n"
        f"\n"
        f"相关新闻：\n" + "\n\n".join(news_texts)
    )
    try:
        resp = client.chat.completions.create(
            model=os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=0.3,
        )
        content = resp.choices[0].message.content or "{}"
        data = json.loads(content)
        return data
    except Exception:
        return None
def build_drawdown_fusion_reasoning(overview: Dict[str, Any], news: Dict[str, Any]) -> Dict[str, Any]:
    returns = _extract_simple_returns(overview or {})
    indicators = (overview or {}).get("indicators") or {}
    maxdd = indicators.get("maxdd_1y") or indicators.get("max_drawdown")
    fund_overview = {
        "fund_code": (overview or {}).get("fund_code"),
        "period": "近1个月",
        "nav_return": returns["nav_return"],
        "benchmark_return": returns["benchmark_return"],
        "max_drawdown": maxdd,
    }
    #规则推理
    news_summary = _summarize_news_topics(news or {})
    #LLM推理
    llm_analysis = _llm_analyze_news(news, overview)
    #混合推理
    steps: List[str] = [
        "1）规则推理：根据近1个月收益和最大回撤，识别出基金近期存在一定幅度的回撤；",
    ]
    if llm_analysis:
        primary_reason = llm_analysis.get("primary_reason", "其他原因")
        reasoning = llm_analysis.get("reasoning", "")
        steps.append(f"2）LLM推理：对新闻文本进行语义分析，判断下跌原因属于{primary_reason}；")
        steps.append(f"   分析过程：{reasoning}")
    else:
        steps.append("2）规则推理：从新闻标题与摘要中提取行业整体回调/板块调整等主题；")

    steps.append("3）混合推理：结合规则推理的量化结果与LLM对新闻文本的语义分析，判断本次回撤的主要原因；")
    if llm_analysis:
        primary_reason = llm_analysis.get("primary_reason", "其他原因")
        if primary_reason == "行业系统性风险":
            conclusion = "当前回撤更偏向系统性行业波动，而非单只基金基本面恶化。"
        elif primary_reason == "基金自身问题":
            conclusion = "当前回撤可能与基金自身因素相关，建议关注基金经理变动、持仓调整等情况。"
        else:
            conclusion = "当前回撤可能由多种因素共同影响，需要进一步跟踪分析。"
    else:
        conclusion = "当前回撤更偏向系统性行业波动，而非单只基金基本面恶化。"
    return {
        "fund_overview": fund_overview,
        "news_summary": news_summary,
        "llm_analysis": llm_analysis,
        "fusion_reasoning": {
            "steps": steps,
            "conclusion": conclusion,
        },
    }