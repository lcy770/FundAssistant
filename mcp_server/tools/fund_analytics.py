"""
基金分析工具
提供基金指标计算和分析功能。
"""
import json
from typing import Dict, Any, Optional

try:
    from fastmcp import FastMCP
except Exception:
    class FastMCP:
        ...
class FundAnalyticsTools:
    """基金分析工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        """
        初始化基金分析工具
        Args:
            mcp: FastMCP实例
        """
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)

    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def compute_fund_metrics(fund_code: str) -> str:
            """计算基金风险收益指标
            Args:
                fund_code: 基金代码
            Returns:
                JSON格式的基金风险收益指标
            """
            result = tools_instance.compute_fund_metrics_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)
    def compute_fund_metrics_impl(self, fund_code: str) -> Dict[str, Any]:
        """计算基金风险收益指标
        Args:
            fund_code: 基金代码
        Returns:
            包含计算指标的字典：
            - period_returns: 各期收益率
            - risk_metrics: 风险指标
        """
        try:
            from services.fetch_nav_and_ac import fetch_nav_and_ac_data
            from services.compute_metrics import compute_returns, compute_vol_maxdd
            nav_data = fetch_nav_and_ac_data(fund_code)
            nav_trend = nav_data.get("Data_netWorthTrend", [])
            if not nav_trend or len(nav_trend) < 2:
                return {
                    "success": False,
                    "error": {
                        "code": "INSUFFICIENT_DATA",
                        "message": "净值数据不足，无法计算指标"
                    }
                }
            period_returns = compute_returns(nav_trend)
            risk_metrics_raw = compute_vol_maxdd(nav_trend)
            risk_metrics = {
                "annualized_volatility": risk_metrics_raw.get("vol_ann"),
                "max_drawdown": risk_metrics_raw.get("max_drawdown"),
                "vol_ann": risk_metrics_raw.get("vol_ann"),
            }
            return {
                "success": True,
                "fund_code": fund_code,
                "period_returns": period_returns,
                "risk_metrics": risk_metrics,
                "data_points": len(nav_trend)
            }
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入所需模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "COMPUTE_ERROR",
                    "message": f"计算基金指标失败: {str(e)}"
                }
            }