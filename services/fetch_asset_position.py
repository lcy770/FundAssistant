"""
基金资产配置和持仓数据获取模块
"""
from typing import Dict, Any, Optional
try:
    from .common_fetch import extract_var, fetch_js
except ImportError:
    from common_fetch import extract_var, fetch_js
def fetch_asset_allocation_data(fund_code: str) -> Dict[str, Any]:
    js_text = fetch_js(fund_code)
    asset_allocation = None
    fund_shares_positions = None
    try:
        asset_allocation = extract_var(js_text, "Data_assetAllocation")
    except (RuntimeError, ValueError, KeyError):
        pass
    try:
        fund_shares_positions = extract_var(js_text, "Data_fundSharesPositions")
    except (RuntimeError, ValueError, KeyError):
        pass
    return {
        "Data_assetAllocation": asset_allocation,
        "Data_fundSharesPositions": fund_shares_positions
    }
def main() -> None:
    """测试函数"""
    code = "010057"
    data = fetch_asset_allocation_data(code)
    asset_alloc = data["Data_assetAllocation"]
    shares = data["Data_fundSharesPositions"]
    if asset_alloc:
        print(f"Data_assetAllocation items={len(asset_alloc)}")
        print("sample:", asset_alloc[-1])
    else:
        print("assetAllocation missing")
    
    if shares:
        print(f"Data_fundSharesPositions items={len(shares)}")
        print("sample:", shares[-1])
    else:
        print("fundSharesPositions missing")
if __name__ == "__main__":
    main()
