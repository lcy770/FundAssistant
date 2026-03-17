"""
根据新闻URL列表，读取对应新闻的正文内容
"""
import argparse
import json
import re
import sys
from typing import Dict, List, Any
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore
except (AttributeError, OSError):
    pass
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
}
def detect_source(url: str) -> str:
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        if ":" in domain:
            domain = domain.split(":")[0]
        if domain.endswith("sina.com.cn") or domain.endswith("sina.cn"):
            return "sina"
        elif domain.endswith("sohu.com"):
            return "sohu"
        elif domain.endswith("xinhuanet.com") or domain.endswith("news.cn"):
            return "xinhua"
        elif domain.endswith("eastmoney.com"):
            return "eastmoney"
        elif domain.endswith("163.com"):
            return "163"
        elif domain.endswith("qq.com"):
            return "qq"
        elif domain.endswith("ifeng.com"):
            return "ifeng"
        else:
            return "unknown"
    except (ValueError, AttributeError, TypeError):
        # 如果解析失败，回退到简单的字符串匹配
        url_lower = url.lower()
        if "sina.com.cn" in url_lower or "sina.cn" in url_lower:
            return "sina"
        elif "sohu.com" in url_lower:
            return "sohu"
        elif "xinhuanet.com" in url_lower or "news.cn" in url_lower:
            return "xinhua"
        elif "eastmoney.com" in url_lower:
            return "eastmoney"
        elif "163.com" in url_lower:
            return "163"
        elif "qq.com" in url_lower:
            return "qq"
        elif "ifeng.com" in url_lower:
            return "ifeng"
        else:
            return "unknown"
def extract_sina_content(html: str) -> Dict[str, Any]:
    """提取新浪新闻内容"""
    soup = BeautifulSoup(html, "html.parser")
    result = {"title": "", "content": "", "publish_time": "", "author": "", "source": "sina"}
    title_elem = soup.find("h1", class_="main-title") or soup.find("h1", id="artibodyTitle")
    if not title_elem:
        title_elem = soup.find("title")
    if title_elem:
        result["title"] = title_elem.get_text().strip()
    content_elem = (
        soup.find("div", class_="article")
        or soup.find("div", id="article")
        or soup.find("div", class_="content")
        or soup.find("div", id="artibody")
    )
    if content_elem:
        # 移除script、style等标签
        for tag in content_elem.find_all(["script", "style", "iframe"]):
            tag.decompose()
        # 提取所有段落
        paragraphs = []
        for p in content_elem.find_all("p"):
            text = p.get_text().strip()
            if text and len(text) > 10:
                paragraphs.append(text)
        result["content"] = "\n\n".join(paragraphs)
    time_elem = soup.find("span", class_="date") or soup.find("span", class_="time")
    if time_elem:
        result["publish_time"] = time_elem.get_text().strip()

    return result
def extract_sohu_content(html: str) -> Dict[str, Any]:
    """提取搜狐新闻内容"""
    soup = BeautifulSoup(html, "html.parser")
    result = {"title": "", "content": "", "publish_time": "", "author": "", "source": "sohu"}
    title_elem = soup.find("h1", class_="article-title") or soup.find("h1", id="article-title")
    if not title_elem:
        title_elem = soup.find("title")
    if title_elem:
        result["title"] = title_elem.get_text().strip()
    content_elem = (
        soup.find("article")
        or soup.find("div", class_="article")
        or soup.find("div", class_="text")
        or soup.find("div", id="articleContent")
        or soup.find("div", class_="article-content")
        or soup.find("div", class_="content")
        or soup.select_one("div[data-role='article']")
    )
    if content_elem:
        for tag in content_elem.find_all(["script", "style", "iframe", "nav", "header", "footer"]):
            tag.decompose()
        for tag in content_elem.find_all("a"):
            tag.replace_with(tag.get_text())
        paragraphs = []
        for p in content_elem.find_all("p"):
            text = p.get_text().strip()
            if text and len(text) > 10:
                paragraphs.append(text)
        if not paragraphs:
            text = content_elem.get_text(strip=True)
            if text and len(text) > 50:
                paragraphs = [line.strip() for line in text.split("\n") if line.strip() and len(line.strip()) > 10]
        result["content"] = "\n\n".join(paragraphs)
    time_elem = soup.find("span", class_="time") or soup.find("time")
    if time_elem:
        result["publish_time"] = time_elem.get_text().strip()
    return result

def extract_xinhua_content(html: str) -> Dict[str, Any]:
    """提取新华网新闻内容"""
    soup = BeautifulSoup(html, "html.parser")
    result = {"title": "", "content": "", "publish_time": "", "author": "", "source": "xinhua"}
    title_elem = soup.find("h1", class_="h-title") or soup.find("h1", id="title")
    if not title_elem:
        title_elem = soup.find("title")
    if title_elem:
        result["title"] = title_elem.get_text().strip()
    content_elem = (
        soup.find("div", class_="article")
        or soup.find("div", id="article")
        or soup.find("div", class_="content")
        or soup.find("div", class_="detail")
    )
    if content_elem:
        for tag in content_elem.find_all(["script", "style", "iframe"]):
            tag.decompose()
        paragraphs = []
        for p in content_elem.find_all("p"):
            text = p.get_text().strip()
            if text and len(text) > 10:
                paragraphs.append(text)
        result["content"] = "\n\n".join(paragraphs)
    time_elem = soup.find("span", class_="time") or soup.find("time")
    if time_elem:
        result["publish_time"] = time_elem.get_text().strip()
    return result


def extract_eastmoney_content(html: str) -> Dict[str, Any]:
    """提取东方财富新闻内容"""
    soup = BeautifulSoup(html, "html.parser")
    result = {"title": "", "content": "", "publish_time": "", "author": "", "source": "eastmoney"}
    title_elem = soup.find("h1", class_="title") or soup.find("h1", id="title")
    if not title_elem:
        title_elem = soup.find("title")
    if title_elem:
        result["title"] = title_elem.get_text().strip()
    content_elem = (
        soup.find("div", class_="article-body")
        or soup.find("div", id="article-body")
        or soup.find("div", class_="content")
    )
    if content_elem:
        for tag in content_elem.find_all(["script", "style", "iframe"]):
            tag.decompose()
        paragraphs = []
        for p in content_elem.find_all("p"):
            text = p.get_text().strip()
            if text and len(text) > 10:
                paragraphs.append(text)
        result["content"] = "\n\n".join(paragraphs)
    time_elem = soup.find("span", class_="time") or soup.find("time")
    if time_elem:
        result["publish_time"] = time_elem.get_text().strip()
    return result


def extract_generic_content(html: str) -> Dict[str, Any]:
    """通用新闻内容提取"""
    soup = BeautifulSoup(html, "html.parser")
    result = {"title": "", "content": "", "publish_time": "", "author": "", "source": "unknown"}
    title_elem = soup.find("h1") or soup.find("title")
    if title_elem:
        result["title"] = title_elem.get_text().strip()
    content_selectors = [
        "article",
        "div.article",
        "div.content",
        "div.text",
        "div#article",
        "div#content",
        "main",
    ]
    content_elem = None
    for selector in content_selectors:
        content_elem = soup.select_one(selector)
        if content_elem:
            break
    if content_elem:
        for tag in content_elem.find_all(["script", "style", "iframe", "nav", "header", "footer"]):
            tag.decompose()
        paragraphs = []
        for p in content_elem.find_all("p"):
            text = p.get_text().strip()
            if text and len(text) > 10:
                paragraphs.append(text)
        if not paragraphs:
            text = content_elem.get_text(strip=True)
            if text and len(text) > 50:
                paragraphs = [line.strip() for line in text.split("\n") if line.strip() and len(line.strip()) > 10]
        result["content"] = "\n\n".join(paragraphs)
    time_elem = soup.find("time") or soup.find("span", class_=re.compile("time|date", re.I))
    if time_elem:
        result["publish_time"] = time_elem.get_text().strip()
    return result
def fetch_news_content(url: str, timeout: int = 15) -> Dict[str, Any]:
    result = {
        "url": url,
        "title": "",
        "content": "",
        "publish_time": "",
        "author": "",
        "source": "unknown",
        "success": False,
        "error": "",
    }
    try:
        resp = requests.get(url, headers=UA, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text
        source = detect_source(url)
        result["source"] = source
        if source == "sina":
            extracted = extract_sina_content(html)
        elif source == "sohu":
            extracted = extract_sohu_content(html)
        elif source == "xinhua":
            extracted = extract_xinhua_content(html)
        elif source == "eastmoney":
            extracted = extract_eastmoney_content(html)
        else:
            extracted = extract_generic_content(html)
        result.update(extracted)
        content_len = len(result.get("content", ""))
        if content_len > 50:
            result["success"] = True
        else:
            result["success"] = False
            if not result.get("error"):
                if content_len == 0:
                    result["error"] = "未能提取到正文内容"
                else:
                    result["error"] = f"正文内容太短（仅{content_len}字符），可能提取失败"
    except requests.exceptions.Timeout:
        result["error"] = "请求超时"
    except requests.exceptions.RequestException as e:
        result["error"] = f"网络错误: {str(e)}"
    except Exception as e:
        result["error"] = f"解析错误: {str(e)}"

    return result
def fetch_news_batch(urls: List[str], max_workers: int = 5) -> List[Dict[str, Any]]:

    results = []
    for i, url in enumerate(urls, 1):
        print(f"[{i}/{len(urls)}] 正在获取: {url}", file=sys.stderr)
        result = fetch_news_content(url)
        results.append(result)
        if not result["success"]:
            print(f"  警告: {result.get('error', '提取失败')}", file=sys.stderr)
    return results

def main():
    parser = argparse.ArgumentParser(description="根据新闻URL列表，读取对应新闻的正文内容")
    parser.add_argument("--urls", nargs="+", help="新闻URL列表（空格分隔）")
    parser.add_argument("--file", help="包含URL列表的JSON文件路径（每行一个URL或JSON数组）")
    parser.add_argument("--input-json", help="从fetch_news_from_feeds.py的输出JSON中提取URL")
    parser.add_argument("--code", help="基金代码（直接调用fetch_news_from_feeds.py获取新闻列表并提取内容）")
    parser.add_argument("--keywords", default="", help="额外关键词（与--code一起使用）")
    parser.add_argument("--num", type=int, default=50, help="每页新闻数量（与--code一起使用）")
    parser.add_argument("--page", type=int, default=1, help="页码（与--code一起使用）")
    parser.add_argument("--timeout", type=int, default=15, help="请求超时时间（秒）")
    args = parser.parse_args()
    urls = []
    if args.urls:
        urls = args.urls
    elif args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read().strip()
            try:
                urls = json.loads(content)
            except json.JSONDecodeError:
                urls = [line.strip() for line in content.split("\n") if line.strip()]
    elif args.input_json:
        def _load_json_with_fallback(path: str) -> Any:
            for enc in ["utf-8-sig", "utf-8", "gbk", "latin-1"]:
                try:
                    with open(path, "r", encoding=enc) as f:
                        content = f.read()
                        start_idx = 0
                        for i, char in enumerate(content):
                            if char in "{[":
                                start_idx = i
                                break
                        if start_idx > 0:
                            content = content[start_idx:]
                        return json.loads(content)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
            with open(path, "r") as f:
                content = f.read()
                start_idx = 0
                for i, char in enumerate(content):
                    if char in "{[":
                        start_idx = i
                        break
                if start_idx > 0:
                    content = content[start_idx:]
                return json.loads(content)

        data = _load_json_with_fallback(args.input_json)
        for item in data.get("top_items", []):
            if "url" in item:
                urls.append(item["url"])
        for cluster in data.get("clusters", []):
            for item in cluster.get("items", []):
                if "url" in item:
                    urls.append(item["url"])
        urls = list(dict.fromkeys(urls))
    elif args.code:
        try:
            try:
                from .fetch_news_from_feeds import get_fund_news_list
            except ImportError:
                from fetch_news_from_feeds import get_fund_news_list
            print(f"正在获取基金 {args.code} 的相关新闻...", file=sys.stderr)
            news_data = get_fund_news_list(
                code=args.code,
                keywords=args.keywords if hasattr(args, 'keywords') else "",
                num=args.num if hasattr(args, 'num') else 50,
                page=args.page if hasattr(args, 'page') else 1,
            )
            for item in news_data.get("top_items", []):
                if "url" in item:
                    urls.append(item["url"])
            for cluster in news_data.get("clusters", []):
                for item in cluster.get("items", []):
                    if "url" in item:
                        urls.append(item["url"])
            urls = list(dict.fromkeys(urls))
            print(f"从新闻列表中提取到 {len(urls)} 个URL", file=sys.stderr)
        except ImportError as e:
            print(f"错误: 无法导入 fetch_news_from_feeds: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"错误: 获取新闻列表失败: {e}", file=sys.stderr)
            sys.exit(1)
    
    if not urls:
        print("错误: 没有找到任何URL。请提供 --urls、--file、--input-json 或 --code 参数之一", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    print(f"共找到 {len(urls)} 个URL，开始获取内容...", file=sys.stderr)

    results = fetch_news_batch(urls, max_workers=5)

    success_count = sum(1 for r in results if r["success"])
    print(f"\n完成: 成功 {success_count}/{len(results)}", file=sys.stderr)
    output_data = {
        "total": len(results),
        "success": success_count,
        "failed": len(results) - success_count,
        "items": results,
    }

    print(json.dumps(output_data, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

