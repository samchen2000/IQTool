/**
 * 快速筆記與 AI 摘要卡片 (整合 Gemini API)：常駐自動儲存記事本 + 一鍵整理今日重點。
 */
import { useState } from "react";
import { Sparkles, StickyNote } from "lucide-react";
import { buildDemoAiSummary } from "../../data/demoData";
import { WorkspaceApiError, normalizeCaughtError } from "../../services/apiErrors";
import { generateDailyBriefing } from "../../services/geminiApi";
import type { ApiError, WidgetProps } from "../../types/workspace";
import { ErrorBanner } from "../common/ErrorBanner";
import { SkeletonCard } from "../common/SkeletonCard";

export function NotesAiCard({
  demoMode,
  credentials,
  events,
  messages,
  quickNote,
  onQuickNoteChange,
  onOpenSettings,
}: WidgetProps) {
  const [summary, setSummary] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const handleSummarize = async () => {
    setLoading(true);
    setError(null);
    try {
      if (demoMode && !credentials.geminiApiKey.trim()) {
        // 模擬短暫載入效果以呈現 Skeleton 體驗
        await new Promise((r) => window.setTimeout(r, 350));
        setSummary(buildDemoAiSummary(events, messages, quickNote));
      } else {
        const result = await generateDailyBriefing(
          credentials.geminiApiKey,
          events,
          messages,
          quickNote
        );
        setSummary(result);
      }
    } catch (err) {
      setError(
        err instanceof WorkspaceApiError
          ? err.apiError
          : normalizeCaughtError(err, "Gemini API")
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="flex flex-col rounded-xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/15 text-violet-500">
            <StickyNote className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">快速筆記與 AI 摘要</h3>
            <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">
              自動儲存於本機 · Gemini API 智慧整理
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void handleSummarize()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-violet-600 to-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:from-violet-700 hover:to-blue-700 disabled:opacity-50 transition-all cursor-pointer"
        >
          <Sparkles className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          {loading ? "整理中..." : "一鍵整理今日重點"}
        </button>
      </div>

      <textarea
        value={quickNote}
        onChange={(e) => onQuickNoteChange(e.target.value)}
        rows={4}
        placeholder="在此隨手記下待辦事項、靈感或會議要點（自動存於瀏覽器 localStorage）..."
        className="w-full resize-none rounded-lg border border-gray-200 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] p-2.5 text-xs leading-relaxed focus:border-violet-500 focus:outline-none"
      />

      <div className="mt-3 flex-1">
        {error && (
          <ErrorBanner
            error={error}
            onRetry={() => void handleSummarize()}
            onOpenSettings={onOpenSettings}
          />
        )}
        {loading ? (
          <SkeletonCard rows={2} />
        ) : summary ? (
          <div className="rounded-lg border border-violet-500/30 bg-violet-500/5 p-3 text-xs whitespace-pre-wrap leading-relaxed text-gray-800 dark:text-gray-200 max-h-40 overflow-y-auto">
            {summary}
          </div>
        ) : (
          <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">
            點擊「一鍵整理今日重點」，將今日行程、未讀信件與上方筆記傳送給 Gemini 生成今日待辦建議。
          </p>
        )}
      </div>
    </section>
  );
}
