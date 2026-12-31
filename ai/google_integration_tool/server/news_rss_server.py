"""Google News RSS 本地代理伺服器（僅使用 Python 3 標準函式庫，免安裝額外套件）。

啟動方式：
    python server/news_rss_server.py
預設監聽 http://127.0.0.1:5178，提供：
    - GET /api/health
    - GET /api/news?topic=HEADLINES&q=&limit=8&hl=zh-TW&gl=TW&ceid=TW:zh-Hant
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

VALID_TOPICS: dict[str, str] = {
    "HEADLINES": "焦點新聞",
    "TECHNOLOGY": "科技",
    "BUSINESS": "財經",
    "WORLD": "國際",
    "SCIENCE": "科學",
}

_CACHE_TTL_SEC = 120.0
_CACHE: dict[str, tuple[float, list[dict[str, str]]]] = {}


def build_google_news_rss_url(
    topic: str = "HEADLINES",
    query: str = "",
    *,
    hl: str = "zh-TW",
    gl: str = "TW",
    ceid: str = "TW:zh-Hant",
) -> str:
    """組合 Google News 官方 RSS URL（支援主題分類與關鍵字搜尋）。"""
    params = urllib.parse.urlencode({"hl": hl, "gl": gl, "ceid": ceid})
    cleaned_q = query.strip()
    if cleaned_q:
        q_param = urllib.parse.urlencode({"q": cleaned_q})
        return f"https://news.google.com/rss/search?{q_param}&{params}"

    upper_topic = topic.strip().upper()
    if upper_topic in VALID_TOPICS and upper_topic != "HEADLINES":
        return f"https://news.google.com/rss/headlines/section/topic/{upper_topic}?{params}"
    return f"https://news.google.com/rss?{params}"


def parse_rss_items(xml_bytes: bytes, limit: int = 8) -> list[dict[str, str]]:
    """解析 Google News RSS XML 並抽取標題、來源、連結與格式化時間。"""
    root = ET.fromstring(xml_bytes)
    items: list[dict[str, str]] = []

    for node in root.findall("./channel/item"):
        if len(items) >= limit:
            break
        raw_title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        pub_raw = (node.findtext("pubDate") or "").strip()
        source_el = node.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""

        # Google News 標題常以 "新聞標題 - 媒體名稱" 結尾，若已有 source 則精簡標題
        title = raw_title
        if source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)].strip()

        published_at = pub_raw
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                published_at = dt.astimezone().strftime("%m/%d %H:%M")
            except (TypeError, ValueError):
                published_at = pub_raw

        if title and link:
            items.append(
                {
                    "id": f"news-{len(items)}-{abs(hash(link)) % 100000}",
                    "title": title,
                    "source": source or "Google News",
                    "link": link,
                    "publishedAt": published_at,
                }
            )
    return items


def fetch_news(
    topic: str = "HEADLINES",
    query: str = "",
    limit: int = 8,
    *,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """抓取並快取 Google News RSS 項目，回傳可供前端直接使用的 JSON 結構。"""
    clamped_limit = max(1, min(20, int(limit)))
    rss_url = build_google_news_rss_url(topic=topic, query=query)
    cache_key = f"{rss_url}|{clamped_limit}"

    now = time.time()
    if not force_refresh and cache_key in _CACHE:
        cached_at, cached_items = _CACHE[cache_key]
        if now - cached_at < _CACHE_TTL_SEC:
            return {
                "topic": topic.upper(),
                "query": query.strip(),
                "cached": True,
                "items": cached_items,
            }

    req = urllib.request.Request(
        rss_url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; GoogleWorkspaceDashboard/1.0)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        xml_bytes = resp.read()

    items = parse_rss_items(xml_bytes, limit=clamped_limit)
    _CACHE[cache_key] = (now, items)
    return {
        "topic": topic.upper(),
        "query": query.strip(),
        "cached": False,
        "items": items,
    }


class NewsRSSHandler(BaseHTTPRequestHandler):
    """輕量級 HTTP 處理器，提供 CORS 標頭與 JSON API。"""

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_json(200, {"ok": True})

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "google-news-rss-proxy"})
            return

        if parsed.path != "/api/news":
            self._send_json(404, {"error": "Not Found"})
            return

        qs = urllib.parse.parse_qs(parsed.query)
        topic = (qs.get("topic", ["HEADLINES"])[0] or "HEADLINES").strip()
        query = (qs.get("q", [""])[0] or "").strip()
        force = (qs.get("refresh", ["0"])[0] or "0").strip() == "1"
        try:
            limit = int(qs.get("limit", ["8"])[0])
        except ValueError:
            limit = 8

        try:
            data = fetch_news(topic=topic, query=query, limit=limit, force_refresh=force)
            self._send_json(200, data)
        except urllib.error.URLError as exc:
            self._send_json(502, {"error": f"無法連線至 Google News RSS：{exc.reason}"})
        except ET.ParseError as exc:
            self._send_json(502, {"error": f"RSS XML 解析失敗：{exc}"})
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": f"伺服器內部錯誤：{exc}"})

    def log_message(self, format: str, *args: Any) -> None:
        # 維持精簡終端輸出
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="Google News RSS 本機代理伺服器")
    parser.add_argument("--host", default="127.0.0.1", help="監聽位址（預設 127.0.0.1）")
    parser.add_argument("--port", type=int, default=5178, help="監聽埠號（預設 5178）")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), NewsRSSHandler)
    print(f"[Google News RSS Proxy] 啟動於 http://{args.host}:{args.port}/api/news")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Google News RSS Proxy] 已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
