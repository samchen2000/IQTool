/**
 * 主應用程式進入點：整合 Sidebar、TopBar、可插拔 Bento Grid 互動卡片與 28+ 服務目錄。
 */
import { useCallback, useEffect, useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import { AddCardModal } from "./components/catalog/AddCardModal";
import { ServiceCatalog } from "./components/catalog/ServiceCatalog";
import { Sidebar } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { SettingsModal } from "./components/settings/SettingsModal";
import { WidgetPickerModal } from "./components/widgets/WidgetPickerModal";
import { DEMO_USER_PROFILE } from "./data/demoData";
import { useCustomCards, type CardFormPayload } from "./hooks/useCustomCards";
import { useSettings } from "./hooks/useSettings";
import { useTheme } from "./hooks/useTheme";
import { useWidgetLayout } from "./hooks/useWidgetLayout";
import { useWorkspaceData } from "./hooks/useWorkspaceData";
import { WIDGET_REGISTRY, getWidgetDefinition } from "./registry/widgetRegistry";
import {
  fetchGoogleUserProfile,
  initGapiClientIfAvailable,
  requestGoogleAccessToken,
  revokeGoogleAccessToken,
} from "./services/googleAuth";
import type {
  GoogleServiceCard,
  GoogleUserProfile,
  ServiceCategoryId,
  WidgetProps,
} from "./types/workspace";

export default function App() {
  const { theme, toggleTheme } = useTheme();
  const { credentials, setCredentials, demoMode, setDemoMode, quickNote, setQuickNote } =
    useSettings();
  const {
    visibleCards,
    hiddenIds,
    pinnedIds,
    pinnedCards,
    addCard,
    updateCard,
    deleteCard,
    toggleHideCard,
    restoreAllHidden,
    togglePinCard,
    exportCardsJson,
    importCardsJson,
  } = useCustomCards();
  const { layout, toggleWidget, toggleColSpan, moveWidget, resetLayout } =
    useWidgetLayout(WIDGET_REGISTRY);

  // Access Token 僅保存在記憶體中（遵守 AGENTS.md 安全紅線）
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [userProfile, setUserProfile] = useState<GoogleUserProfile | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeCategory, setActiveCategory] = useState<ServiceCategoryId | "all">("all");
  const [globalSearch, setGlobalSearch] = useState("");

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [widgetPickerOpen, setWidgetPickerOpen] = useState(false);
  const [addCardOpen, setAddCardOpen] = useState(false);
  const [addCardDefaultCat, setAddCardDefaultCat] = useState<ServiceCategoryId>("custom");
  const [editingCard, setEditingCard] = useState<GoogleServiceCard | null>(null);

  useEffect(() => {
    if (credentials.apiKey.trim()) {
      void initGapiClientIfAvailable(credentials.apiKey);
    }
  }, [credentials.apiKey]);

  const workspaceData = useWorkspaceData(accessToken, demoMode);

  const handleSignIn = useCallback(async () => {
    setAuthLoading(true);
    setAuthError(null);
    try {
      const { accessToken: token } = await requestGoogleAccessToken(
        credentials.clientId,
        "consent"
      );
      setAccessToken(token);
      setDemoMode(false);
      const profile = await fetchGoogleUserProfile(token);
      setUserProfile(profile);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Google 登入失敗。");
    } finally {
      setAuthLoading(false);
    }
  }, [credentials.clientId, setDemoMode]);

  const handleSignOut = useCallback(() => {
    revokeGoogleAccessToken(accessToken);
    setAccessToken(null);
    setUserProfile(null);
    setAuthError(null);
  }, [accessToken]);

  const handleSaveCard = useCallback(
    (payload: CardFormPayload, editingId?: string) => {
      if (editingId) {
        updateCard(editingId, payload);
      } else {
        addCard(payload);
      }
    },
    [addCard, updateCard]
  );

  const activeUser = userProfile ?? (demoMode ? DEMO_USER_PROFILE : null);

  const sharedWidgetProps: WidgetProps = {
    demoMode,
    isAuthenticated: Boolean(accessToken),
    accessToken,
    credentials,
    events: workspaceData.events,
    eventsLoading: workspaceData.eventsLoading,
    eventsError: workspaceData.eventsError,
    onRefreshEvents: workspaceData.refreshEvents,
    onCreateEvent: workspaceData.addEvent,
    messages: workspaceData.messages,
    messagesLoading: workspaceData.messagesLoading,
    messagesError: workspaceData.messagesError,
    onRefreshMessages: workspaceData.refreshMessages,
    files: workspaceData.files,
    filesLoading: workspaceData.filesLoading,
    filesError: workspaceData.filesError,
    driveQuery: workspaceData.driveQuery,
    onDriveQueryChange: workspaceData.setDriveQuery,
    onRefreshFiles: workspaceData.refreshFiles,
    quickNote,
    onQuickNoteChange: setQuickNote,
    onReauthorize: () => void handleSignIn(),
    onOpenSettings: () => setSettingsOpen(true),
  };

  const enabledWidgets = layout.filter((w) => w.enabled);

  return (
    <div className="flex min-h-screen bg-[#F8F9FB] dark:bg-[#0B0D11] text-[#111827] dark:text-[#F3F4F6]">
      <Sidebar
        collapsed={sidebarCollapsed}
        mobileOpen={mobileMenuOpen}
        activeCategory={activeCategory}
        pinnedCards={pinnedCards}
        onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
        onCloseMobile={() => setMobileMenuOpen(false)}
        onSelectCategory={setActiveCategory}
        onOpenAddCard={() => {
          setEditingCard(null);
          setAddCardDefaultCat("custom");
          setAddCardOpen(true);
        }}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          theme={theme}
          demoMode={demoMode}
          user={activeUser}
          authLoading={authLoading}
          searchQuery={globalSearch}
          onSearchChange={setGlobalSearch}
          onToggleTheme={toggleTheme}
          onToggleDemoMode={setDemoMode}
          onOpenSettings={() => setSettingsOpen(true)}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onSignIn={() => void handleSignIn()}
          onSignOut={handleSignOut}
        />

        <main className="mx-auto w-full max-w-7xl flex-1 space-y-8 p-4 sm:p-6">
          {authError && (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-600 dark:text-red-300">
              <span>{authError}</span>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => setSettingsOpen(true)}
                  className="rounded-md bg-blue-600 px-2.5 py-1 text-white hover:bg-blue-700 cursor-pointer"
                >
                  檢查憑證設定
                </button>
                <button
                  type="button"
                  onClick={() => setAuthError(null)}
                  className="underline cursor-pointer"
                >
                  關閉
                </button>
              </div>
            </div>
          )}

          {/* 上半部：Bento Grid 即時工作台（走 WidgetRegistry 動態渲染） */}
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h1 className="text-lg font-bold tracking-tight">個人即時工作台</h1>
                <p className="text-xs text-gray-500 dark:text-[#9CA3AF]">
                  {demoMode
                    ? "目前為 Demo Mode（模擬測試資料），可隨時於右上角登入真實 Google 帳號"
                    : accessToken
                    ? "已連線 Google Workspace 即時數據"
                    : "尚未登入 Google 帳號，請點擊右上角登入或啟用 Demo Mode"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setWidgetPickerOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] px-3 py-1.5 text-xs font-medium hover:border-blue-500/50 transition-colors cursor-pointer"
              >
                <SlidersHorizontal className="h-3.5 w-3.5 text-blue-500" />
                管理互動卡片
              </button>
            </div>

            {enabledWidgets.length === 0 ? (
              <div className="rounded-xl border border-dashed border-gray-300 dark:border-[#262B36] p-8 text-center text-xs text-gray-500 dark:text-[#9CA3AF]">
                目前未啟用任何互動卡片，請點擊右上角「管理互動卡片」勾選要顯示的模組。
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {enabledWidgets.map((item) => {
                  const def = getWidgetDefinition(item.id);
                  if (!def) return null;
                  const WidgetComponent = def.component;
                  return (
                    <div
                      key={item.id}
                      className={item.colSpan === 2 ? "lg:col-span-2" : "lg:col-span-1"}
                    >
                      <WidgetComponent {...sharedWidgetProps} />
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {/* 下半部：Google 生態系 5 大分類 (28 項) + 自訂功能卡片 */}
          <ServiceCatalog
            visibleCards={visibleCards}
            hiddenCount={hiddenIds.length}
            pinnedIds={pinnedIds}
            activeCategory={activeCategory}
            searchQuery={globalSearch}
            onCategoryChange={setActiveCategory}
            onOpenAddModal={(cat) => {
              setEditingCard(null);
              setAddCardDefaultCat(cat ?? "custom");
              setAddCardOpen(true);
            }}
            onEditCard={(card) => {
              setEditingCard(card);
              setAddCardDefaultCat(card.category);
              setAddCardOpen(true);
            }}
            onDeleteCard={deleteCard}
            onToggleHideCard={toggleHideCard}
            onRestoreHidden={restoreAllHidden}
            onTogglePinCard={togglePinCard}
            onExportJson={exportCardsJson}
            onImportJson={importCardsJson}
          />
        </main>
      </div>

      {/* 彈窗元件 */}
      <SettingsModal
        open={settingsOpen}
        credentials={credentials}
        demoMode={demoMode}
        onClose={() => setSettingsOpen(false)}
        onSaveCredentials={setCredentials}
        onToggleDemoMode={setDemoMode}
      />

      <AddCardModal
        open={addCardOpen}
        editingCard={editingCard}
        defaultCategory={addCardDefaultCat}
        onClose={() => setAddCardOpen(false)}
        onSave={handleSaveCard}
      />

      <WidgetPickerModal
        open={widgetPickerOpen}
        layout={layout}
        onClose={() => setWidgetPickerOpen(false)}
        onToggleWidget={toggleWidget}
        onToggleColSpan={toggleColSpan}
        onMoveWidget={moveWidget}
        onResetLayout={resetLayout}
      />
    </div>
  );
}
