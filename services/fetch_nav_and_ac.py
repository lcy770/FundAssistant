"""
基金净值和累计净值数据获取模块
"""
from datetime import datetime, UTC
from typing import Dict, Any, List, Optional

try:
    from .common_fetch import extract_var, fetch_js
except ImportError:
    from common_fetch import extract_var, fetch_js
def ts_to_date(ms: int) -> str:
    """将时间戳（毫秒）转换为日期字符串"""
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")
def fetch_nav_and_ac_data(fund_code: str) -> Dict[str, Any]:
    js_text = fetch_js(fund_code)
    nav_trend = extract_var(js_text, "Data_netWorthTrend")
    ac_trend = extract_var(js_text, "Data_ACWorthTrend")
    
    return {
        "Data_netWorthTrend": nav_trend,
        "Data_ACWorthTrend": ac_trend
    }
def main() -> None:
    """测试函数"""
    code = "010057"
    data = fetch_nav_and_ac_data(code)
    nav_trend = data["Data_netWorthTrend"]
    ac_trend = data["Data_ACWorthTrend"]
    latest = nav_trend[-1]
    print(f"Data_netWorthTrend count={len(nav_trend)}")
    print(f"latest nav={latest.get('y')}, date={ts_to_date(latest.get('x'))}")
    ac_latest = ac_trend[-1]
    print(f"Data_ACWorthTrend count={len(ac_trend)}")
    print(f"latest acc_nav={ac_latest[1]}, date={ts_to_date(ac_latest[0])}")


if __name__ == "__main__":
    main()

