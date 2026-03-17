import json
import re
import sys
from typing import Dict, Any, Optional

try:
    from .common_fetch import fetch_js, extract_var
except ImportError:
    from common_fetch import fetch_js, extract_var
def extract_scalar(js_text: str, name: str) -> Optional[str]:
    m = re.search(rf'var\s+{name}\s*=\s*"([^"]*)"', js_text)
    return m.group(1) if m else None

def extract_manager(js_text: str) -> Optional[Any]:
    try:
        return extract_var(js_text, "Data_currentFundManager")
    except (RuntimeError, json.JSONDecodeError, KeyError):
        pass
    m = re.search(r"Data_currentFundManager\s*=\s*(\[[\s\S]*?\])\s*;", js_text)
    if not m:
        return None
    raw = m.group(1)
    raw = re.sub(r"/\*[\s\S]*?\*/", "", raw)
    raw = re.sub(r",\s*([}\]])", r"\1", raw)
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None
def fetch_fund_metadata(code: str) -> Dict[str, Any]:
    js_text = fetch_js(code)
    data: Dict[str, Any] = {}
    for name in [
        "fS_name",
        "fS_code",
        "fund_sourceRate",
        "fund_Rate",
        "fund_minsg",
        "syl_1n",
        "syl_6y",
        "syl_3y",
        "syl_1y",
    ]:
        val = extract_scalar(js_text, name)
        if val is not None:
            data[name] = val
    for name in ["stockCodes", "zqCodes", "stockCodesNew", "zqCodesNew"]:
        m = re.search(rf"var\s+{name}\s*=\s*(.+?);", js_text)
        if m:
            data[name] = m.group(1).strip()
    for block in [
        "Data_holderStructure",
        "Data_assetAllocation",
        "Data_performanceEvaluation",
        "Data_fluctuationScale",
        "Data_buySedemption",
        "Data_fundSharesPositions",
    ]:
        try:
            data[block] = extract_var(js_text, block)
        except (RuntimeError, json.JSONDecodeError, KeyError):
            pass
    manager = extract_manager(js_text)
    if manager is not None:
        data["Data_currentFundManager"] = manager

    return data
def main() -> None:
    code = sys.argv[1] if len(sys.argv) > 1 else "010057"
    data = fetch_fund_metadata(code)
    print(json.dumps(data, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()

