/**
 * 可收合左側邊欄：提供分區導覽與常用 Google 服務（及使用者釘選卡片）快捷啟動。
 */
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  LayoutDashboard,
  Plus,
  Sparkles,
  X,
} from "lucide-react";
import { SERVICE_CATEGORIES } from "../../data/googleServices";
import { resolveIcon } from "../../data/iconRegistry";
import type { GoogleServiceCard, ServiceCategoryId } from "../../types/workspace";

interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  activeCategory: ServiceCategoryId | "all";
  pinnedCards: GoogleServiceCard[];
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
  onSelectCategory: (cat: ServiceCategoryId | "all") => void;
  onOpenAddCard: () => void;
}

export function Sidebar({
  collapsed,
  mobileOpen,
  activeCategory,
  pinnedCards,
  onToggleCollapse,
  onCloseMobile,
  onSelectCategory,
  onOpenAddCard,
}: SidebarProps) {
  const sidebarBody = (
    <div className="flex h-full flex-col bg-white dark:bg-[#13161C] border-r border-[#E5E7EB] dark:border-[#262B36]">
      {/* Logo 區 */}
      <div className="flex h-14 items-center justify-between px-3 border-b border-[#E5E7EB] dark:border-[#262B36]">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-violet-600 text-white">
            <Sparkles className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-xs font-bold tracking-tight">Sam 專用Google 全能工作台</p>
              <p className="truncate text-[10px] text-gray-500 dark:text-[#9CA3AF]">
                All-in-One Workspace
              </p>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={onToggleCollapse}
          title={collapsed ? "展開側邊欄" : "收合側邊欄"}
          className="hidden md:flex rounded-lg p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
        <button
          type="button"
          onClick={onCloseMobile}
          title="關閉選單"
          className="md:hidden rounded-lg p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* 導覽分類 */}
      <nav className="flex-1 overflow-y-auto px-2 py-3 space-y-5">
        <div className="space-y-1">
          {!collapsed && (
            <p className="px-2 text-[10px] font-semibold uppercase tracking-wider text-gray-400">
              工作台導覽
            </p>
          )}
          <button
            type="button"
            onClick={() => {
              onSelectCategory("all");
              onCloseMobile();
            }}
            className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors cursor-pointer ${
              activeCategory === "all"
                ? "bg-blue-500/15 text-blue-600 dark:text-blue-400"
                : "text-gray-600 dark:text-[#9CA3AF] hover:bg-gray-100 dark:hover:bg-[#1B1F27]"
            }`}
          >
            <LayoutDashboard className="h-4 w-4 shrink-0" />
            {!collapsed && <span className="truncate">全部總覽</span>}
          </button>

          {SERVICE_CATEGORIES.map((cat) => {
            const Icon = resolveIcon(cat.iconName);
            const active = activeCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                title={cat.label}
                onClick={() => {
                  onSelectCategory(cat.id);
                  onCloseMobile();
                }}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors cursor-pointer ${
                  active
                    ? "bg-blue-500/15 text-blue-600 dark:text-blue-400"
                    : "text-gray-600 dark:text-[#9CA3AF] hover:bg-gray-100 dark:hover:bg-[#1B1F27]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{cat.label}</span>}
              </button>
            );
          })}
        </div>

        {/* 快捷啟動（已釘選服務） */}
        <div className="space-y-1">
          {!collapsed && (
            <div className="flex items-center justify-between px-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-gray-400">
                快捷啟動
              </p>
              <button
                type="button"
                onClick={onOpenAddCard}
                title="新增自訂卡片"
                className="rounded p-0.5 text-gray-400 hover:text-blue-500 cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
          {pinnedCards.map((card) => {
            const Icon = resolveIcon(card.iconName);
            return (
              <a
                key={card.id}
                href={card.url}
                target="_blank"
                rel="noreferrer"
                title={card.name}
                className="group flex items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs text-gray-600 dark:text-[#9CA3AF] hover:bg-gray-100 dark:hover:bg-[#1B1F27] hover:text-blue-500 transition-colors"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{card.name}</span>}
                </div>
                {!collapsed && (
                  <ExternalLink className="h-3 w-3 shrink-0 opacity-0 group-hover:opacity-70" />
                )}
              </a>
            );
          })}
        </div>
      </nav>
    </div>
  );

  return (
    <>
      {/* 桌面與平板固定側邊欄 */}
      <aside
        className={`hidden md:block shrink-0 transition-all duration-200 ${
          collapsed ? "w-[68px]" : "w-60"
        }`}
      >
        <div className="sticky top-0 h-screen">{sidebarBody}</div>
      </aside>

      {/* 行動裝置抽屜側邊欄 */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="w-64 h-full shadow-2xl">{sidebarBody}</div>
          <div
            className="flex-1 bg-black/50 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
        </div>
      )}
    </>
  );
}
