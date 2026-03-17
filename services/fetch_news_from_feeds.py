
import argparse
import json
import math
import os
import re
import sys
import time
from typing import Dict, List, Optional, Any

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("KERAS_BACKEND", "torch")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

import numpy as np
try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None

try:
    import hdbscan
except ImportError:
    hdbscan = None

try:
    from sklearn.cluster import MiniBatchKMeans
except ImportError:
    MiniBatchKMeans = None

def cosine(v1: np.ndarray, v2: np.ndarray) -> float:
    denom = (np.linalg.norm(v1) * np.linalg.norm(v2))
    if denom == 0:
        return 0.0
    return float(np.dot(v1, v2) / denom)

import requests

try:
    try:
        from .fetch_metadata import fetch_fund_metadata
    except ImportError:
        from fetch_metadata import fetch_fund_metadata
except ImportError:
    fetch_fund_metadata = None

UA = {"User-Agent": "Mozilla/5.0"}


try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

STOPWORDS = {
    "的",
    "了",
    "在",
    "是",
    "和",
    "对",
    "与",
    "及",
    "为",
    "月",
    "日",
    "年",
    "公司",
    "集团",
    "股份",
    "有限",
    "今日",
    "最新",
    "发布",
    "公告",
    "快讯",
    "报告",
    "数据",
    "市场",
    "投资",
    "基金",
}

FIXED_KEYWORDS = ["行情", "基金", "A股", "政策", "企业"]


def fetch_sina(num: int = 50, page: int = 1, lid: int = 2516) -> List[Dict]:
    url = f"https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid={lid}&k=&num={num}&page={page}&r={int(time.time() * 1000)}"
    resp = requests.get(url, headers=UA, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    items = []
    for it in data.get("result", {}).get("data", []) or []:
        title = it.get("title")
        href = it.get("url")
        ctime = it.get("ctime")
        if title and href:
            items.append({"title": title, "url": href, "time": ctime, "src": f"sina_{lid}"})
    return items
def fetch_xinhua(num: int = 50, page: int = 1) -> List[Dict]:
    url = f"http://qc.wa.news.cn/nodeart/list?nid=11147664&pgnum={page}&cnt={num}&tp=1&orderby=1"
    resp = requests.get(url, headers=UA, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    items = []
    for it in data.get("data", {}).get("list", []) or []:
        title = it.get("Title")
        href = it.get("LinkUrl")
        ptime = it.get("PubTime")
        if title and href:
            items.append({"title": title, "url": href, "time": ptime, "src": "xinhua"})
    return items
def collect_keywords(args) -> List[str]:
    kws = []
    for v in [args.keywords, args.code, args.name, args.company, args.manager, args.benchmark, args.macro]:
        if v:
            kws.extend([s.strip() for s in v.split(",") if s.strip()])
    for v in [args.stocks, args.industries]:
        if v:
            kws.extend([s.strip() for s in v.split(",") if s.strip()])
    seen = set()
    uniq = []
    for k in kws:
        if "http" in k.lower():
            continue
        if len(k) > 20:
            continue
        if k not in seen:
            seen.add(k)
            uniq.append(k)
    return uniq

def extract_dynamic_keywords(
    items: List[Dict],
    base_keywords: List[str],
    model: Optional["SentenceTransformer"],
    profile_vec: Optional[np.ndarray],
    top_k: int = 15,
    min_freq: int = 2,
    sim_thresh: float = 0.25,
) -> List[str]:
    counter = {}
    base_set = set(base_keywords)
    for it in items:
        title = it.get("title", "")
        for t in tokenize(title):
            if t in base_set or t in STOPWORDS:
                continue
            if len(t) > 10:
                continue
            if t.isdigit():
                continue
            if " " in t:
                continue
            counter[t] = counter.get(t, 0) + 1
    sorted_tokens = sorted(counter.items(), key=lambda x: x[1], reverse=True)
    tokens = [tok for tok, cnt in sorted_tokens if cnt >= min_freq]

    if model is not None and profile_vec is not None and tokens:
        vecs = model.encode(tokens, normalize_embeddings=True)
        filtered = []
        for tok, v in zip(tokens, vecs):
            if cosine(v, profile_vec) >= sim_thresh:
                filtered.append(tok)
        tokens = filtered
    return tokens[:top_k]

def filter_by_keywords(items: List[Dict], keywords: List[str]) -> List[Dict]:
    if not keywords:
        return items
    matched = []
    for it in items:
        title = it.get("title", "")
        hits = [k for k in keywords if k in title]
        if hits:
            it = dict(it)
            it["keyword_hits"] = hits
            matched.append(it)
    return matched


def score_relevance(
    item: Dict,
    groups: Dict[str, List[str]],
    weights: Dict[str, float],
    profile_vec: Optional[np.ndarray],
    model: Optional["SentenceTransformer"],
) -> float:

    title = item.get("title", "")
    hits = item.get("keyword_hits", []) or []

    struct = 0.0
    for g, kws in groups.items():
        if not kws:
            continue
        if any(k in hits for k in kws):
            struct += weights.get(g, 1.0)

    max_struct = sum(weights[g] for g, kws in groups.items() if kws)
    struct_score = struct / max(1e-6, max_struct)

    semantic = 0.0
    if model is not None and profile_vec is not None:
        vec = item.get("_vec")
        if vec is not None:
            semantic = cosine(vec, profile_vec)
    alpha, beta = 0.6, 0.4
    return alpha * struct_score + beta * semantic

def tokenize(text: str) -> List[str]:
    tokens = re.split(r"[^0-9A-Za-z\u4e00-\u9fa5]+", text)
    return [t for t in tokens if t and len(t) >= 2]

def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0

def cluster_items(items: List[Dict], sim_threshold: float = 0.35) -> List[Dict]:
    clusters: List[Dict] = []
    processed = []
    for it in items:
        tokens = set(tokenize(it.get("title", "")))
        assigned = False
        for c in clusters:
            if jaccard(tokens, c["tokens"]) >= sim_threshold:
                c["items"].append(it)
                c["tokens"] |= tokens
                assigned = True
                break
        if not assigned:
            clusters.append({"rep": it.get("title", ""), "tokens": tokens, "items": [it]})
        processed.append(it)
    clusters.sort(key=lambda c: len(c["items"]), reverse=True)
    for c in clusters:
        c.pop("tokens", None)
    return clusters

def get_fund_news_list(
    code: str,
    keywords: str = "",
    num: int = 50,
    page: int = 1,
    cluster_method: str = "auto",
    topn_cluster: int = 200,
    model_name: str = "paraphrase-multilingual-MiniLM-L12-v2",
) -> Dict[str, Any]:
    name = company = manager = benchmark = ""
    stocks_str = industries_str = ""
    if fetch_fund_metadata:
        try:
            meta = fetch_fund_metadata(code)

            name = meta.get("fS_name", "").strip()

            code_from_meta = meta.get("fS_code", "").strip()
            if code_from_meta and code_from_meta != code:

                pass

            mgr_list = meta.get("Data_currentFundManager")
            manager_names = []
            if isinstance(mgr_list, list) and mgr_list:
                for mgr in mgr_list:
                    if isinstance(mgr, dict):
                        mgr_name = mgr.get("name", "").strip()
                        if mgr_name:
                            manager_names.append(mgr_name)
            manager = ",".join(manager_names) if manager_names else ""

            stock_codes = []
            stock_codes_raw = meta.get("stockCodes")
            if stock_codes_raw:
                try:
                    if isinstance(stock_codes_raw, str):
                        import json
                        stock_codes = json.loads(stock_codes_raw)
                    elif isinstance(stock_codes_raw, list):
                        stock_codes = stock_codes_raw
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass

            if not stock_codes:
                stock_codes_new = meta.get("stockCodesNew")
                if stock_codes_new:
                    try:
                        if isinstance(stock_codes_new, str):
                            import json
                            stock_codes = json.loads(stock_codes_new)
                        elif isinstance(stock_codes_new, list):
                            stock_codes = stock_codes_new
                    except (json.JSONDecodeError, ValueError, TypeError):
                        pass

            stocks_str = ",".join([str(c) for c in stock_codes[:10]]) if stock_codes else ""

            company = ""
            benchmark = ""
            industries_str = ""
        except Exception as e:
            import traceback
            print(f"Warning: Error fetching metadata: {e}", file=sys.stderr)
            traceback.print_exc()
    kws_args = argparse.Namespace(
        keywords=keywords,
        code=code,
        name=name,
        company=company,
        manager=manager,
        stocks=stocks_str,
        industries=industries_str,
        benchmark=benchmark,
        macro="",
    )
    base_keywords = collect_keywords(kws_args) + FIXED_KEYWORDS

    model = None
    profile_vec = None
    if SentenceTransformer is not None:
        try:
            model = SentenceTransformer(model_name)
            profile_parts = [f"基金代码{code}"]
            if name:
                profile_parts.append(f"基金名称{name}")
            if manager:
                profile_parts.append(f"基金经理{manager}")
            if company:
                profile_parts.append(f"基金管理人{company}")
            if benchmark:
                profile_parts.append(f"业绩基准{benchmark}")
            if stocks_str:
                profile_parts.append(f"重仓股{stocks_str}")
            profile_text = "；".join(profile_parts)
            profile_vec = model.encode([profile_text], normalize_embeddings=True)[0]
        except (ImportError, AttributeError, RuntimeError, OSError):
            model = None
            profile_vec = None

    all_items: List[Dict] = []
    for lid in [2516, 2517, 2518]:
        try:
            all_items.extend(fetch_sina(num=num, page=page, lid=lid))
        except (requests.RequestException, json.JSONDecodeError, KeyError, ValueError):
            pass
    try:
        all_items.extend(fetch_xinhua(num=num, page=page))
    except (requests.RequestException, json.JSONDecodeError, KeyError, ValueError):
        pass
    seen_urls = set()
    deduped = []
    for it in all_items:
        url = it.get("url")
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        deduped.append(it)
    all_items = deduped
    dynamic_kws = extract_dynamic_keywords(all_items, base_keywords, model, profile_vec, top_k=15, min_freq=2, sim_thresh=0.1)
    keywords = base_keywords + dynamic_kws
    primary_list = [code]
    if name:
        primary_list.append(name)
    if company:
        primary_list.append(company)
    if manager:
        primary_list.extend([s.strip() for s in manager.split(",") if s.strip()])
    holdings_list = []
    if stocks_str:
        holdings_list.extend([s.strip() for s in stocks_str.split(",") if s.strip()])

    industries_list = []
    if industries_str:
        industries_list.extend([s.strip() for s in industries_str.split(",") if s.strip()])

    groups = {
        "primary": [s.strip() for s in primary_list if s.strip()],
        "holdings": holdings_list,
        "industries": industries_list,
        "benchmark": [benchmark] if benchmark else [],
        "macro": [],
        "dynamic": dynamic_kws,
    }
    weights = {
        "primary": 3.0,
        "holdings": 2.0,
        "industries": 1.5,
        "benchmark": 1.5,
        "macro": 1.0,
        "dynamic": 0.5,
    }

    matched = filter_by_keywords(all_items, keywords)
    if len(matched) < 20:
        keep = matched[:]
        seen_urls3 = {it.get("url") for it in matched if it.get("url")}
        for it in all_items:
            u = it.get("url")
            if not u or u in seen_urls3:
                continue
            seen_urls3.add(u)
            it.setdefault("keyword_hits", [])
            keep.append(it)
            if len(keep) >= 20:
                break
        matched = keep

    def _ts(it: Dict) -> int:
        t = it.get("time")
        try:
            return int(t)
        except (ValueError, TypeError):
            return 0

    if model is None and cluster_method in ("auto", "hdbscan", "kmeans"):
        cluster_method = "jaccard"

    if model is not None and matched:
        try:
            texts = [it.get("title", "") for it in matched]
            if texts:
                vecs = model.encode(texts, normalize_embeddings=True)
                for it, v in zip(matched, vecs):
                    it["_vec"] = v
        except (AttributeError, RuntimeError, OSError):
            model = None
            profile_vec = None

    for it in matched:
        it["relevance"] = score_relevance(it, groups, weights, profile_vec, model)
    matched.sort(key=lambda x: x.get("relevance", 0), reverse=True)

    clusters = []
    top_for_cluster = matched[: topn_cluster]
    vecs = [it.get("_vec") for it in top_for_cluster if it.get("_vec") is not None]
    if vecs and (cluster_method in ("auto", "hdbscan") and hdbscan is not None):
        try:
            labels = hdbscan.HDBSCAN(metric="euclidean", min_cluster_size=3).fit_predict(np.vstack(vecs))
            clusters_map = {}
            idx = 0
            for it in top_for_cluster:
                if it.get("_vec") is None:
                    continue
                lbl = labels[idx]
                idx += 1
                if lbl == -1:
                    continue
                clusters_map.setdefault(lbl, []).append(it)
            for lbl, items_lbl in clusters_map.items():
                rep = max(items_lbl, key=lambda x: x.get("relevance", 0))
                clusters.append({"rep": rep.get("title", ""), "items": items_lbl})
        except (ValueError, AttributeError, RuntimeError):
            clusters = cluster_items(top_for_cluster, sim_threshold=0.35)
    elif vecs and cluster_method == "kmeans" and MiniBatchKMeans is not None:
        try:
            k = max(2, int(math.sqrt(len(vecs) / 2)))
            kmeans = MiniBatchKMeans(n_clusters=k, random_state=42, batch_size=64)
            labels = kmeans.fit_predict(np.vstack(vecs))
            clusters_map = {}
            idx = 0
            for it in top_for_cluster:
                if it.get("_vec") is None:
                    continue
                lbl = labels[idx]
                idx += 1
                clusters_map.setdefault(lbl, []).append(it)
            for lbl, items_lbl in clusters_map.items():
                rep = max(items_lbl, key=lambda x: x.get("relevance", 0))
                clusters.append({"rep": rep.get("title", ""), "items": items_lbl})
        except (ValueError, AttributeError, RuntimeError):
            clusters = cluster_items(top_for_cluster, sim_threshold=0.35)
    else:
        clusters = cluster_items(top_for_cluster, sim_threshold=0.35)

    clusters.sort(key=lambda c: len(c["items"]), reverse=True)
    for it in matched:
        if "_vec" in it:
            it.pop("_vec", None)

    output = {
        "summary": {
            "total_fetched": len(all_items),
            "matched": len(matched),
            "clusters": len(clusters),
            "top_keywords": keywords[:20],
            "dynamic_keywords": dynamic_kws,
            "metadata_extracted": {
                "fund_code": code,
                "fund_name": name,
                "manager": manager,
                "company": company if company else "(未找到)",
                "benchmark": benchmark if benchmark else "(未找到)",
                "holdings_count": len(holdings_list),
                "holdings": holdings_list[:10],
            },
        },
        "top_items": matched[:30],
        "clusters": [
            {
                "size": len(c["items"]),
                "rep": c["rep"],
                "items": c["items"][:10],
            }
            for c in clusters[:10]
        ],
    }
    return output
def main():
    p = argparse.ArgumentParser(description="Fetch fund-related news from Sina/Xinhua feeds with keyword filter.")
    p.add_argument("--code", required=True, help="fund code")
    p.add_argument("--keywords", default="", help="extra keywords, comma separated (optional)")
    p.add_argument("--num", type=int, default=50, help="items per feed page")
    p.add_argument("--page", type=int, default=1, help="page index for feeds")
    p.add_argument("--cluster_method", default="auto", choices=["auto", "hdbscan", "kmeans", "jaccard"], help="clustering method")
    p.add_argument("--topn_cluster", type=int, default=200, help="top N items to cluster")
    p.add_argument("--model", default="paraphrase-multilingual-MiniLM-L12-v2", help="sentence-transformers model name")
    args = p.parse_args()
    output = get_fund_news_list(
        code=args.code,
        keywords=args.keywords,
        num=args.num,
        page=args.page,
        cluster_method=args.cluster_method,
        topn_cluster=args.topn_cluster,
        model_name=args.model,
    )
    print(f"total fetched={output['summary']['total_fetched']}, matched={output['summary']['matched']}, clusters={output['summary']['clusters']}", file=sys.stderr)
    print(json.dumps(output, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()

