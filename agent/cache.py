"""TTLCache缓存"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional
from cachetools import TTLCache
#不同工具缓存策略
CACHE_TTL = {
    "get_fund_overview": 300,  #基金概览5分钟
    "get_fund_health_report": 300,  #健康报告5分钟
    "get_fund_news_with_content": 60,  #新闻1分钟
    "get_fund_news_list": 60,  #新闻列表1分钟
    "get_fund_nav": 300,  #净值数据5分钟
    "get_fund_holdings": 600,  #持仓数据10分钟
    "get_fund_basic": 3600,  #基本信息1小时
    "default": 300,  #默认5分钟
}
#创建缓存实例
_cache: Dict[str, TTLCache] = {}
def _get_cache_key(tool_name: str, params: Dict[str, Any]) -> str:
    """生成缓存键：工具名 + 参数的哈希值"""
    sorted_params = json.dumps(params, sort_keys=True, ensure_ascii=False)
    param_hash = hashlib.md5(sorted_params.encode()).hexdigest()[:8]
    return f"{tool_name}:{param_hash}"
def get_cached_result(tool_name: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """从缓存中获取工具调用结果。
    Args:
        tool_name: 工具名称
        params: 工具参数
    Returns:
        缓存的结果，如果不存在或已过期则返回None
    """
    if tool_name not in _cache:
        ttl = CACHE_TTL.get(tool_name, CACHE_TTL["default"])
        _cache[tool_name] = TTLCache(maxsize=1000, ttl=ttl)
    cache = _cache[tool_name]
    cache_key = _get_cache_key(tool_name, params)
    return cache.get(cache_key)
def set_cached_result(tool_name: str, params: Dict[str, Any], result: Dict[str, Any]) -> None:
    """将工具调用结果存入缓存。
    Args:
        tool_name: 工具名称
        params: 工具参数
        result: 工具调用结果
    """
    if tool_name not in _cache:
        ttl = CACHE_TTL.get(tool_name, CACHE_TTL["default"])
        _cache[tool_name] = TTLCache(maxsize=1000, ttl=ttl)
    cache = _cache[tool_name]
    cache_key = _get_cache_key(tool_name, params)
    if result.get("success"):
        cache[cache_key] = result.copy()
def clear_cache(tool_name: Optional[str] = None) -> None:
    """清空缓存
    Args:
        tool_name: 如果指定，只清空该工具的缓存；否则清空所有缓存
    """
    if tool_name:
        if tool_name in _cache:
            _cache[tool_name].clear()
    else:
        for cache in _cache.values():
            cache.clear()
        _cache.clear()
def get_cache_stats() -> Dict[str, Any]:
    """获取缓存统计信息
    Returns:
        包含各工具缓存大小和命中率等信息的字典
    """
    stats = {}
    for tool_name, cache in _cache.items():
        stats[tool_name] = {
            "size": len(cache),
            "maxsize": cache.maxsize,
            "ttl": cache.ttl,
        }
    return stats



