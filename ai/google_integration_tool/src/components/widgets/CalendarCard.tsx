/**
 * 今日行程卡片 (Google Calendar)：顯示今日與未來 3 天行程，並內建快速新增行程表單。
 */
import { useState, type FormEvent } from "react";
import { Calendar, ExternalLink, Plus, RefreshCw, Video } from "lucide-react";
import type { WidgetProps } from "../../types/workspace";
import { ErrorBanner } from "../common/ErrorBanner";
import { SkeletonCard } from "../common/SkeletonCard";

function formatEventTime(iso: string, isAllDay: boolean): string {
  if (!iso) return "未指定時間";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (isAllDay) {
    return `${d.getMonth() + 1}/${d.getDate()} 全天`;
  }
  return `${d.getMonth() + 1}/${d.getDate()} ${d.toLocaleTimeString("zh-TW", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  })}`;
}

export function CalendarCard({
  demoMode,
  isAuthenticated,
  events,
  eventsLoading,
  eventsError,
  onRefreshEvents,
  onCreateEvent,
  onReauthorize,
  onOpenSettings,
}: WidgetProps) {
  const [showForm, setShowForm] = useState(false);
  const [summary, setSummary] = useState("");
  const [dateTime, setDateTime] = useState(() => {
    const d = new Date(Date.now() + 3600 * 1000);
    d.setMinutes(0, 0, 0);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
  });
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!summary.trim()) {
      setFormError("請輸入行程標題。");
      return;
    }
    const startDate = new Date(dateTime);
    if (Number.isNaN(startDate.getTime())) {
      setFormError("請選擇有效的日期與時間。");
      return;
    }
    const endDate = new Date(startDate.getTime() + 60 * 60 * 1000);
    setSubmitting(true);
    setFormError(null);
    try {
      await onCreateEvent({
        summary: summary.trim(),
        startIso: startDate.toISOString(),
        endIso: endDate.toISOString(),
      });
      setSummary("");
      setShowForm(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "新增行程失敗。");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="flex flex-col rounded-xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-500/15 text-blue-500">
            <Calendar className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">今日與未來 3 天行程</h3>
            <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">Google Calendar</p>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setShowForm((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-blue-700 transition-colors cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            快速新增
          </button>
          <button
            type="button"
            onClick={onRefreshEvents}
            title="重新整理行程"
            className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:text-[#9CA3AF] dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${eventsLoading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {showForm && (
        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="mb-3 rounded-lg border border-blue-500/30 bg-blue-500/5 p-3 space-y-2"
        >
          <input
            type="text"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            placeholder="輸入行程標題（例如：專案進度檢討）"
            className="w-full rounded-md border border-gray-300 dark:border-[#262B36] bg-white dark:bg-[#0B0D11] px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
          />
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="datetime-local"
              value={dateTime}
              onChange={(e) => setDateTime(e.target.value)}
              className="flex-1 rounded-md border border-gray-300 dark:border-[#262B36] bg-white dark:bg-[#0B0D11] px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={submitting}
              className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
            >
              {submitting ? "建立中..." : "建立行程"}
            </button>
          </div>
          {formError && <p className="text-[11px] text-red-500">{formError}</p>}
        </form>
      )}

      {eventsError && (
        <ErrorBanner
          error={eventsError}
          onRetry={onRefreshEvents}
          onReauthorize={onReauthorize}
          onOpenSettings={onOpenSettings}
        />
      )}

      {eventsLoading ? (
        <SkeletonCard rows={3} />
      ) : !demoMode && !isAuthenticated ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>請先於右上角登入 Google 帳號，或開啟 Demo Mode 預覽行程。</p>
        </div>
      ) : events.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>未來 3 天尚無排定行程。</p>
        </div>
      ) : (
        <ul className="space-y-2 overflow-y-auto max-h-72 pr-0.5">
          {events.map((evt) => (
            <li
              key={evt.id}
              className="group flex items-center justify-between gap-2 rounded-lg border border-gray-100 dark:border-[#262B36]/80 bg-gray-50/70 dark:bg-[#1B1F27]/60 px-3 py-2.5 hover:border-blue-500/40 transition-colors"
            >
              <div className="min-w-0">
                <p className="truncate text-xs font-medium">{evt.summary}</p>
                <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF] mt-0.5">
                  {formatEventTime(evt.start, evt.isAllDay)}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                {evt.hangoutLink && (
                  <a
                    href={evt.hangoutLink}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/25"
                  >
                    <Video className="h-3 w-3" />
                    會議
                  </a>
                )}
                {evt.htmlLink && (
                  <a
                    href={evt.htmlLink}
                    target="_blank"
                    rel="noreferrer"
                    title="在 Google 日曆開啟"
                    className="rounded-md p-1 text-gray-400 hover:text-blue-500"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
