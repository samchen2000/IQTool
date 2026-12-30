/**
 * 友善錯誤提示橫幅：依據錯誤類型提供「重新授權」、「前往設定」或「重試」按鈕。
 */
import { AlertCircle, KeyRound, RefreshCw, ShieldAlert } from "lucide-react";
import type { ApiError } from "../../types/workspace";

interface ErrorBannerProps {
  error: ApiError;
  onRetry?: () => void;
  onReauthorize?: () => void;
  onOpenSettings?: () => void;
}

export function ErrorBanner({
  error,
  onRetry,
  onReauthorize,
  onOpenSettings,
}: ErrorBannerProps) {
  const needsReauth = error.code === "AUTH_EXPIRED" || error.code === "PERMISSION_DENIED";
  const needsKey = error.code === "MISSING_KEY";

  return (
    <div
      role="alert"
      className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-300 space-y-2"
    >
      <div className="flex items-start gap-2">
        {needsReauth ? (
          <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5 text-red-500" />
        ) : (
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-red-500" />
        )}
        <p className="leading-relaxed">{error.message}</p>
      </div>
      <div className="flex flex-wrap gap-2 pl-6">
        {needsReauth && onReauthorize && (
          <button
            type="button"
            onClick={onReauthorize}
            className="inline-flex items-center gap-1 rounded-md bg-red-600 px-2.5 py-1 text-white hover:bg-red-700 transition-colors cursor-pointer"
          >
            <RefreshCw className="h-3 w-3" />
            重新授權
          </button>
        )}
        {needsKey && onOpenSettings && (
          <button
            type="button"
            onClick={onOpenSettings}
            className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-white hover:bg-blue-700 transition-colors cursor-pointer"
          >
            <KeyRound className="h-3 w-3" />
            前往設定金鑰
          </button>
        )}
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1 rounded-md border border-red-500/40 px-2.5 py-1 hover:bg-red-500/15 transition-colors cursor-pointer"
          >
            <RefreshCw className="h-3 w-3" />
            重試
          </button>
        )}
      </div>
    </div>
  );
}
