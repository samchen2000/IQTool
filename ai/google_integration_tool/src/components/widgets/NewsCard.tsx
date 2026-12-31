/**
 * 即時新聞互動卡片 (Google News RSS + Python 本地代理)。
 * 支援主題分類切換（焦點 / 科技 / 財經 / 國際 / 科學）、關鍵字即時搜尋與 Demo Mode 預覽。
 */
import { useCallback, useEffect, useState } from "react";
import { ExternalLink, Newspaper, RefreshCw, Search } from "lucide-react";
import { getDemoNewsItems } from "../../data/demoData";
import { WorkspaceApiError, normalizeCaughtError } from "../../services/apiErrors";
import { NEWS_TOPICS, fetchGoogleNews } from "../../services/newsApi";
import type { ApiError, NewsItem, NewsTopicId, WidgetProps } from "../../types/workspace";
import { ErrorBanner } from "../common/ErrorBanner";
import { SkeletonCard } from "../common/SkeletonCard";

export function NewsCard({ demoMode }: WidgetProps) {
  const [topic, setTopic] = useState<NewsTopicId>("HEADLINES");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<NewsItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const loadNews = useCallback(
    async (targetTopic: NewsTopicId, targetQuery: string, forceRefresh = false) => {
      if (demoMode) {
        setError(null);
        setItems(getDemoNewsItems(targetTopic, targetQuery));
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const list = await fetchGoogleNews(targetTopic, targetQuery, 8, forceRefresh);
        setItems(list);
      } catch (err) {
        setError(
          err instanceof WorkspaceApiError
            ? err.apiError
            : normalizeCaughtError(err, "Google News RSS")
        );
      } finally {
        setLoading(false);
      }
    },
    [demoMode]
  );

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadNews(topic, query, false);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [topic, query, loadNews]);

  return (
    <section className="flex flex-col rounded-xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 text-sky-500">
            <Newspaper className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">即時新聞 (Google News RSS)</h3>
            <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">
              {demoMode
                ? "Demo Mode 模擬新聞 · 關閉 Demo Mode 並啟動 Python 代理可讀取即時 RSS"
                : "透過 Python RSS 代理即時抓取台灣繁體中文頭條"}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void loadNews(topic, query, true)}
          title="重新抓取最新新聞"
          className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:text-[#9CA3AF] dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
        </button>
      </div>

      {/* 主題切換 + 關鍵字搜尋列 */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex flex-wrap gap-1.5">
          {NEWS_TOPICS.map((t) => {
            const active = topic === t.id && !query.trim();
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  setQuery("");
                  setTopic(t.id);
                }}
                className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer ${
                  active
                    ? "bg-sky-600 text-white"
                    : "border border-gray-200 dark:border-[#262B36] bg-gray-50 dark:bg-[#1B1F27] text-gray-600 dark:text-[#9CA3AF] hover:border-sky-500/50"
                }`}
              >
                {t.label}
              </button>
            );
          })}
        </div>

        <div className="relative w-full sm:w-56">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-gray-400" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="搜尋新聞關鍵字（如 AI、半導體）..."
            className="w-full rounded-lg border border-gray-200 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] pl-8 pr-3 py-1.5 text-xs focus:border-sky-500 focus:outline-none"
          />
        </div>
      </div>

      {error && (
        <ErrorBanner error={error} onRetry={() => void loadNews(topic, query, true)} />
      )}

      {loading ? (
        <SkeletonCard rows={3} />
      ) : items.length === 0 && !error ? (
        <div className="flex flex-1 flex-col items-center justify-center py-6 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>找不到符合條件的新聞項目。</p>
        </div>
      ) : (
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-2 overflow-y-auto max-h-72 pr-0.5">
          {items.map((item) => (
            <li key={item.id}>
              <a
                href={item.link}
                target="_blank"
                rel="noreferrer"
                className="group flex h-full flex-col justify-between gap-1.5 rounded-lg border border-gray-100 dark:border-[#262B36]/80 bg-gray-50/70 dark:bg-[#1B1F27]/60 px-3 py-2.5 hover:border-sky-500/40 transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="line-clamp-2 text-xs font-medium leading-snug group-hover:text-sky-500 transition-colors">
                    {item.title}
                  </p>
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 text-gray-400 group-hover:text-sky-500 mt-0.5" />
                </div>
                <div className="flex items-center justify-between text-[10px] text-gray-500 dark:text-[#9CA3AF]">
                  <span className="truncate font-medium text-sky-600 dark:text-sky-400">
                    {item.source}
                  </span>
                  <span className="shrink-0">{item.publishedAt}</span>
                </div>
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
