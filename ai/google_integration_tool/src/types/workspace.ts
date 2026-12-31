/**
 * 核心資料模型、API 錯誤型別與可擴充 Widget / Card 介面定義。
 * 遵循 DESIGN.md 與 AGENTS.md 嚴格 TypeScript 規範。
 */
import type { ComponentType } from "react";

/** 使用者憑證設定（儲存於 localStorage，絕不包含 OAuth Access Token） */
export interface WorkspaceCredentials {
  /** [憑證設定位置] Google Cloud OAuth 2.0 Web Client ID */
  clientId: string;
  /** [憑證設定位置] Google Cloud API Key（供 gapi Discovery 使用） */
  apiKey: string;
  /** [憑證設定位置] Google AI Studio Gemini API Key */
  geminiApiKey: string;
}

export interface GoogleUserProfile {
  name: string;
  email: string;
  picture: string;
}

export interface CalendarEventItem {
  id: string;
  summary: string;
  start: string;
  end: string;
  isAllDay: boolean;
  htmlLink?: string;
  hangoutLink?: string;
}

export interface CreateCalendarEventInput {
  summary: string;
  startIso: string;
  endIso: string;
}

export interface GmailMessageItem {
  id: string;
  from: string;
  subject: string;
  snippet: string;
  bodyText: string;
  date: string;
  isUnread: boolean;
}

export interface DriveFileItem {
  id: string;
  name: string;
  mimeType: string;
  modifiedTime: string;
  webViewLink: string;
}

export type NewsTopicId = "HEADLINES" | "TECHNOLOGY" | "BUSINESS" | "WORLD" | "SCIENCE";

export interface NewsItem {
  id: string;
  title: string;
  source: string;
  link: string;
  publishedAt: string;
}

export type ApiErrorCode =
  | "AUTH_EXPIRED"
  | "PERMISSION_DENIED"
  | "MISSING_KEY"
  | "NETWORK_ERROR"
  | "UNKNOWN";

export interface ApiError {
  code: ApiErrorCode;
  message: string;
  status?: number;
}

export type ServiceCategoryId =
  | "ai_creative"
  | "workspace"
  | "communication"
  | "developer"
  | "lifestyle"
  | "custom";

export interface ServiceCategoryMeta {
  id: ServiceCategoryId;
  label: string;
  subtitle: string;
  iconName: string;
}

export interface GoogleServiceCard {
  id: string;
  name: string;
  category: ServiceCategoryId;
  tierBadge: string;
  features: string;
  url: string;
  iconName: string;
  /** 選配：嵌入於功能細項說明列（佔 1/4 寬度）的圖片相對路徑（`images/...`） */
  imagePath?: string;
  highlight?: boolean;
  isCustom?: boolean;
  createdAt?: string;
}

export interface WidgetLayoutItem {
  id: string;
  enabled: boolean;
  colSpan: 1 | 2;
}

export interface WidgetProps {
  demoMode: boolean;
  isAuthenticated: boolean;
  accessToken: string | null;
  credentials: WorkspaceCredentials;
  events: CalendarEventItem[];
  eventsLoading: boolean;
  eventsError: ApiError | null;
  onRefreshEvents: () => void;
  onCreateEvent: (input: CreateCalendarEventInput) => Promise<void>;
  messages: GmailMessageItem[];
  messagesLoading: boolean;
  messagesError: ApiError | null;
  onRefreshMessages: () => void;
  files: DriveFileItem[];
  filesLoading: boolean;
  filesError: ApiError | null;
  driveQuery: string;
  onDriveQueryChange: (q: string) => void;
  onRefreshFiles: () => void;
  quickNote: string;
  onQuickNoteChange: (val: string) => void;
  onReauthorize: () => void;
  onOpenSettings: () => void;
}

export interface DashboardWidgetDefinition {
  id: string;
  title: string;
  description: string;
  iconName: string;
  defaultColSpan: 1 | 2;
  defaultEnabled: boolean;
  requiredScopes?: string[];
  component: ComponentType<WidgetProps>;
}
