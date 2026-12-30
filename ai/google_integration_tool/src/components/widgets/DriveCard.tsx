/**
 * 最近檔案與即時搜尋卡片 (Google Drive)：支援即時搜尋檔名與顯示最近編輯的 6 個檔案。
 */
import {
  ExternalLink,
  File,
  FileSpreadsheet,
  FileText,
  HardDrive,
  Presentation,
  RefreshCw,
  Search,
} from "lucide-react";
import type { WidgetProps } from "../../types/workspace";
import { ErrorBanner } from "../common/ErrorBanner";
import { SkeletonCard } from "../common/SkeletonCard";

function renderFileTypeIcon(mimeType: string) {
  if (mimeType.includes("spreadsheet")) {
    return <FileSpreadsheet className="h-4 w-4 text-emerald-500 shrink-0" />;
  }
  if (mimeType.includes("presentation")) {
    return <Presentation className="h-4 w-4 text-amber-500 shrink-0" />;
  }
  if (mimeType.includes("document")) {
    return <FileText className="h-4 w-4 text-blue-500 shrink-0" />;
  }
  if (mimeType.includes("pdf")) {
    return <File className="h-4 w-4 text-red-500 shrink-0" />;
  }
  return <File className="h-4 w-4 text-gray-400 shrink-0" />;
}

export function DriveCard({
  demoMode,
  isAuthenticated,
  files,
  filesLoading,
  filesError,
  driveQuery,
  onDriveQueryChange,
  onRefreshFiles,
  onReauthorize,
  onOpenSettings,
}: WidgetProps) {
  return (
    <section className="flex flex-col rounded-xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-500">
            <HardDrive className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">最近檔案與搜尋</h3>
            <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">Google Drive (最近 6 筆)</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRefreshFiles}
          title="重新整理檔案"
          className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:text-[#9CA3AF] dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${filesLoading ? "animate-spin" : ""}`} />
        </button>
      </div>

      <div className="relative mb-3">
        <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-gray-400" />
        <input
          type="search"
          value={driveQuery}
          onChange={(e) => onDriveQueryChange(e.target.value)}
          placeholder="搜尋雲端硬碟檔名..."
          className="w-full rounded-lg border border-gray-200 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] pl-8 pr-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
        />
      </div>

      {filesError && (
        <ErrorBanner
          error={filesError}
          onRetry={onRefreshFiles}
          onReauthorize={onReauthorize}
          onOpenSettings={onOpenSettings}
        />
      )}

      {filesLoading ? (
        <SkeletonCard rows={3} />
      ) : !demoMode && !isAuthenticated ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>請先登入 Google 帳號以搜尋雲端硬碟，或開啟 Demo Mode 預覽。</p>
        </div>
      ) : files.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
          <p>找不到符合「{driveQuery}」的雲端檔案。</p>
        </div>
      ) : (
        <ul className="space-y-2 overflow-y-auto max-h-64 pr-0.5">
          {files.map((file) => (
            <li key={file.id}>
              <a
                href={file.webViewLink}
                target="_blank"
                rel="noreferrer"
                className="group flex items-center justify-between gap-2 rounded-lg border border-gray-100 dark:border-[#262B36]/80 bg-gray-50/70 dark:bg-[#1B1F27]/60 px-3 py-2 hover:border-emerald-500/40 transition-colors"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {renderFileTypeIcon(file.mimeType)}
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium group-hover:text-blue-500 transition-colors">
                      {file.name}
                    </p>
                    <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">
                      {file.modifiedTime}
                    </p>
                  </div>
                </div>
                <ExternalLink className="h-3.5 w-3.5 shrink-0 text-gray-400 group-hover:text-blue-500" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
