from __future__ import annotations
import math
from typing import Dict, List
try:
    from .common_fetch import extract_var, fetch_js
except ImportError:
    from common_fetch import extract_var, fetch_js
def compute_returns(nav: List[Dict]) -> Dict[str, float]:
    def pct(a, b):
        return (b - a) / a * 100 if a else 0
    res = {}
    if len(nav) >= 2:
        res["1d"] = pct(nav[-2]["y"], nav[-1]["y"])
    for days, key in [(30, "1m"), (90, "3m"), (180, "6m"), (365, "1y")]:
        if len(nav) > days:
            res[key] = pct(nav[-1 - days]["y"], nav[-1]["y"])
    return res

def compute_vol_maxdd(nav: List[Dict]) -> Dict[str, float]:
    vals = [row["y"] for row in nav]
    rets = []
    for i in range(1, len(vals)):
        if vals[i - 1]:
            rets.append((vals[i] - vals[i - 1]) / vals[i - 1])
    vol = (math.sqrt(252) * (sum((r - (sum(rets) / len(rets))) ** 2 for r in rets) / len(rets)) ** 0.5) if rets else 0
    peak = vals[0] if vals else 0
    maxdd = 0
    for v in vals:
        if v > peak:
            peak = v
        dd = (v - peak) / peak if peak else 0
        if dd < maxdd:
            maxdd = dd

    return {"vol_ann": vol * 100, "max_drawdown": maxdd * 100}

def main() -> None:
    code = "010057"
    js_text = fetch_js(code)
    nav_trend = extract_var(js_text, "Data_netWorthTrend")

    returns = compute_returns(nav_trend)
    risk = compute_vol_maxdd(nav_trend)
    print("period returns (%):", returns)
    print("risk metrics (%):", risk)


if __name__ == "__main__":
    main()

