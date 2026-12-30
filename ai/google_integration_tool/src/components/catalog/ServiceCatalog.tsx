/**
 * Google 生態系 5 大分類（28 項內建服務）+ 使用者自訂功能卡片目錄。
 * 支援分類篩選、關鍵字搜尋、新增／編輯／刪除自訂卡片、釘選至側邊欄、隱藏／恢復與 JSON 匯入匯出。
 */
import { useRef, useState } from "react";
import {
  Download,
  ExternalLink,
  Eye,
  EyeOff,
  Pencil,
  Pin,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import { SERVICE_CATEGORIES } from "../../data/googleServices";
import { resolveIcon } from "../../data/iconRegistry";
import { resolveCardImage } from "../../data/imageRegistry";
import type { GoogleServiceCard, ServiceCategoryId } from "../../types/workspace";

interface ServiceCatalogProps {
  visibleCards: GoogleServiceCard[];
  hiddenCount: number;
  pinnedIds: string[];
  activeCategory: ServiceCategoryId | "all";
  searchQuery: string;
  onCategoryChange: (cat: ServiceCategoryId | "all") => void;
  onOpenAddModal: (defaultCat?: ServiceCategoryId) => void;
  onEditCard: (card: GoogleServiceCard) => void;
  onDeleteCard: (id: string) => void;
  onToggleHideCard: (id: string) => void;
  onRestoreHidden: () => void;
  onTogglePinCard: (id: string) => void;
  onExportJson: () => string;
  onImportJson: (raw: string) => number;
}

function getBadgeStyle(badge: string): string {
  if (badge.includes("Pro")) {
    return "bg-violet-500/15 text-violet-600 dark:text-violet-300 border-violet-500/30";
  }
  if (badge.includes("AI")) {
    return "bg-blue-500/15 text-blue-600 dark:text-blue-300 border-blue-500/30";
  }
  if (badge.includes("自訂")) {
    return "bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/30";
  }
  return "bg-gray-500/10 text-gray-600 dark:text-gray-300 border-gray-500/20";
}

export function ServiceCatalog({
  visibleCards,
  hiddenCount,
  pinnedIds,
  activeCategory,
  searchQuery,
  onCategoryChange,
  onOpenAddModal,
  onEditCard,
  onDeleteCard,
  onToggleHideCard,
  onRestoreHidden,
  onTogglePinCard,
  onExportJson,
  onImportJson,
}: ServiceCatalogProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importNotice, setImportNotice] = useState<string | null>(null);

  const q = searchQuery.trim().toLowerCase();
  const filtered = visibleCards.filter((card) => {
    const matchCat = activeCategory === "all" || card.category === activeCategory;
    if (!matchCat) return false;
    if (!q) return true;
    return (
      card.name.toLowerCase().includes(q) ||
      card.features.toLowerCase().includes(q) ||
      card.tierBadge.toLowerCase().includes(q)
    );
  });

  const handleExport = () => {
    const content = onExportJson();
    const blob = new Blob([content], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `google-workspace-cards-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportFile = (file: File | undefined) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const count = onImportJson(String(reader.result ?? ""));
        setImportNotice(`已成功匯入 ${count} 張自訂功能卡片。`);
      } catch (err) {
        setImportNotice(err instanceof Error ? err.message : "匯入失敗。");
      }
    };
    reader.readAsText(file, "utf-8");
  };

  const categoriesToRender =
    activeCategory === "all"
      ? SERVICE_CATEGORIES
      : SERVICE_CATEGORIES.filter((c) => c.id === activeCategory);

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Google 生態系與自訂功能卡片</h2>
          <p className="text-xs text-gray-500 dark:text-[#9CA3AF]">
            整合 5 大分類 28 項 Google 服務，並可隨時新增個人專屬工具卡片
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => onOpenAddModal(activeCategory === "all" ? "custom" : activeCategory)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 transition-colors cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            新增功能卡片
          </button>
          <button
            type="button"
            onClick={handleExport}
            title="匯出自訂卡片 JSON"
            className="inline-flex items-center gap-1 rounded-lg border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] px-2.5 py-1.5 text-xs hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            匯出
          </button>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            title="匯入自訂卡片 JSON"
            className="inline-flex items-center gap-1 rounded-lg border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] px-2.5 py-1.5 text-xs hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <Upload className="h-3.5 w-3.5" />
            匯入
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="application/json,.json"
            className="hidden"
            onChange={(e) => {
              handleImportFile(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          {hiddenCount > 0 && (
            <button
              type="button"
              onClick={onRestoreHidden}
              className="inline-flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1.5 text-xs text-amber-600 dark:text-amber-300 hover:bg-amber-500/20 cursor-pointer"
            >
              <Eye className="h-3.5 w-3.5" />
              恢復隱藏 ({hiddenCount})
            </button>
          )}
        </div>
      </div>

      {importNotice && (
        <div className="flex items-center justify-between rounded-lg border border-blue-500/30 bg-blue-500/10 px-3 py-2 text-xs text-blue-600 dark:text-blue-300">
          <span>{importNotice}</span>
          <button
            type="button"
            onClick={() => setImportNotice(null)}
            className="underline cursor-pointer"
          >
            關閉
          </button>
        </div>
      )}

      {/* 分類篩選膠囊 */}
      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onCategoryChange("all")}
          className={`rounded-full px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
            activeCategory === "all"
              ? "bg-blue-600 text-white"
              : "bg-white dark:bg-[#13161C] border border-[#E5E7EB] dark:border-[#262B36] text-gray-600 dark:text-[#9CA3AF] hover:border-blue-500/50"
          }`}
        >
          全部 ({visibleCards.length})
        </button>
        {SERVICE_CATEGORIES.map((cat) => {
          const count = visibleCards.filter((c) => c.category === cat.id).length;
          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => onCategoryChange(cat.id)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                activeCategory === cat.id
                  ? "bg-blue-600 text-white"
                  : "bg-white dark:bg-[#13161C] border border-[#E5E7EB] dark:border-[#262B36] text-gray-600 dark:text-[#9CA3AF] hover:border-blue-500/50"
              }`}
            >
              {cat.label} ({count})
            </button>
          );
        })}
      </div>

      {/* 依分類渲染卡片群組 */}
      <div className="space-y-6">
        {categoriesToRender.map((cat) => {
          const cards = filtered.filter((c) => c.category === cat.id);
          if (cards.length === 0 && cat.id !== "custom") return null;
          if (cards.length === 0 && activeCategory === "all") return null;

          const CatIcon = resolveIcon(cat.iconName);
          return (
            <div key={cat.id} className="space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <CatIcon className="h-4 w-4 text-blue-500" />
                  <h3 className="text-sm font-semibold">{cat.label}</h3>
                  <span className="text-[11px] text-gray-500 dark:text-[#9CA3AF]">
                    — {cat.subtitle}
                  </span>
                </div>
              </div>

              {cards.length === 0 ? (
                <div className="rounded-xl border border-dashed border-gray-300 dark:border-[#262B36] p-6 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
                  尚無自訂功能卡片，點擊上方「新增功能卡片」即可建立個人專屬捷徑。
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                  {cards.map((card) => {
                    const CardIcon = resolveIcon(card.iconName);
                    const cardImageUrl = resolveCardImage(card.imagePath);
                    const isPinned = pinnedIds.includes(card.id);
                    return (
                      <article
                        key={card.id}
                        className={`group flex flex-col justify-between rounded-xl border p-4 transition-all bg-white dark:bg-[#13161C] hover:border-blue-500/50 hover:shadow-sm ${
                          card.highlight
                            ? "border-violet-500/35 dark:border-violet-500/35"
                            : "border-[#E5E7EB] dark:border-[#262B36]"
                        }`}
                      >
                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <div className="flex items-center gap-2.5 min-w-0">
                              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-500/10 text-blue-500">
                                <CardIcon className="h-4 w-4" />
                              </div>
                              <div className="min-w-0">
                                <a
                                  href={card.url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-sm font-semibold hover:text-blue-500 transition-colors"
                                >
                                  <span className="truncate">{card.name}</span>
                                  <ExternalLink className="h-3 w-3 shrink-0 opacity-60" />
                                </a>
                              </div>
                            </div>

                            <span
                              className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${getBadgeStyle(
                                card.tierBadge
                              )}`}
                            >
                              {card.tierBadge}
                            </span>
                          </div>

                          {/* 功能細項說明列：圖片佔 1/4 寬度、說明文字佔 3/4 寬度 */}
                          <div className="mt-2.5 grid grid-cols-4 items-center gap-3">
                            <p
                              className={`text-xs leading-relaxed text-gray-600 dark:text-[#9CA3AF] ${
                                cardImageUrl ? "col-span-3" : "col-span-4"
                              }`}
                            >
                              {card.features}
                            </p>
                            {cardImageUrl && (
                              <div className="col-span-1 flex items-center justify-center">
                                <img
                                  src={cardImageUrl}
                                  alt={card.name}
                                  loading="lazy"
                                  className="aspect-square w-full rounded-lg border border-gray-200/70 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] object-cover"
                                />
                              </div>
                            )}
                          </div>
                        </div>

                        <div className="mt-3 pt-2.5 border-t border-gray-100 dark:border-[#262B36]/80 flex items-center justify-between gap-2">
                          <a
                            href={card.url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-[11px] font-medium text-blue-600 dark:text-blue-400 hover:underline"
                          >
                            開啟服務 →
                          </a>

                          <div className="flex items-center gap-1 opacity-80 group-hover:opacity-100">
                            <button
                              type="button"
                              onClick={() => onTogglePinCard(card.id)}
                              title={isPinned ? "從側邊欄取消釘選" : "釘選至左側邊欄"}
                              className={`rounded-md p-1 transition-colors cursor-pointer ${
                                isPinned
                                  ? "text-blue-500 bg-blue-500/10"
                                  : "text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27]"
                              }`}
                            >
                              <Pin className="h-3.5 w-3.5" />
                            </button>
                            {card.isCustom ? (
                              <>
                                <button
                                  type="button"
                                  onClick={() => onEditCard(card)}
                                  title="編輯卡片"
                                  className="rounded-md p-1 text-gray-400 hover:text-blue-500 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => onDeleteCard(card.id)}
                                  title="刪除自訂卡片"
                                  className="rounded-md p-1 text-gray-400 hover:text-red-500 hover:bg-red-500/10 cursor-pointer"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              </>
                            ) : (
                              <button
                                type="button"
                                onClick={() => onToggleHideCard(card.id)}
                                title="隱藏此內建卡片"
                                className="rounded-md p-1 text-gray-400 hover:text-amber-500 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
                              >
                                <EyeOff className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
