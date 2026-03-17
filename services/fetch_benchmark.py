"""
基金基准数据获取模块
"""
from datetime import datetime, UTC
from typing import Dict, Any, Optional, List

import json
try:
    from .common_fetch import extract_var, fetch_js
except ImportError:
    from common_fetch import extract_var, fetch_js
def ts_to_date(ms: int) -> str:
    """将时间戳转换为日期字符串"""
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")
def fetch_benchmark_data(fund_code: str) -> Dict[str, Any]:
    js_text = fetch_js(fund_code)
    benchmark = None
    benchmark_name = None
    source = None
    try:
        benchmark = extract_var(js_text, "Data_benchmarkTrend")
        source = "Data_benchmarkTrend"
        benchmark_name = "基准走势"
    except (RuntimeError, json.JSONDecodeError, KeyError):
        pass
    if benchmark is None:
        try:
            grand = extract_var(js_text, "Data_grandTotal")
            hs300 = next((s for s in grand if s.get("name") == "沪深300"), None)
            peer = next((s for s in grand if s.get("name") == "同类平均"), None)
            if hs300:
                benchmark = hs300.get("data", [])
                benchmark_name = "沪深300"
                source = "Data_grandTotal-沪深300"
            elif peer:
                benchmark = peer.get("data", [])
                benchmark_name = "同类平均"
                source = "Data_grandTotal-同类平均"
        except (RuntimeError, json.JSONDecodeError, KeyError, AttributeError, StopIteration):
            pass
    
    return {
        "benchmark_trend": benchmark,
        "benchmark_name": benchmark_name,
        "source": source
    }
def main() -> None:
    """测试函数"""
    code = "010057"
    data = fetch_benchmark_data(code)
    benchmark = data["benchmark_trend"]
    source = data["source"]
    if not benchmark:
        print("benchmark data unavailable in both Data_benchmarkTrend and Data_grandTotal")
        return
    print(f"benchmark source: {source}, count={len(benchmark)}")
    if benchmark:
        first = benchmark[0]
        last = benchmark[-1]
        print("first:", first[0], ts_to_date(first[0]), first[1])
        print("last :", last[0], ts_to_date(last[0]), last[1])
if __name__ == "__main__":
    main()

