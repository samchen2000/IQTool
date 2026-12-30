/**
 * Bento 互動功能卡片管理彈窗 (Widget Picker)：啟用／停用、調整順序與切換半寬/全寬。
 */
import { ArrowDown, ArrowUp, Columns2, LayoutGrid, RotateCcw, X } from "lucide-react";
import { resolveIcon } from "../../data/iconRegistry";
import { getWidgetDefinition } from "../../registry/widgetRegistry";
import type { WidgetLayoutItem } from "../../types/workspace";

interface WidgetPickerModalProps {
  open: boolean;
  layout: WidgetLayoutItem[];
  onClose: () => void;
  onToggleWidget: (id: string) => void;
  onToggleColSpan: (id: string) => void;
  onMoveWidget: (id: string, delta: -1 | 1) => void;
  onResetLayout: () => void;
}

export function WidgetPickerModal({
  open,
  layout,
  onClose,
  onToggleWidget,
  onToggleColSpan,
  onMoveWidget,
  onResetLayout,
}: WidgetPickerModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="管理 Bento 互動功能卡片"
    >
      <div className="w-full max-w-lg rounded-2xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] dark:border-[#262B36] px-5 py-4">
          <div className="flex items-center gap-2">
            <LayoutGrid className="h-4 w-4 text-blue-500" />
            <h2 className="text-sm font-semibold">管理 Bento 互動功能卡片</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-3 max-h-[65vh] overflow-y-auto">
          <p className="text-xs text-gray-500 dark:text-[#9CA3AF]">
            勾選要顯示於主工作台的互動功能卡片，可調整排列順序或切換半寬／全寬顯示。
          </p>

          {layout.map((item, idx) => {
            const def = getWidgetDefinition(item.id);
            if (!def) return null;
            const Icon = resolveIcon(def.iconName);
            return (
              <div
                key={item.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-gray-200 dark:border-[#262B36] bg-gray-50/70 dark:bg-[#1B1F27]/60 p-3"
              >
                <label className="flex min-w-0 flex-1 items-start gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={item.enabled}
                    onChange={() => onToggleWidget(item.id)}
                    className="mt-1 h-4 w-4 rounded accent-blue-600"
                  />
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <Icon className="h-3.5 w-3.5 text-blue-500 shrink-0" />
                      <span className="truncate text-xs font-semibold">{def.title}</span>
                    </div>
                    <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF] mt-0.5">
                      {def.description}
                    </p>
                  </div>
                </label>

                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    onClick={() => onToggleColSpan(item.id)}
                    title="切換半寬 / 全寬"
                    className="inline-flex items-center gap-1 rounded-md border border-gray-300 dark:border-[#262B36] px-2 py-1 text-[11px] hover:bg-gray-100 dark:hover:bg-[#262B36] cursor-pointer"
                  >
                    <Columns2 className="h-3 w-3" />
                    {item.colSpan === 2 ? "全寬" : "半寬"}
                  </button>
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => onMoveWidget(item.id, -1)}
                    title="上移"
                    className="rounded-md p-1 hover:bg-gray-200 dark:hover:bg-[#262B36] disabled:opacity-30 cursor-pointer"
                  >
                    <ArrowUp className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === layout.length - 1}
                    onClick={() => onMoveWidget(item.id, 1)}
                    title="下移"
                    className="rounded-md p-1 hover:bg-gray-200 dark:hover:bg-[#262B36] disabled:opacity-30 cursor-pointer"
                  >
                    <ArrowDown className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        <div className="flex items-center justify-between border-t border-[#E5E7EB] dark:border-[#262B36] px-5 py-3">
          <button
            type="button"
            onClick={onResetLayout}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            恢復預設版面
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-blue-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-blue-700 cursor-pointer"
          >
            完成
          </button>
        </div>
      </div>
    </div>
  );
}
