
from __future__ import annotations

import json
from typing import Dict, Any, Optional, List
try:
    from fastmcp import FastMCP
except Exception:
    class FastMCP:
        ...
from .common.models import FundMeta, FundIndicators
class FundOverviewTools:
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        tools_instance = self
        @mcp.tool()
        async def get_fund_overview(fund_code: str) -> str:
            result = tools_instance.get_fund_overview_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)

    @staticmethod
    def _friendly_meta(metadata: Dict[str, Any]) -> FundMeta:
        return FundMeta(
            code=metadata.get("fund_code") or metadata.get("fS_code"),
            name=metadata.get("fund_name") or metadata.get("fS_name"),
            company=metadata.get("company") or metadata.get("jjgs"),
            manager=metadata.get("manager"),
            benchmark=metadata.get("benchmark_name"),
            purchase_rate=metadata.get("purchase_rate"),
            redemption_rate=metadata.get("redemption_rate"),
            min_purchase_amount=metadata.get("min_purchase_amount"),
            raw=metadata,
        )

    @staticmethod
    def _friendly_indicators(period_returns: Dict[str, Any], risk_metrics: Dict[str, Any]) -> FundIndicators:
        return FundIndicators(
            code="",
            ret_1m=period_returns.get("1m"),
            ret_3m=period_returns.get("3m"),
            ret_6m=period_returns.get("6m"),
            ret_1y=period_returns.get("1y"),
            vol_1y=risk_metrics.get("annualized_volatility") or risk_metrics.get("vol_ann"),
            maxdd_1y=risk_metrics.get("max_drawdown"),
            raw={
                "period_returns": period_returns,
                "risk_metrics": risk_metrics,
            },
        )
    @staticmethod
    def _extract_allocation(allocation: Dict[str, Any]) -> Dict[str, Any]:
        if not allocation or not isinstance(allocation, dict):
            return {}
        series = allocation.get("series") or []
        categories = allocation.get("categories") or []
        return {
            "series": series,
            "categories": categories,
        }
    def get_fund_overview_impl(self, fund_code: str) -> Dict[str, Any]:
        try:
            from services.fetch_news_from_feeds import get_fund_news_list
            from services.fetch_nav_and_ac import fetch_nav_and_ac_data
            from services.fetch_benchmark import fetch_benchmark_data
            from services.fetch_asset_position import fetch_asset_allocation_data
            from mcp_server.tools.fund_basic import FundBasicTools
            from mcp_server.tools.fund_analytics import FundAnalyticsTools
            meta_result = FundBasicTools.get_fund_metadata_impl(fund_code)
            if not meta_result.get("success"):
                return meta_result
            metadata = meta_result.get("metadata", {})
            meta = self._friendly_meta(metadata)

            nav_data = fetch_nav_and_ac_data(fund_code)
            nav_trend = nav_data.get("Data_netWorthTrend", [])
            latest_nav = nav_trend[-1].get("y") if nav_trend and isinstance(nav_trend[-1], dict) else None
            latest_date = nav_trend[-1].get("x") if nav_trend and isinstance(nav_trend[-1], dict) else None

            analytics = FundAnalyticsTools()
            analytics_result = analytics.compute_fund_metrics_impl(fund_code)
            if not analytics_result.get("success"):
                return analytics_result
            indicators = self._friendly_indicators(
                analytics_result.get("period_returns", {}),
                analytics_result.get("risk_metrics", {}),
            )
            benchmark = fetch_benchmark_data(fund_code)

            allocation_data = fetch_asset_allocation_data(fund_code)
            allocation_summary = self._extract_allocation(allocation_data.get("Data_assetAllocation"))
            overview = {
                "success": True,
                "fund_code": fund_code,
                "meta": meta.to_dict(),
                "indicators": indicators.to_dict(),
                "latest_nav": latest_nav,
                "latest_date": latest_date,
                "benchmark": benchmark,
                "asset_allocation": allocation_summary,
            }
            return overview
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "OVERVIEW_ERROR",
                    "message": f"获取基金概览失败: {str(e)}",
                },
            }