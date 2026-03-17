import json
import re
from typing import List, Optional, Dict
import requests
from fastmcp import FastMCP
from .tools.fund_basic import FundBasicTools
from .tools.fund_nav import FundNavTools
from .tools.fund_holdings import FundHoldingsTools
from .tools.fund_benchmark import FundBenchmarkTools
from .tools.fund_news import FundNewsTools
from .tools.fund_analytics import FundAnalyticsTools
from .tools.fund_overview import FundOverviewTools
from .tools.fund_health import FundHealthTools
from .utils.date_parser import DateParser
from .utils.errors import MCPError
#创建FastMCP 2.0应用
mcp = FastMCP('trend radar-news')
#全局工具实例
_tools_instances = {}
def _get_tools(project_root: Optional[str] = None):
    """获取或创建工具实例"""
    if not _tools_instances:
        #基金相关工具（传入mcp实例以注册工具）
        _tools_instances['fund_basic'] = FundBasicTools(mcp)
        _tools_instances['fund_nav'] = FundNavTools(mcp)
        _tools_instances['fund_holdings'] = FundHoldingsTools(mcp)
        _tools_instances['fund_benchmark'] = FundBenchmarkTools(mcp)
        _tools_instances['fund_news'] = FundNewsTools(mcp)
        _tools_instances['fund_analytics'] = FundAnalyticsTools(mcp)
        _tools_instances['fund_overview'] = FundOverviewTools(mcp)
        _tools_instances['fund_health'] = FundHealthTools(mcp)
    return _tools_instances
@mcp.tool
async def resolve_date_range(
    expression: str
) -> str:
    try:
        result = DateParser.resolve_date_range_expression(expression)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except MCPError as e:
        return json.dumps({
            "success": False,
            "error": e.to_dict()
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": str(e)
            }
        }, ensure_ascii=False, indent=2)
def _fetch_f10_news(code: str, limit: int = 30) -> List[Dict]:
    """从 F10 新闻接口获取基金相关新闻"""
    url = "https://api.fund.eastmoney.com/f10/F10NewsApi.aspx"
    params = {"code": code, "pageIndex": 1, "pageSize": limit}
    headers = {
        "Referer": f"https://fundf10.eastmoney.com/jbgk_{code}.html",
        "User-Agent": "Mozilla/5.0",
    }
    resp = requests.get(url, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    txt = resp.text
    m = re.search(r"\{.*}", txt, re.S)
    data = json.loads(m.group(0) if m else txt)
    items = []
    for it in data.get("Data") or []:
        if not it:
            continue
        items.append(
            {
                "title": it.get("Title"),
                "url": it.get("Url"),
                "date": it.get("ShowDate"),
            }
        )
    return items
def _fetch_search_news(keyword: str, limit: int = 30) -> List[Dict]:
    url = "https://searchapi.eastmoney.com/api/article/ArticleSearchList"
    params = {
        "keywords": keyword,
        "pageindex": 1,
        "pagesize": limit,
        "sort": 1,
        "type": ["cmsArticleWebOld"],
    }
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    items = []
    for it in data.get("data", {}).get("list", []) or []:
        items.append(
            {
                "title": it.get("title"),
                "url": it.get("url"),
                "date": it.get("showtime"),
            }
        )
    return items
@mcp.tool
async def fetch_fund_news(
    fund_code: str,
    fund_name: Optional[str] = "",
    limit: int = 20
) -> str:
    try:
        items = _fetch_f10_news(fund_code, limit=limit)
        if not items:
            kw = fund_name or fund_code
            items = _fetch_search_news(kw, limit=limit)
        return json.dumps(
            {"success": True, "count": len(items), "items": items},
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
        return json.dumps(
            {"success": False, "error": str(e)},
            ensure_ascii=False,
            indent=2,
        )
def run_server(
    project_root: Optional[str] = None,
    transport: str = 'stdio',
    host: str = '0.0.0.0',
    port: int = 3333
):
    _get_tools(project_root)

    print()
    print("=" * 60)
    print("  TrendRadar MCP Server - FastMCP 2.0")
    print("=" * 60)
    print(f"  传输模式: {transport.upper()}")
    if transport == 'stdio':
        print("  协议: MCP over stdio (标准输入输出)")
        print("  说明: 通过标准输入输出与 MCP 客户端通信")
    elif transport == 'http':
        print(f"  协议: MCP over HTTP (生产环境)")
        print(f"  服务器监听: {host}:{port}")

    if project_root:
        print(f"  项目目录: {project_root}")
    else:
        print("  项目目录: 当前目录")
    print()
    print("  已注册的工具:")
    print("    === 日期解析工具 ===")
    print("    0. resolve_date_range       - 解析自然语言日期为标准格式")
    print()
    print("    === 基金新闻工具 ===")
    print("    1. fetch_fund_news          - 获取基金相关新闻/公告")
    print()
    print("    === 基金基础信息工具 ===")
    print("    2. get_fund_metadata        - 获取基金元数据（名称、费率、收益率、基金经理等）")
    print("    3. get_fund_nav             - 获取基金净值数据（支持历史数据）")
    print("    4. get_fund_asset_allocation - 获取基金资产配置数据")
    print("    5. get_fund_stock_codes     - 获取基金持仓股票代码")
    print("    6. get_fund_benchmark       - 获取基金业绩比较基准数据")
    print()
    print("    === 基金新闻工具 ===")
    print("    7. get_fund_news_list       - 获取基金相关新闻列表（关键词匹配、聚类）")
    print("    8. get_news_content         - 获取新闻正文内容")
    print("    9. get_fund_news_with_content - 获取基金新闻列表并可选获取正文内容")
    print()
    print("    === 基金分析工具 ===")
    print("    10. compute_fund_metrics     - 计算基金风险收益指标")
    print("    11. get_fund_overview        - 获取基金概览（聚合元数据、净值、指标、基准、持仓）")
    print("    12. get_fund_health_report   - 获取基金健康报告（聚合多维度指标）")
    print("=" * 60)
    print()

    if transport == 'stdio':
        mcp.run(transport='stdio')
    elif transport == 'http':
        mcp.run(
            transport='http',
            host=host,
            port=port,
            path='/mcp'
        )
    else:
        raise ValueError(f"不支持的传输模式: {transport}")
if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(
        description='TrendRadar MCP Server - 新闻热点聚合 MCP 工具服务器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
详细配置教程请查看: README-Cherry-Studio.md
        """
    )
    parser.add_argument(
        '--transport',
        choices=['stdio', 'http'],
        default='stdio',
        help='传输模式：stdio (默认) 或 http (生产环境)'
    )
    parser.add_argument(
        '--host',
        default='0.0.0.0',
        help='HTTP模式的监听地址，默认 0.0.0.0'
    )
    parser.add_argument(
        '--port',
        type=int,
        default=3333,
        help='HTTP模式的监听端口，默认 3333'
    )
    parser.add_argument(
        '--project-root',
        help='项目根目录路径'
    )
    args = parser.parse_args()
    run_server(
        project_root=args.project_root,
        transport=args.transport,
        host=args.host,
        port=args.port
    )