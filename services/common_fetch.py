import json
import re
from typing import Any

import requests
def fetch_js(code: str) -> str:
    url = f"https://fund.eastmoney.com/pingzhongdata/{code}.js"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.text
def extract_var(js_text: str, var_name: str) -> Any:
    m = re.search(
        rf"var\s+{re.escape(var_name)}\s*=\s*(\{{[\s\S]*?\}}|\[[\s\S]*?\]);",
        js_text,
        re.MULTILINE,
    )
    if not m:
        raise RuntimeError(f"变量 {var_name} 未找到")
    return json.loads(m.group(1))

