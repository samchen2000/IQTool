/**
 * 即時新聞服務 (Google News RSS + Python 本地代理)。
 * 透過 Vite Proxy (`/api/news` -> `http://127.0.0.1:5178/api/news`) 呼叫 Python RSS 解析伺服器。
 */
import type { NewsItem, NewsTopicId } from "../types/workspace";
import { WorkspaceApiError, normalizeCaughtError } from "./apiErrors";

export const NEWS_TOPICS: { id: NewsTopicId; label: string }[] = [
  { id: "HEADLINES", label: "焦點" },
  { id: "TECHNOLOGY", label: "科技" },
  { id: "BUSINESS", label: "財經" },
  { id: "WORLD", label: "國際" },
  { id: "SCIENCE", label: "科學" },
];

export async function fetchGoogleNews(
  topic: NewsTopicId = "HEADLINES",
  query = "",
  limit = 8,
  forceRefresh = false
): Promise<NewsItem[]> {
  const params = new URLSearchParams({
    topic,
    limit: String(limit),
  });
  if (query.trim()) {
    params.set("q", query.trim());
  }
  if (forceRefresh) {
    params.set("refresh", "1");
  }

  try {
    const res = await fetch(`/api/news?${params.toString()}`);
    if (!res.ok) {
      let detail = "";
      try {
        const body = (await res.json()) as { error?: string };
        detail = body.error ? `（${body.error}）` : "";
      } catch {
        // 忽略非 JSON 回應
      }
      if (res.status === 502 || res.status === 504 || res.status === 500) {
        throw new WorkspaceApiError({
          code: "NETWORK_ERROR",
          status: res.status,
          message:
            `無法連線至 Python Google News RSS 代理伺服器${detail}。` +
            "請先於終端機執行 `python server/news_rss_server.py`（或開啟 Demo Mode 預覽模擬新聞）。",
        });
      }
      throw new WorkspaceApiError({
        code: "UNKNOWN",
        status: res.status,
        message: `讀取即時新聞失敗 (HTTP ${res.status})${detail}`,
      });
    }
    const data = (await res.json()) as { items?: NewsItem[] };
    return data.items ?? [];
  } catch (err) {
    if (err instanceof WorkspaceApiError) {
      throw err;
    }
    const normalized = normalizeCaughtError(err, "Google News RSS (Python)");
    if (normalized.code === "NETWORK_ERROR") {
      throw new WorkspaceApiError({
        code: "NETWORK_ERROR",
        message:
          "尚未啟動 Python 新聞代理伺服器。請執行 `python server/news_rss_server.py` 後點擊重試。",
      });
    }
    throw new WorkspaceApiError(normalized);
  }
}
