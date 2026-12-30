/**
 * 重要收件匣卡片 (Gmail)：顯示最新 5 封未讀或重要信件，點擊可展開閱讀純文字內容。
 */
import { useState } from "react";
import { ChevronDown, ChevronUp, Mail, RefreshCw } from "lucide-react";
import type { WidgetProps } from "../../types/workspace";
import { ErrorBanner } from "../common/ErrorBanner";
import { SkeletonCard } from "../common/SkeletonCard";

export function GmailCard({
  demoMode,
  isAuthenticated,
  messages,
  messagesLoading,
  messagesError,
  onRefreshMessages,
  onReauthorize,
  onOpenSettings,
}: WidgetProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  return (
    <section className="flex flex-col rounded-xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-rose-500/15 text-rose-500">
            <Mail className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">重要收件匣 (最新 5 封)</h3>
            <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">Gmail 未讀與重要信件</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRefreshMessages}
          title="重新整理信件"
          className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:text-[#9CA3AF] dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${messagesLoading ? "animate-spin" : ""}`} />
        </button>
      </div>

      {messagesError && (
        <ErrorBanner
          error={messagesError}
          onRetry={onRefreshMessages}
          onReauthorize={onReauthorize}
          onOpenSettings={onOpenSettings}
        />
      )}

      {messagesLoading ? (
        <SkeletonCard rows={3} />
      ) : !demoMode && !isAuthenticated ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>請先登入 Google 帳號以讀取最新重要信件，或開啟 Demo Mode 預覽。</p>
        </div>
      ) : messages.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>目前沒有未讀或重要信件。</p>
        </div>
      ) : (
        <ul className="space-y-2 overflow-y-auto max-h-72 pr-0.5">
          {messages.map((msg) => {
            const isOpen = expandedId === msg.id;
            return (
              <li
                key={msg.id}
                className="rounded-lg border border-gray-100 dark:border-[#262B36]/80 bg-gray-50/70 dark:bg-[#1B1F27]/60 transition-colors hover:border-rose-500/40"
              >
                <button
                  type="button"
                  onClick={() => setExpandedId(isOpen ? null : msg.id)}
                  className="flex w-full items-start justify-between gap-2 px-3 py-2.5 text-left cursor-pointer"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      {msg.isUnread && (
                        <span className="h-2 w-2 shrink-0 rounded-full bg-blue-500" title="未讀" />
                      )}
                      <p className="truncate text-xs font-semibold">{msg.subject}</p>
                    </div>
                    <p className="truncate text-[11px] text-gray-500 dark:text-[#9CA3AF] mt-0.5">
                      {msg.from} · {msg.date}
                    </p>
                    {!isOpen && (
                      <p className="line-clamp-1 text-[11px] text-gray-600 dark:text-gray-400 mt-1">
                        {msg.snippet}
                      </p>
                    )}
                  </div>
                  {isOpen ? (
                    <ChevronUp className="h-4 w-4 shrink-0 text-gray-400 mt-0.5" />
                  ) : (
                    <ChevronDown className="h-4 w-4 shrink-0 text-gray-400 mt-0.5" />
                  )}
                </button>
                {isOpen && (
                  <div className="border-t border-gray-200/70 dark:border-[#262B36] px-3 py-2.5 text-xs whitespace-pre-wrap leading-relaxed text-gray-700 dark:text-gray-300 bg-white/60 dark:bg-[#0B0D11]/50 rounded-b-lg">
                    {msg.bodyText}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
