"""
基金新闻工具
"""
import json
from typing import Dict, Any, Optional

try:
    from fastmcp import FastMCP
except Exception:
    class FastMCP:
        ...
class FundNewsTools:
    """基金新闻工具类"""
    def __init__(self, mcp: Optional[FastMCP] = None):
        self.mcp = mcp
        if mcp:
            self._register_tools(mcp)
    def _register_tools(self, mcp: FastMCP):
        """注册工具到 FastMCP实例"""
        tools_instance = self
        @mcp.tool()
        async def get_fund_news_list(
            fund_code: str,
            keywords: str = "",
            num: int = 50,
            page: int = 1,
            cluster_method: str = "auto"
        ) -> str:
            result = tools_instance.get_fund_news_list_impl(
                fund_code=fund_code,
                keywords=keywords,
                num=num,
                page=page,
                cluster_method=cluster_method
            )
            return json.dumps(result, ensure_ascii=False, indent=2)
        @mcp.tool()
        async def get_news_content(url: str, timeout: int = 15) -> str:
            result = tools_instance.get_news_content_impl(url, timeout)
            return json.dumps(result, ensure_ascii=False, indent=2)
        @mcp.tool()
        async def get_fund_news_with_content(
            fund_code: str,
            num: int = 20,
            fetch_content: bool = False,
            timeout: int = 15
        ) -> str:
            result = tools_instance.get_fund_news_with_content_impl(
                fund_code=fund_code,
                num=num,
                fetch_content=fetch_content,
                timeout=timeout
            )
            return json.dumps(result, ensure_ascii=False, indent=2)
    @staticmethod
    def get_fund_news_list_impl(
            fund_code: str,
        keywords: str = "",
        num: int = 50,
        page: int = 1,
        cluster_method: str = "auto",
        topn_cluster: int = 200,
        model_name: str = "paraphrase-multilingual-MiniLM-L12-v2",
    ) -> Dict[str, Any]:
        try:
            from services.fetch_news_from_feeds import get_fund_news_list
            news_data = get_fund_news_list(
                code=fund_code,
                keywords=keywords,
                num=num,
                page=page,
                cluster_method=cluster_method,
                topn_cluster=topn_cluster,
                model_name=model_name,
            )
            return {
                "success": True,
                "fund_code": fund_code,
                **news_data
            }
        except ImportError as e:
            return {
                "success": False,
                "error": {
                    "code": "IMPORT_ERROR",
                    "message": f"无法导入fetch_news_from_feeds模块: {str(e)}"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金新闻列表失败: {str(e)}"
                }
            }
    @staticmethod
    def get_news_content_impl(url: str, timeout: int = 15) -> Dict[str, Any]:
        try:
            from services.fetch_news_content import fetch_news_content
            result = fetch_news_content(url, timeout=timeout)
            return result
        except ImportError as e:
            return {
                "success": False,
                "url": url,
                "error": f"无法导入fetch_news_content模块: {str(e)}"
            }
        except Exception as e:
            return {
                "success": False,
                "url": url,
                "error": f"获取新闻内容失败: {str(e)}"
            }
    def get_fund_news_with_content_impl(
        self,
        fund_code: str,
        num: int = 20,
        fetch_content: bool = False,
        timeout: int = 15,
        cluster_method: str = "auto"
    ) -> Dict[str, Any]:
        try:
            news_list_result = self.get_fund_news_list_impl(
                fund_code,
                num=num,
                cluster_method=cluster_method,
            )
            if not news_list_result.get("success"):
                return news_list_result
            urls = []
            for item in news_list_result.get("top_items", []):
                if "url" in item:
                    urls.append(item["url"])
            result = {
                "success": True,
                "fund_code": fund_code,
                "news_list": news_list_result.get("top_items", []),
                "total": len(urls)
            }
            if fetch_content and urls:
                from services.fetch_news_content import fetch_news_batch
                content_results = fetch_news_batch(urls, max_workers=5)
                result["news_content"] = content_results
                result["content_success"] = sum(1 for r in content_results if r.get("success"))
                result["content_failed"] = len(content_results) - result["content_success"]
            return result
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "FETCH_ERROR",
                    "message": f"获取基金新闻及内容失败: {str(e)}"
                }
            }