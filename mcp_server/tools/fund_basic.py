"""
基金基础信息工具
"""
import json
from typing import Dict, Any, Optional
try:
    from fastmcp import FastMCP
except Exception:
    class FastMCP:
        ...
class FundBasicTools:
    """基金基础信息工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def get_fund_metadata(fund_code: str) -> str:
            result = tools_instance.get_fund_metadata_impl(fund_code)
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def get_fund_metadata_impl(fund_code: str) -> Dict[str, Any]:
        try:
            from services.fetch_metadata import fetch_fund_metadata
            metadata_raw = fetch_fund_metadata(fund_code)
            metadata_friendly = {}
            key_mapping = {
                "fS_name": "fund_name",
                "fS_code": "fund_code_internal",
                "fund_sourceRate": "purchase_rate",
                "fund_Rate": "redemption_rate",
                "fund_minsg": "min_purchase_amount",
                "syl_1n": "return_1n",
                "syl_6y": "return_6y",
                "syl_3y": "return_3y",
                "syl_1y": "return_1y",
            }
            for old_key, new_key in key_mapping.items():
                if old_key in metadata_raw:
                    metadata_friendly[new_key] = metadata_raw[old_key]

            metadata_friendly.update(metadata_raw)
            return {
                "success": True,
                "fund_code": fund_code,
                "metadata": metadata_friendly
            }
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入fetch_metadata模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金元数据失败: {str(e)}"
                }
            }