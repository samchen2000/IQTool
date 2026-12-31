/**
 * Bento 互動功能卡片註冊中心 (Pluggable Widget Registry)。
 * 遵循 AGENTS.md：後續新增任何互動功能卡片僅需在此註冊一筆 DashboardWidgetDefinition，
 * 不須改動 App.tsx 主版面條件分支。
 */
import { CalendarCard } from "../components/widgets/CalendarCard";
import { DriveCard } from "../components/widgets/DriveCard";
import { GmailCard } from "../components/widgets/GmailCard";
import { NewsCard } from "../components/widgets/NewsCard";
import { NotesAiCard } from "../components/widgets/NotesAiCard";
import type { DashboardWidgetDefinition } from "../types/workspace";

export const WIDGET_REGISTRY: DashboardWidgetDefinition[] = [
  {
    id: "calendar",
    title: "今日行程卡片 (Google Calendar)",
    description: "顯示今日與未來 3 天行程、會議連結，並支援快速新增行程。",
    iconName: "Calendar",
    defaultColSpan: 1,
    defaultEnabled: true,
    requiredScopes: ["https://www.googleapis.com/auth/calendar.events"],
    component: CalendarCard,
  },
  {
    id: "gmail",
    title: "重要收件匣卡片 (Gmail)",
    description: "顯示最新 5 封未讀或重要信件，點擊展開閱讀純文字內容。",
    iconName: "Mail",
    defaultColSpan: 1,
    defaultEnabled: true,
    requiredScopes: ["https://www.googleapis.com/auth/gmail.readonly"],
    component: GmailCard,
  },
  {
    id: "drive",
    title: "最近檔案與搜尋卡片 (Google Drive)",
    description: "即時搜尋雲端硬碟檔名，列出最近編輯的 6 個檔案與直接開啟連結。",
    iconName: "HardDrive",
    defaultColSpan: 1,
    defaultEnabled: true,
    requiredScopes: ["https://www.googleapis.com/auth/drive.metadata.readonly"],
    component: DriveCard,
  },
  {
    id: "notes_ai",
    title: "快速筆記與 AI 摘要 (Gemini API)",
    description: "常駐快速記事本，並整合 Gemini API 一鍵整理今日重點與待辦建議。",
    iconName: "Sparkles",
    defaultColSpan: 1,
    defaultEnabled: true,
    component: NotesAiCard,
  },
  {
    id: "google_news",
    title: "即時新聞 (Google News RSS + Python)",
    description: "透過本機 Python RSS 代理即時抓取 Google News 焦點／科技／財經／國際／科學新聞與關鍵字搜尋。",
    iconName: "Newspaper",
    defaultColSpan: 2,
    defaultEnabled: true,
    component: NewsCard,
  },
];

export function getWidgetDefinition(id: string): DashboardWidgetDefinition | undefined {
  return WIDGET_REGISTRY.find((w) => w.id === id);
}
