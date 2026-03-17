"""
基金净值数据工具
"""
import json
from datetime import datetime, UTC
from typing import Dict, Any, Optional
from fastmcp import FastMCP
class FundNavTools:
    """基金净值数据工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def get_fund_nav(fund_code: str, include_history: bool = False) -> str:
            result = tools_instance.get_fund_nav_impl(fund_code, include_history)
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def _ts_to_date(ms: int) -> str:
        """将时间戳（毫秒）转换为日期字符串"""
        return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")
    @staticmethod
    def get_fund_nav_impl(fund_code: str, include_history: bool = False) -> Dict[str, Any]:
        try:
            from services.fetch_nav_and_ac import fetch_nav_and_ac_data
            nav_data = fetch_nav_and_ac_data(fund_code)
            nav_trend = nav_data.get("Data_netWorthTrend", [])
            ac_trend = nav_data.get("Data_ACWorthTrend", [])
            latest_nav_item = nav_trend[-1] if nav_trend else None
            latest_nav = latest_nav_item.get('y') if isinstance(latest_nav_item, dict) else None
            latest_date = FundNavTools._ts_to_date(latest_nav_item.get('x')) if latest_nav_item and isinstance(latest_nav_item, dict) else None
            latest_ac_item = ac_trend[-1] if ac_trend else None
            latest_acc_nav = latest_ac_item[1] if isinstance(latest_ac_item, list) and len(latest_ac_item) > 1 else None
            result = {
                "success": True,
                "fund_code": fund_code,
                "latest_nav": latest_nav,
                "latest_date": latest_date,
                "latest_acc_nav": latest_acc_nav,
            }
            if include_history:
                nav_history = []
                for item in nav_trend:
                    if isinstance(item, dict):
                        nav_history.append({
                            "date": FundNavTools._ts_to_date(item.get('x', 0)),
                            "nav": item.get('y'),
                            "equity_return": item.get('equityReturn', 0),
                            "unit_money": item.get('unitMoney', '')
                        })
                acc_nav_history = []
                for item in ac_trend:
                    if isinstance(item, list) and len(item) >= 2:
                        acc_nav_history.append({
                            "date": FundNavTools._ts_to_date(item[0]),
                            "acc_nav": item[1]
                        })
                result["nav_trend"] = nav_history
                result["acc_nav_trend"] = acc_nav_history
                result["total_points"] = len(nav_history)
            return result
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入common_fetch模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金净值数据失败: {str(e)}"
                }
            }