# PRD.md — Google 個人全能工作台 (Google Workspace All-in-One Dashboard)

> **文件版本**：v0.1.1-alpha  
> **建立日期**：2026-12-30  
> **產品型態**：純前端單頁式網頁應用程式（SPA，React + TypeScript + Tailwind CSS）  

---

## 1. 專案概述與目標 (Overview & Goals)

### 一句話核心價值
打造一個極簡、現代化且支援響應式設計（RWD）的**個人專屬 Google 全能工作台**，將 Google 行事曆、Gmail、雲端硬碟即時數據、Gemini AI 每日重點整理，以及 5 大類 28 項 Google 生態系工具整合於單一介面，免自建後端即可透過瀏覽器一站式管理日常工作與 AI 創作。

### 解決的痛點
1. **分頁碎片化**：日常需在 Calendar、Gmail、Drive、Keep、Gemini、NotebookLM、AI Studio、Colab 等十餘個分頁間頻繁切換。
2. **缺乏每日全局視角**：開啟電腦時難以在單一畫面同時掌握今日行程、未讀重要信件與最近編輯檔案。
3. **跨服務資訊整合耗時**：需手動彙整今日行程與信件才能規劃待辦事項，缺乏一鍵 AI 摘要輔助。
4. **開發與測試門檻**：未申請 Google Cloud OAuth 憑證前無法預覽介面，需提供免憑證的 **Demo Mode（模擬測試模式）**。

---

## 2. 目標受眾 (User Personas)

| 受眾角色 | 使用情境 | 核心需求 |
| --- | --- | --- |
| **個人知識工作者 / 專案經理** | 每日早晨快速檢視行程、重要信件、雲端文件與待辦重點 | 一站式 Bento Grid 總覽、快速新增行程、Gemini 一鍵整理今日待辦 |
| **AI 創作者 / 工程師（極客用戶）** | 頻繁使用 Gemini、NotebookLM、Google Flow、AI Studio、Antigravity、Colab、Apps Script | 依類別清晰分類的服務快速入口（標示免費 / Pro 方案）、深色模式、低干擾極簡介面 |

---

## 3. 核心功能清單 (MVP Feature List)

### P0 — 核心必備功能（MVP 第一階段）
1. **純前端 Google OAuth 2.0 驗證與憑證設定**
   - 整合 **Google Identity Services (GIS)** 與 **Google API Client Library (`gapi`)**。
   - 右上角提供「Google 帳號登入 / 登出」按鈕，登入後顯示使用者頭像與名稱。
   - 設定抽屜／彈窗支援動態輸入並儲存於 `localStorage`：
     - `Google Cloud OAuth Client ID`
     - `Google Cloud API Key`（供 `gapi` Discovery 使用）
     - `Gemini API Key`（供 Gemini AI 今日重點摘要使用）
   - 修正並採用完整標準 OAuth 2.0 Scopes：
     - `openid profile email`（讀取頭像與名稱）
     - `https://www.googleapis.com/auth/gmail.readonly`（讀取信件）
     - `https://www.googleapis.com/auth/calendar.events`（檢視與新增日曆行程）
     - `https://www.googleapis.com/auth/drive.metadata.readonly`（搜尋與檢視雲端硬碟檔案）
   - **Demo Mode（模擬測試資料）開關**：未填寫憑證時預設可開啟模擬模式，完整預覽所有卡片、互動表單與 AI 摘要效果。
2. **極簡現代介面與主題系統**
   - 參考 Notion / Linear 風格，支援**深色 / 淺色模式切換**（記憶於 `localStorage`）。
   - **可收合左側邊欄**：提供工作台分區導覽（總覽 / AI 創作 / 辦公 / 溝通 / 開發者 / 生活）與高頻工具快捷啟動（Docs、Sheets、Slides、Keep、Gemini、NotebookLM）。
3. **Bento Grid 四大即時工作台卡片**
   - **今日行程卡片 (Google Calendar)**：顯示今日與未來 3 天行程（時間、標題、會議連結按鈕），內建「快速新增行程」表單（輸入標題與起訖時間呼叫 Calendar API 建立）。
   - **重要收件匣卡片 (Gmail)**：顯示最新 5 封未讀或重要信件（寄件者、主旨、摘要），點擊展開閱讀純文字內文。
   - **最近檔案與搜尋卡片 (Google Drive)**：頂部即時搜尋框（呼叫 Drive API 搜尋檔名），下方顯示最近編輯的 6 個檔案（含 Docs/Sheets/Slides/PDF 類型圖示與外部開啟連結）。
   - **快速筆記與 AI 摘要卡片 (Gemini API)**：常駐本機自動儲存的快速記事本，附帶「**一鍵整理今日重點**」按鈕，將今日行程與未讀信件標題送至 Gemini API，生成條列式今日待辦建議。
4. **Google 生態系 5 大分類（28 項服務）快捷啟動目錄**
   - 依 5 大主題分區呈現，每張服務卡包含服務名稱、方案標籤（`免費` / `Pro 進階` / `Pro 專屬` / `內建 AI`）、功能細項與外部啟動連結，並支援關鍵字即時過濾：
     1. **AI 創作與多媒體生成（5 項）**：Gemini 應用程式、NotebookLM、Google Flow、Google Flow Music、Imagen / Nano Banana
     2. **雲端辦公與生產力（7 項）**：Drive、Docs、Sheets、Slides、Google Vids、Forms、Keep
     3. **溝通協作與時間管理（5 項）**：Gmail、Calendar、Meet、Chat、Contacts
     4. **開發者、數據與自動化工具（6 項）**：Google AI Studio、Google Antigravity、Colab、Apps Script、Google Sites、GA4 & Search Console
     5. **生活導航、影音娛樂與搜尋入口（5 項）**：Search、Maps、Photos、Translate、YouTube & YouTube Music
5. **可擴充功能卡片管理系統（新增自訂卡片＋可插拔互動 Widget）**
   - **前端介面新增／管理服務卡片**：
     - 提供「**+ 新增功能卡片**」按鈕與表單彈窗，使用者無須改程式碼即可新增任意工具卡片（填入名稱、分類、網址 URL、方案/自訂標籤、功能細項與圖示）。
     - 自訂卡片支援**編輯、刪除、釘選至左側邊欄**；內建 28 張卡片亦支援**隱藏／恢復顯示**。
     - 支援 **JSON 匯出／匯入卡片設定**，方便跨裝置備份與還原個人工作台配置。
   - **Bento 互動功能卡片管理（Widget Picker）**：
     - 提供「**+ 管理互動卡片**」開關面板，支援啟用／停用與調整 Bento 卡片顯示順序（如未來擴充 Google Tasks、Keep、番茄鐘、書籤牆等互動模組）。

### P1 — 體驗強化功能
- 所有 API 請求皆提供 **Skeleton 骨架屏載入動畫**與局部重新整理按鈕。
- Token 過期（HTTP `401`）或權限不足（HTTP `403`）時顯示明確錯誤卡片與「重新授權」按鈕。
- 支援鍵盤快速搜尋（`Ctrl/Cmd + K`）快速跳轉 28 項內建服務與使用者自訂卡片。

### P2 — 後續擴充（非 MVP 範圍）
- 支援滑鼠拖曳排序 Bento Grid 互動卡片與自訂分類排序。
- PWA 離線快取與桌面捷徑安裝。

---

## 4. 使用者流程 (User Flow)

```mermaid
flowchart TD
    A["開啟工作台網頁"] --> B{"是否已設定 OAuth Client ID？"}
    B -- "否（首次體驗）" --> C["預設啟用 Demo Mode<br/>完整預覽 4 大 Bento 卡片與 28 項服務"]
    C --> D["點擊右上角「設定」填入<br/>OAuth Client ID / API Key / Gemini Key"]
    B -- "是" --> E["點擊右上角「Google 登入」<br/>透過 GIS 進行 OAuth 2.0 授權"]
    D --> E
    E --> F["載入即時工作台（Skeleton -> 資料呈現）<br/>Calendar + Gmail + Drive + 快速筆記"]
    F --> G1["快速新增行程 / 展開信件 / 搜尋 Drive"]
    F --> G2["點擊「一鍵整理今日重點」<br/>呼叫 Gemini API 產出待辦建議"]
    F --> G3["瀏覽或搜尋 5 大類 28 項服務<br/>點擊開啟對應 Google 工具"]
    F --> H{"Access Token 是否過期？"}
    H -- "是 (401/403)" --> I["顯示友善提示與「重新授權」按鈕"] --> E
```

---

## 5. 非功能性需求 (Non-Functional Requirements)

1. **安全性與隱私保護**：
   - 純前端架構，所有使用者信件、行程與檔案內容僅在瀏覽器記憶體中處理，不經過任何第三方中繼伺服器。
   - `OAuth Access Token` **僅存於記憶體（React State）**，頁面關閉即失效，絕不寫入 `localStorage`。
   - 設定頁面清楚提醒使用者於 Google Cloud Console 設定 **Authorized JavaScript Origins** 與 **HTTP Referrer 限制**。
2. **效能與流暢度**：
   - 首次渲染（含 Demo Mode）於 `1 秒` 內完成；API 呼叫採 `Promise.allSettled` 並行載入，單一服務失敗不影響其餘卡片。
   - 搜尋框具備 Debounce（`300ms`），避免過度觸發 Drive API 請求配額。
3. **響應式設計（RWD）與相容性**：
   - 支援桌面（`>= 1280px`）、平板（`768px ~ 1279px`）與行動裝置（`< 768px`），側邊欄於小螢幕自動轉為抽屜模式。
   - 支援最新版 Chrome、Edge、Safari、Firefox。
4. **可維護性**：
   - 採用模組化 TypeScript 結構，分離資料定義、Google API 服務層與 UI 元件層，便於後續擴充與單元測試。
