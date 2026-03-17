
from __future__ import annotations

import json
from typing import Dict, Any, Optional, List
try:
    from fastmcp import FastMCP
except Exception:
    class FastMCP:
        ...
from .common.models import FundHealthReport, FundIndicators
from .fund_overview import FundOverviewTools
from .fund_news import FundNewsTools
NEGATIVE_KEYWORDS = ["亏损", "下跌", "大跌", "暴跌", "回撤", "风险", "违约", "调查", "处罚", "暴雷"]
POSITIVE_KEYWORDS = ["超预期", "上涨", "回升", "增持", "利好", "突破", "创纪录", "创新高", "大幅增长", "盈利", "扭亏", "稳健", "分红"]

VOL_HIGH = 20
VOL_MID = 15
MAXDD_DEEP = -30
MAXDD_MID = -20
BENCHMARK_LAG = -3
BENCHMARK_LEAD = 3
NEWS_NEG_PENALTY = 6
BENCHMARK_PENALTY = 6
BENCHMARK_BONUS = 4
CONCENTRATION_PENALTY = 8
CONCENTRATION_THRESHOLD = 0.6
class FundHealthTools:
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        tools_instance = self
        @mcp.tool()
        async def get_fund_health_report(fund_code: str, days_for_news: int = 30) -> str:
            """获取基金健康度评估报告"""
            result = tools_instance.get_fund_health_report_impl(fund_code, days_for_news=days_for_news)
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def _assess_risk(indicators: FundIndicators) -> (int, str, List[str]):
        score = 100
        tags: List[str] = []
        if indicators.vol_1y is not None:
            if indicators.vol_1y > VOL_HIGH:
                score -= 15
                tags.append("波动较高")
            elif indicators.vol_1y > VOL_MID:
                score -= 8
                tags.append("波动偏高")
        if indicators.maxdd_1y is not None:
            if indicators.maxdd_1y < MAXDD_DEEP:
                score -= 20
                tags.append("回撤较深")
            elif indicators.maxdd_1y < MAXDD_MID:
                score -= 10
                tags.append("回撤偏大")
        if indicators.ret_1y is not None and indicators.ret_1y < 0:
            score -= 5
            tags.append("近一年收益为负")
        risk_level = "低"
        if score < 50:
            risk_level = "高"
        elif score < 70:
            risk_level = "中高"
        elif score < 85:
            risk_level = "中"
        return max(score, 0), risk_level, tags
    @staticmethod
    def _news_sentiment(news_items: List[Dict[str, Any]]) -> (int, int, str):
        if not news_items:
            return 0, 0, "近期新闻较少"
        negative_count = 0
        positive_count = 0
        for item in news_items:
            title = item.get("title", "")
            content = item.get("content", "")
            text = f"{title}{content}"
            if any(kw in text for kw in NEGATIVE_KEYWORDS):
                negative_count += 1
            if any(kw in text for kw in POSITIVE_KEYWORDS):
                positive_count += 1
        comment = "舆情总体平稳"
        if negative_count >= 3:
            comment = "舆情偏谨慎"
        elif negative_count == 2:
            comment = "舆情略有压力"
        elif positive_count >= 2 and negative_count == 0:
            comment = "舆情偏正面"
        return negative_count, positive_count, comment
    @staticmethod
    def _benchmark_adjust(indicators: FundIndicators, benchmark_data: Dict[str, Any]) -> (int, List[str]):
        """比较基金1年收益与基准走势的1年收益"""
        delta = 0
        tags: List[str] = []
        fund_ret = indicators.ret_1y
        bench_trend = benchmark_data.get("benchmark_trend") if isinstance(benchmark_data, dict) else None
        bench_ret = None
        if bench_trend and isinstance(bench_trend, list) and len(bench_trend) > 250:
            try:
                start = bench_trend[-252][1]
                end = bench_trend[-1][1]
                if start:
                    bench_ret = (end - start) / start * 100
            except Exception:
                bench_ret = None
        if fund_ret is not None and bench_ret is not None:
            indicators.benchmark_ret_1y = bench_ret
            diff = fund_ret - bench_ret
            if diff < BENCHMARK_LAG:
                delta -= BENCHMARK_PENALTY
                tags.append("跑输基准")
            elif diff > BENCHMARK_LEAD:
                delta += BENCHMARK_BONUS
                tags.append("跑赢基准")
        return delta, tags

    @staticmethod
    def _concentration_adjust(asset_allocation: Dict[str, Any]) -> (int, List[str]):
        """粗略评估集中度"""
        if not asset_allocation or not isinstance(asset_allocation, dict):
            return 0, []
        series = asset_allocation.get("series") or []
        if not series:
            return 0, []
        max_weight = 0.0
        for s in series:
            data = s.get("data") if isinstance(s, dict) else None
            if data and isinstance(data, list) and data[-1] is not None:
                try:
                    val = float(data[-1])
                    if val > max_weight:
                        max_weight = val
                except Exception:
                    pass
        if max_weight >= CONCENTRATION_THRESHOLD * 100:  # data likely in percent
            return -CONCENTRATION_PENALTY, ["资产集中度较高"]
        return 0, []

    def get_fund_health_report_impl(self, fund_code: str, days_for_news: int = 30) -> Dict[str, Any]:
        try:
            overview_tools = FundOverviewTools()
            news_tools = FundNewsTools()
            overview = overview_tools.get_fund_overview_impl(fund_code)
            if not overview.get("success"):
                return overview
            indicators_dict = overview.get("indicators", {})
            indicators = FundIndicators(
                code=fund_code,
                ret_1m=indicators_dict.get("ret_1m"),
                ret_3m=indicators_dict.get("ret_3m"),
                ret_6m=indicators_dict.get("ret_6m"),
                ret_1y=indicators_dict.get("ret_1y"),
                vol_1y=indicators_dict.get("vol_1y") or indicators_dict.get("annualized_volatility"),
                maxdd_1y=indicators_dict.get("maxdd_1y") or indicators_dict.get("max_drawdown"),
                raw=indicators_dict,
            )

            score, risk_level, tags = self._assess_risk(indicators)
            news_result = news_tools.get_fund_news_list_impl(fund_code, num=20, cluster_method="none")
            news_items = news_result.get("top_items", []) if news_result.get("success") else []
            neg_count, pos_count, news_comment = self._news_sentiment(news_items)
            if neg_count >= 3:
                score -= NEWS_NEG_PENALTY
                tags.append("舆情偏谨慎")
            elif pos_count >= 2 and neg_count == 0:
                score += 3
                tags.append("舆情偏正面")
            bench_delta, bench_tags = self._benchmark_adjust(indicators, overview.get("benchmark") or {})
            score += bench_delta
            tags.extend(bench_tags)
            alloc_delta, alloc_tags = self._concentration_adjust(overview.get("asset_allocation") or {})
            score += alloc_delta
            tags.extend(alloc_tags)
            performance_comment = "收益与风险指标已汇总于 indicators 字段，可供参考。"
            structure_comment = "资产配置见 asset_allocation，可关注股票/债券占比与集中度。"
            summary = f"综合得分 {score}，风险水平 {risk_level}。{news_comment}"
            report = FundHealthReport(
                code=fund_code,
                score=max(score, 0),
                risk_level=risk_level,
                tags=list(set(tags)),
                performance_comment=performance_comment,
                structure_comment=structure_comment,
                news_comment=news_comment,
                summary=summary,
                indicators=indicators,
            )
            return {
                "success": True,
                "fund_code": fund_code,
                "overview": overview,
                "health_report": report.to_dict(),
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "HEALTH_ERROR",
                    "message": f"获取基金健康报告失败: {str(e)}",
                },
            }