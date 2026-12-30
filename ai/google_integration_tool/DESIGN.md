# DESIGN.md — Google 個人全能工作台系統與視覺設計規範

> **對應需求文件**：`PRD.md` (v0.1.1-alpha)  
> **建立日期**：2026-12-30  

---

## 1. 系統架構與技術棧 (Architecture & Tech Stack)

本專案採**純前端單頁式應用（Pure-Frontend SPA）**架構，無需自建後端伺服器。所有 Google 服務資料直接由瀏覽器透過官方 OAuth 2.0 授權與 REST / `gapi` 端點存取。

```mermaid
flowchart TD
    UI["UI Layer (React 19 + TypeScript + Tailwind CSS)<br/>Sidebar / TopBar / Bento Grid / 28-Service Catalog / Settings Modal"]
    HOOKS["State & Hooks Layer<br/>useGoogleAuth / useWorkspaceData / useTheme / useSettings"]
    SVC["Service Adapter Layer (try-catch + Error Normalization)"]
    DEMO["Demo Mock Provider (模擬資料引擎)"]
    GIS["Google Identity Services (GIS OAuth 2.0)"]
    GAPI["Google APIs (Calendar v3 / Gmail v1 / Drive v3)"]
    GEMINI["Gemini API (generateContent REST)"]

    UI --> HOOKS
    HOOKS --> SVC
    SVC -- "Demo Mode = ON" --> DEMO
    SVC -- "Demo Mode = OFF" --> GIS
    SVC -- "Demo Mode = OFF" --> GAPI
    SVC -- "AI 摘要" --> GEMINI
```

### 技術選型

| 層級 | 選定技術 | 說明 |
| --- | --- | --- |
| 建置工具 | **Vite 6** | 毫秒級熱更新、原生支援 ES Modules 與靜態資源打包 |
| 前端框架 | **React 19 + TypeScript** | 強型別定義 API 回應與服務目錄，降低執行期錯誤 |
| 樣式系統 | **Tailwind CSS v4** | 原生支援 `class` 深淺色模式切換與精準 Bento Grid RWD 佈局 |
| 圖示庫 | **Lucide React** | 風格一致的極簡線條圖示（貼近 Notion / Linear 美學） |
| 驗證與 API | **GIS (`accounts.google.com/gsi/client`)** + **`gapi`** + **Fetch REST** | 透過 GIS Token Client 取得 Access Token，搭配標準 REST/gapi 呼叫 Calendar / Gmail / Drive / Gemini |
| 測試框架 | **Vitest + React Testing Library** | 驗證服務層資料解析、錯誤處理、Demo Mode 與核心互動元件 |

---

## 2. 資料結構與 API 設計 (Data Models & API Contracts)

### 2.1 本機儲存結構 (`localStorage`)
> **安全紅線**：僅儲存設定與使用者本機筆記，**禁止將 OAuth `access_token` 寫入 `localStorage`**。

| Key | 結構 / 型別 | 說明 |
| --- | --- | --- |
| `gw_dashboard_credentials` | `{ clientId: string; apiKey: string; geminiApiKey: string }` | 使用者動態輸入的 Google Cloud 與 Gemini 憑證 |
| `gw_dashboard_demo_mode` | `"true" \| "false"` | 是否啟用模擬測試資料模式（未設定 Client ID 時預設 `"true"`） |
| `gw_dashboard_theme` | `"dark" \| "light"` | 深色 / 淺色介面偏好 |
| `gw_dashboard_quick_note` | `string` | 快速記事本內容（自動防抖儲存） |
| `gw_dashboard_custom_cards` | `GoogleServiceCard[]` | 使用者自行新增／編輯的功能服務卡片清單 |
| `gw_dashboard_hidden_cards` | `string[]` | 使用者選擇隱藏的內建服務卡片 ID 清單 |
| `gw_dashboard_pinned_cards` | `string[]` | 釘選至左側邊欄的卡片 ID 清單 |
| `gw_dashboard_widget_layout` | `{ id: string; enabled: boolean; colSpan: 1 \| 2 }[]` | Bento Grid 互動卡片的啟用狀態、順序與寬度配置 |

### 2.2 核心 TypeScript 資料模型

```ts
export interface GoogleUserProfile {
  name: string;
  email: string;
  picture: string;
}

export interface CalendarEventItem {
  id: string;
  summary: string;
  start: string;        // ISO 8601
  end: string;          // ISO 8601
  isAllDay: boolean;
  htmlLink?: string;
  hangoutLink?: string; // Google Meet 會議連結
}

export interface GmailMessageItem {
  id: string;
  from: string;
  subject: string;
  snippet: string;
  bodyText: string;     // 點擊展開閱讀的純文字內容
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

export type ServiceCategoryId =
  | "ai_creative"
  | "workspace"
  | "communication"
  | "developer"
  | "lifestyle"
  | "custom";

export interface GoogleServiceCard {
  id: string;
  name: string;
  category: ServiceCategoryId;
  tierBadge: string;      // 例如 "免費 / Pro 進階"、"Pro 會員專屬"、"自訂"
  features: string;       // 功能細項描述
  url: string;            // 外部啟動連結（需通過 http/https URL 驗證）
  iconName: string;       // Lucide icon 識別名（從安全白名單圖示表解析）
  highlight?: boolean;
  isCustom?: boolean;     // true 表示使用者自訂卡片，支援編輯與刪除
  createdAt?: string;     // ISO 時間戳記
}

export interface DashboardWidgetDefinition {
  id: string;                                  // 例如 "calendar" | "gmail" | "drive" | "notes_ai"
  title: string;                               // 卡片顯示標題
  description: string;                         // 卡片功能簡介（顯示於 Widget Picker）
  iconName: string;                            // Lucide icon 識別名
  defaultColSpan: 1 | 2;                       // Bento Grid 預設欄位寬度
  defaultEnabled: boolean;                     // 首次載入是否預設啟用
  requiredScopes?: string[];                   // 若需額外 Google OAuth Scope 可於此宣告
  component: React.ComponentType<WidgetProps>; // 實際渲染元件
}
```

### 2.3 Google OAuth 2.0 與外部 API 端點規格

1. **OAuth 2.0 Scopes（GIS `initTokenClient`）**：
   - `openid profile email`
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/calendar.events`
   - `https://www.googleapis.com/auth/drive.metadata.readonly`
2. **Google Calendar API v3**：
   - 讀取今日起未來 3 天行程：`GET https://www.googleapis.com/calendar/v3/calendars/primary/events?timeMin=...&timeMax=...&singleEvents=true&orderBy=startTime`
   - 快速新增行程：`POST https://www.googleapis.com/calendar/v3/calendars/primary/events`
3. **Gmail API v1**：
   - 列出最新 5 封未讀或重要信件：`GET https://gmail.googleapis.com/gmail/v1/users/me/messages?q=is:unread OR is:important&maxResults=5`
   - 取得信件內容：`GET https://gmail.googleapis.com/gmail/v1/users/me/messages/{id}?format=full`（解析 `payload.parts` 的 `text/plain` 並做 UTF-8 Base64URL 解碼）
4. **Google Drive API v3**：
   - 最近編輯 6 筆或即時搜尋：`GET https://www.googleapis.com/drive/v3/files?pageSize=6&orderBy=modifiedTime desc&q=trashed=false [and name contains '...']&fields=files(id,name,mimeType,modifiedTime,webViewLink)`
5. **Gemini API（今日重點摘要）**：
   - `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={geminiApiKey}`
   - 輸入：今日行程標題與時間、最新未讀信件主旨、使用者快速筆記。
   - 輸出：結構化繁體中文「今日待辦建議與優先級清單」。

### 2.4 統一錯誤處理模型
所有服務呼叫皆包裹 `try-catch` 並轉譯為結構化 `ApiError`：
- `AUTH_EXPIRED`（`401`）：顯示「登入憑證已過期」提示與**一鍵重新授權按鈕**。
- `PERMISSION_DENIED`（`403`）：顯示「權限不足或 API 尚未在 Google Cloud 啟用」指引與重新授權按鈕。
- `MISSING_KEY`：提示開啟設定填寫 API Key 或切換 Demo Mode。
- `NETWORK_ERROR` / `UNKNOWN`：顯示精簡錯誤訊息與局部「重試」按鈕。

### 2.5 可擴充功能卡片雙層架構 (Extensible Card System)
為了同時滿足「**使用者零程式碼新增自訂卡片**」與「**開發者快速擴充新互動 Widget**」，設計兩層擴充機制：

1. **使用者自訂服務卡片（Runtime Dynamic Cards）**：
   - `useCustomCards` Hook 負責整合內建 `BUILTIN_GOOGLE_SERVICES`（28 張）與 `localStorage` 中的 `gw_dashboard_custom_cards`。
   - 提供完整 CRUD：`addCard()`、`updateCard()`、`deleteCard()`、`toggleHideBuiltin()`、`togglePinToSidebar()`、`exportCardsJson()`、`importCardsJson()`（匯入前驗證 Schema 與 URL 僅允許 `http:` / `https:`，防範 `javascript:` XSS）。
   - 介面透過 `AddCardModal` 提供表單輸入與預設安全圖示選擇器（`iconRegistry.ts`）。
2. **開發者可插拔 Bento 互動卡片（Pluggable Widget Registry）**：
   - 集中註冊於 `src/registry/widgetRegistry.ts`（預設註冊 `calendar`、`gmail`、`drive`、`notes_ai` 四張互動卡片）。
   - `App.tsx` 依 `gw_dashboard_widget_layout` 動態渲染已啟用的 Widget；使用者可透過 `WidgetPickerModal` 自由勾選啟用／停用、上移／下移順序或切換半寬（`colSpan: 1`）／全寬（`colSpan: 2`）。
   - 後續新增功能卡片（如 Google Tasks、番茄鐘、API 監控）僅需新增元件檔並在 `widgetRegistry.ts` 註冊一筆定義即可，不須改動主版面邏輯。

---

## 3. UI/UX 設計規範 (Visual & Interaction Spec)

### 3.1 視覺風格與色彩系統（Notion × Linear 極簡風）

| 語意角色 | 深色模式 (Dark — 預設) | 淺色模式 (Light) |
| --- | --- | --- |
| 主背景 (`bg-canvas`) | `#0B0D11` | `#F8F9FB` |
| 卡片背景 (`bg-surface`) | `#13161C` | `#FFFFFF` |
| 次要區塊 / Hover (`bg-elevated`) | `#1B1F27` | `#F1F3F6` |
| 邊框 (`border-subtle`) | `#262B36` | `#E5E7EB` |
| 主文字 (`text-primary`) | `#F3F4F6` | `#111827` |
| 次要文字 (`text-secondary`) | `#9CA3AF` | `#6B7280` |
| 強調色 (`accent`) | `#3B82F6`（Google Blue 科技感） | `#2563EB` |
| Pro 標籤色 (`badge-pro`) | `#8B5CF6`（柔和紫漸層） | `#7C3AED` |
| 警告 / 錯誤 (`danger`) | `#EF4444` | `#DC2626` |

### 3.2 字體與層級
- **字體家族**：`"Inter", "Noto Sans TC", "Microsoft JhengHei UI", system-ui, sans-serif`；程式碼與憑證輸入框使用 `"JetBrains Mono", "Consolas", monospace`。
- **層級**：頁首標題 `20px / 600`、分區標題 `16px / 600`、卡片標題 `14px / 600`、正文 `13px / 400`、徽章與輔助資訊 `11px / 500`。

### 3.3 響應式斷點 (RWD) 與佈局
- **桌面 (`>= 1280px`)**：左側固定可收合邊欄（展開 `240px` / 收合 `68px`）+ 主畫面 Bento Grid 採 `12 欄` 網格（上方 4 大即時卡片採 `2×2` 等高卡片；下方 5 大服務目錄每列 `3~4 張` 卡片）。
- **平板 (`768px ~ 1279px`)**：側邊欄預設收合；Bento Grid 改為 `2 欄`；服務目錄每列 `2 張` 卡片。
- **行動裝置 (`< 768px`)**：側邊欄轉為頂部漢堡選單抽屜；所有卡片單欄垂直堆疊。

### 3.4 互動回饋規範
- **載入狀態**：所有即時卡片在 API 請求期間呈現對應結構的 **Skeleton 骨架屏動畫**（`animate-pulse`），絕不顯示空白畫面。
- **Demo Mode 標識**：啟用模擬模式時，頂部顯示低調的 `Demo Mode` 膠囊徽章，方便隨時切換回真實 Google 帳號資料。

---

## 4. 目錄結構規劃 (Directory Structure)

```text
google_integration_tool/
├── PRD.md                           # 產品需求文件
├── DESIGN.md                        # 本系統與視覺設計文件
├── AGENTS.md                        # AI 協作與開發守則
├── README.md                        # 專案入口與使用說明
├── prompt.md                        # 原始需求提示詞紀錄
├── Skill.md                         # 文件初始化技能規範
├── index.html                       # SPA 入口（載入 GIS 與 gapi script）
├── package.json
├── vite.config.ts
├── tsconfig.json
├── .env.example                     # 可選預設環境變數範本
└── src/
    ├── main.tsx                     # React 進入點
    ├── App.tsx                      # 主版面組合（Sidebar + TopBar + Bento + Catalog）
    ├── index.css                    # Tailwind CSS 與主題變數
    ├── types/
    │   └── workspace.ts             # 所有資料模型與 ApiError 型別定義
    ├── data/
    │   ├── googleServices.ts        # 5 大分類 28 項內建 Google 服務目錄
    │   ├── iconRegistry.ts          # 安全 Lucide 圖示名稱對照表（供卡片與新增表單選擇）
    │   └── demoData.ts              # Demo Mode 模擬行程、信件、檔案與 AI 摘要
    ├── registry/
    │   └── widgetRegistry.ts        # Bento 互動功能卡片註冊中心（支援未來插拔擴充）
    ├── services/
    │   ├── googleAuth.ts            # GIS OAuth 2.0 登入、登出、Token 管理
    │   ├── calendarApi.ts           # Calendar v3 讀取與新增行程
    │   ├── gmailApi.ts              # Gmail v1 讀取未讀/重要信件與純文字解碼
    │   ├── driveApi.ts              # Drive v3 最近檔案與即時搜尋
    │   └── geminiApi.ts             # Gemini API 今日重點摘要
    ├── hooks/
    │   ├── useSettings.ts           # localStorage 憑證、Demo Mode、快速筆記
    │   ├── useTheme.ts              # 深色 / 淺色模式切換
    │   ├── useCustomCards.ts        # 自訂功能卡片 CRUD、釘選、隱藏與 JSON 匯入/匯出
    │   ├── useWidgetLayout.ts       # Bento 互動卡片啟用、順序與欄寬管理
    │   └── useWorkspaceData.ts      # 整合 Calendar / Gmail / Drive 載入與錯誤狀態
    └── components/
        ├── layout/
        │   ├── Sidebar.tsx          # 可收合左側邊欄與快捷啟動（含釘選卡片）
        │   └── TopBar.tsx           # 搜尋、Demo 開關、主題切換、登入/頭像、設定鈕
        ├── widgets/
        │   ├── CalendarCard.tsx     # 今日行程卡片 + 快速新增行程表單
        │   ├── GmailCard.tsx        # 重要收件匣卡片 + 點擊展開閱讀
        │   ├── DriveCard.tsx        # 最近檔案與即時搜尋卡片
        │   ├── NotesAiCard.tsx      # 快速筆記 + Gemini 一鍵整理今日重點
        │   └── WidgetPickerModal.tsx # Bento 互動卡片啟用／排序管理彈窗
        ├── catalog/
        │   ├── ServiceCatalog.tsx   # 5 大分類 + 自訂分類服務卡片目錄
        │   └── AddCardModal.tsx     # 新增 / 編輯自訂功能卡片表單彈窗
        ├── common/
        │   ├── SkeletonCard.tsx     # 統一骨架屏載入元件
        │   └── ErrorBanner.tsx      # 友善錯誤提示與重新授權 / 重試按鈕
        └── settings/
            └── SettingsModal.tsx    # Google Cloud Client ID / API Key / Gemini Key 設定彈窗
```
