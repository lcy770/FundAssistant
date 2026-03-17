"""
基金持仓数据工具
"""
import json
from typing import Dict, Any, Optional

from fastmcp import FastMCP

class FundHoldingsTools:
    """基金持仓数据工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def get_fund_asset_allocation(fund_code: str) -> str:
            result = tools_instance.get_fund_asset_allocation_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)
        @mcp.tool()
        async def get_fund_stock_codes(fund_code: str) -> str:
            result = tools_instance.get_fund_stock_codes_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def get_fund_asset_allocation_impl(fund_code: str) -> Dict[str, Any]:
        try:
            from services.fetch_asset_position import fetch_asset_allocation_data
            data = fetch_asset_allocation_data(fund_code)
            result = {
                "success": True,
                "fund_code": fund_code,
                "asset_allocation": data.get("Data_assetAllocation"),
                "stock_positions": data.get("Data_fundSharesPositions"),
                "Data_assetAllocation": data.get("Data_assetAllocation"),
                "Data_fundSharesPositions": data.get("Data_fundSharesPositions"),
            }
            return result
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入fetch_asset_position模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金资产配置数据失败: {str(e)}"
                }
            }
    def get_fund_stock_codes_impl(self, fund_code: str) -> Dict[str, Any]:
        try:
            import re
            from services.common_fetch import fetch_js
            
            js_text = fetch_js(fund_code)
            stock_codes = []
            m = re.search(r'var\s+stockCodes\s*=\s*(.+?);', js_text)
            if m:
                try:
                    stock_codes = json.loads(m.group(1).strip())
                except (json.JSONDecodeError, ValueError):
                    pass
            stock_codes_new = []
            m = re.search(r'var\s+stockCodesNew\s*=\s*(.+?);', js_text)
            if m:
                try:
                    stock_codes_new = json.loads(m.group(1).strip())
                except (json.JSONDecodeError, ValueError):
                    pass
            zq_codes = None
            m = re.search(r'var\s+zqCodes\s*=\s*(.+?);', js_text)
            if m:
                zq_codes = m.group(1).strip().strip('"')
            zq_codes_new = None
            m = re.search(r'var\s+zqCodesNew\s*=\s*(.+?);', js_text)
            if m:
                zq_codes_new = m.group(1).strip().strip('"')
            return {
                "success": True,
                "fund_code": fund_code,
                "stockCodes": stock_codes,
                "stockCodesNew": stock_codes_new,
                "zqCodes": zq_codes,
                "zqCodesNew": zq_codes_new,
            }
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
                    "message": f"获取基金股票代码失败: {str(e)}"
                }
            }