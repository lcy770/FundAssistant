from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


# ======================
# 数据结构定义
# ======================

@dataclass
class IntentResult:
    intent: str
    confidence: float
    entities: Dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DialogState:
    last_fund_code: Optional[str] = None
    last_intent: Optional[str] = None
    last_time_range: Optional[str] = None


class ConversationContext:
    """
    对话上下文管理：
    - 保存最近一次明确的基金代码
    - 保存最近一次意图和时间范围
    """

    def __init__(self) -> None:
        self.history: List[str] = []
        self.state = DialogState()

    def add_utterance(self, text: str) -> None:
        self.history.append(text)

    def update_from_intent(self, intent_result: IntentResult) -> None:
        """从意图识别结果中更新状态"""
        self.state.last_intent = intent_result.intent

        entities = intent_result.entities or {}

        codes = entities.get("fund_codes")
        if isinstance(codes, list) and codes:
            self.state.last_fund_code = codes[0]

        time_range = entities.get("time_range")
        if isinstance(time_range, str):
            self.state.last_time_range = time_range


# ======================
# 指代消解相关工具函数
# ======================

def has_fund_code(query: str) -> bool:
    """判断 query 中是否包含明确的 6 位基金代码"""
    return bool(re.search(r"(?<!\d)\d{6}(?!\d)", query))


def should_rewrite(query: str, context: ConversationContext) -> bool:
    """
    是否需要进行上下文指代消解（LLM rewrite）
    """
    if not context.state.last_fund_code:
        return False
    if has_fund_code(query):
        return False
    if len(query) > 25:
        return False
    return True


def rewrite_query_with_context(
    query: str,
    context: ConversationContext,
) -> str:
    """
    使用 LLM 将含指代的 query 改写为完整问题
    """
    last_code = context.state.last_fund_code
    if not last_code:
        return query

    try:
        client = _get_openai_client()
    except Exception:
        return query

    prompt = f"""
你是一个对话理解模块，负责将用户的指代性问题改写为完整、无歧义的问题。

【上下文信息】
最近一次明确提到的基金代码是：{last_code}

【用户当前问题】
{query}

【改写要求】
- 如果问题中存在指代（如“这只”“它”“刚才那个”“那个基金”），请补全为具体基金
- 如果无法确定指代对象，请原样返回
- 只输出改写后的问题，不要解释
"""

    resp = client.chat.completions.create(
        model=os.getenv("LLM_MODEL") or "gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )

    rewritten = resp.choices[0].message.content
    if not rewritten:
        return query

    rewritten = rewritten.strip()
    if rewritten == query:
        return query

    return rewritten


# ======================
# OpenAI Client
# ======================

def _get_openai_client():
    try:
        from openai import OpenAI  # type: ignore
    except ImportError as e:
        raise ImportError("OpenAI client not installed") from e

    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("LLM_API_KEY / OPENAI_API_KEY not set")

    base_url = os.getenv("LLM_API_BASE") or os.getenv("OPENAI_BASE_URL")
    if base_url:
        return OpenAI(api_key=api_key, base_url=base_url)

    return OpenAI(api_key=api_key)


# ======================
# 意图识别 fallback
# ======================

def _keyword_intent_fallback(query: str) -> IntentResult:
    q = query.lower()
    
    # 提取基金代码
    entities = {}
    fund_code_match = re.search(r"(?<!\d)\d{6}(?!\d)", query)
    if fund_code_match:
        entities["fund_codes"] = [fund_code_match.group()]

    if any(k in q for k in ["体检", "健康", "风险", "稳不稳", "合不合适"]):
        return IntentResult(
            intent="health_check",
            confidence=0.7,
            reasoning="关键词规则匹配：体检/风险",
            entities=entities,
        )

    if any(k in q for k in ["跌", "回撤", "下跌", "为什么跌"]):
        return IntentResult(
            intent="explain_drawdown",
            confidence=0.7,
            reasoning="关键词规则匹配：跌/回撤",
            entities=entities,
        )

    if any(k in q for k in ["对比", "比较", "哪个好"]):
        return IntentResult(
            intent="fund_comparison",
            confidence=0.7,
            reasoning="关键词规则匹配：对比",
            entities=entities,
        )

    return IntentResult(
        intent="overview",
        confidence=0.6,
        reasoning="关键词规则匹配：默认概览",
        entities=entities,
    )


# ======================
# 主入口：意图识别 + 指代消解
# ======================

def classify_intent_llm(
    query: str,
    context: Optional[ConversationContext] = None,
) -> IntentResult:
    """
    LLM 语义级意图识别（支持上下文指代消解）
    """
    original_query = query

    # ---- 上下文指代消解 ----
    if context is not None:
        if should_rewrite(query, context):
            query = rewrite_query_with_context(query, context)
        context.add_utterance(query)

    # ---- 无 LLM 情况 ----
    if not (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")):
        result = _keyword_intent_fallback(query)
        result.raw["original_query"] = original_query
        result.raw["final_query"] = query
        if context is not None:
            context.update_from_intent(result)
        return result

    try:
        client = _get_openai_client()
    except Exception:
        result = _keyword_intent_fallback(query)
        result.raw["original_query"] = original_query
        result.raw["final_query"] = query
        if context is not None:
            context.update_from_intent(result)
        return result

    system_prompt = """
你是一名基金投研助手，请分析用户查询意图并抽取实体。
只返回 JSON，不要输出解释性文字。

JSON 格式：
{
  "intent": "health_check|explain_drawdown|overview|fund_comparison",
  "confidence": 0.0-1.0,
  "entities": {
    "fund_codes": [],
    "time_range": "最近|近一年|all"
  },
  "reasoning": "简要判断理由"
}
"""

    resp = client.chat.completions.create(
        model=os.getenv("LLM_MODEL") or "gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"用户查询：{query}"},
        ],
        temperature=0,
    )

    content = resp.choices[0].message.content or "{}"

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        result = _keyword_intent_fallback(query)
        result.raw = {
            "original_query": original_query,
            "final_query": query,
            "llm_raw": content,
        }
        if context is not None:
            context.update_from_intent(result)
        return result

    result = IntentResult(
        intent=data.get("intent", "overview"),
        confidence=float(data.get("confidence", 0.8)),
        entities=data.get("entities") or {},
        reasoning=data.get("reasoning", ""),
        raw={
            "original_query": original_query,
            "final_query": query,
            "llm_raw": data,
        },
    )

    if context is not None:
        context.update_from_intent(result)

    return result
