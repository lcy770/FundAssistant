"""
基金基准数据工具
"""
import json
from typing import Dict, Any, Optional
from fastmcp import FastMCP
class FundBenchmarkTools:
    """基金基准数据工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def get_fund_benchmark(fund_code: str) -> str:
            result = tools_instance.get_fund_benchmark_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def get_fund_benchmark_impl(fund_code: str) -> Dict[str, Any]:
        try:
            from services.fetch_benchmark import fetch_benchmark_data
            data = fetch_benchmark_data(fund_code)
            return {
                "success": True,
                "fund_code": fund_code,
                "benchmark_trend": data.get("benchmark_trend"),
                "benchmark_name": data.get("benchmark_name"),
                "source": data.get("source"),
            }
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入fetch_benchmark模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金基准数据失败: {str(e)}"
                }
            }