/**
 * 頂部控制列：全域搜尋、Demo Mode 開關、深淺色模式切換、設定鈕與 Google 登入/登出頭像。
 */
import {
  FlaskConical,
  LogIn,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  Sun,
  User,
} from "lucide-react";
import type { ThemeMode } from "../../hooks/useTheme";
import type { GoogleUserProfile } from "../../types/workspace";

interface TopBarProps {
  theme: ThemeMode;
  demoMode: boolean;
  user: GoogleUserProfile | null;
  authLoading: boolean;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onToggleTheme: () => void;
  onToggleDemoMode: (val: boolean) => void;
  onOpenSettings: () => void;
  onOpenMobileMenu: () => void;
  onSignIn: () => void;
  onSignOut: () => void;
}

export function TopBar({
  theme,
  demoMode,
  user,
  authLoading,
  searchQuery,
  onSearchChange,
  onToggleTheme,
  onToggleDemoMode,
  onOpenSettings,
  onOpenMobileMenu,
  onSignIn,
  onSignOut,
}: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-[#E5E7EB] dark:border-[#262B36] bg-white/85 dark:bg-[#0B0D11]/85 px-4 backdrop-blur-md">
      <div className="flex items-center gap-2.5 flex-1 max-w-md">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          title="開啟側邊選單"
          className="md:hidden rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-gray-400" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="搜尋 Google 服務或自訂功能卡片..."
            className="w-full rounded-lg border border-[#E5E7EB] dark:border-[#262B36] bg-gray-50 dark:bg-[#13161C] pl-8 pr-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="flex items-center gap-2">
        {/* Demo Mode 切換 */}
        <button
          type="button"
          onClick={() => onToggleDemoMode(!demoMode)}
          title="切換模擬測試資料模式 (Demo Mode)"
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer ${
            demoMode
              ? "border-amber-500/40 bg-amber-500/15 text-amber-600 dark:text-amber-300"
              : "border-[#E5E7EB] dark:border-[#262B36] text-gray-500 dark:text-[#9CA3AF] hover:border-blue-500/40"
          }`}
        >
          <FlaskConical className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">{demoMode ? "Demo Mode：開啟" : "Demo Mode"}</span>
        </button>

        {/* 深色 / 淺色切換 */}
        <button
          type="button"
          onClick={onToggleTheme}
          title={theme === "dark" ? "切換至淺色模式" : "切換至深色模式"}
          className="rounded-lg border border-[#E5E7EB] dark:border-[#262B36] p-1.5 text-gray-600 dark:text-[#9CA3AF] hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>

        {/* 設定按鈕 */}
        <button
          type="button"
          onClick={onOpenSettings}
          title="設定 Google Cloud Client ID 與 API Key"
          className="rounded-lg border border-[#E5E7EB] dark:border-[#262B36] p-1.5 text-gray-600 dark:text-[#9CA3AF] hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
        >
          <Settings className="h-4 w-4" />
        </button>

        {/* Google 帳號登入 / 頭像登出 */}
        {user ? (
          <div className="flex items-center gap-2 pl-1">
            {user.picture ? (
              <img
                src={user.picture}
                alt={user.name}
                className="h-7 w-7 rounded-full border border-gray-300 dark:border-[#262B36] object-cover"
              />
            ) : (
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-blue-600 text-white">
                <User className="h-3.5 w-3.5" />
              </div>
            )}
            <span className="hidden lg:inline text-xs font-medium max-w-28 truncate">
              {user.name}
            </span>
            <button
              type="button"
              onClick={onSignOut}
              title="登出 Google 帳號"
              className="inline-flex items-center gap-1 rounded-lg border border-[#E5E7EB] dark:border-[#262B36] px-2.5 py-1.5 text-xs hover:bg-red-500/10 hover:text-red-500 transition-colors cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">登出</span>
            </button>
          </div>
        ) : (
          <button
            type="button"
            disabled={authLoading}
            onClick={onSignIn}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <LogIn className="h-3.5 w-3.5" />
            {authLoading ? "登入中..." : "Google 登入"}
          </button>
        )}
      </div>
    </header>
  );
}
