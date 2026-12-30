# AGENTS.md — AI 協作與開發守則 (AI Agent Instructions)

> **適用專案**：Google 個人全能工作台 (`google_integration_tool`)  
> **依據文件**：`PRD.md`、`DESIGN.md`、`Skill.md`  

---

## 1. 專案上下文摘要 (Project Context)
本專案是一個**純前端單頁式網頁應用（React + TypeScript + Tailwind CSS + Vite）**，用於整合個人日常常用的 Google 服務：
- 透過 **Google Identity Services (GIS)** 與 **Google API (`gapi` / REST)** 存取 Calendar、Gmail、Drive。
- 透過 **Gemini API** 將今日行程、未讀信件與快速筆記一鍵整理為每日待辦重點。
- 內建 **Demo Mode（模擬測試資料）**，無憑證即可完整預覽所有卡片與互動流程。
- 下方收錄 **5 大分類、共 28 項 Google 生態系服務**快捷啟動卡片（AI 創作、雲端辦公、溝通協作、開發者工具、生活導航）。

執行任何開發或重構任務前，必須先閱讀 `PRD.md` 與 `DESIGN.md` 對齊規格。

---

## 2. Coding Style 與命名規範

1. **語言與型別安全**：
   - 全專案統一使用 **TypeScript**（嚴格模式 `strict: true`），禁止無故使用 `any`，所有 API 回應與元件 Props 必須明確定義於 `src/types/workspace.ts`。
2. **命名規範**：
   - React 元件檔案與元件名稱：`PascalCase`（例如 `CalendarCard.tsx`、`ServiceCatalog.tsx`）。
   - Custom Hooks：`camelCase` 且以 `use` 開頭（例如 `useWorkspaceData.ts`）。
   - 服務模組與資料檔：`camelCase`（例如 `calendarApi.ts`、`googleServices.ts`）。
   - 常數：`UPPER_SNAKE_CASE`（例如 `OAUTH_SCOPES`）。
3. **註解與介面文案**：
   - 程式碼註解、UI 文案與錯誤訊息一律使用**繁體中文**。
   - 所有涉及 Google Cloud OAuth Client ID、API Key、Gemini API Key 的設定點，必須加上明確註解（例如 `// [憑證設定位置] 請於設定視窗或 .env 填入 ...`）。
4. **樣式規範**：
   - 優先使用 Tailwind CSS Utility Classes，所有視覺元件必須同時相容深色（`dark:`）與淺色模式，禁止硬編碼單一主題色值。

---

## 3. 架構約束與禁區 (Guardrails & Restrictions)

1. **純前端與職責分離**：
   - **禁止**引入需要自建後端伺服器的框架（如 Express、Next.js API Routes）以維持純靜態部署特性。
   - **禁止**在 UI 元件（`src/components/`）中直接撰寫 `fetch()` 或操作 `gapi`；所有外部 API 呼叫與錯誤正規化必須集中於 `src/services/`。
   - **禁止**在 `src/data/googleServices.ts` 以外的地方硬編碼 28 項內建服務清單，確保單一資料來源（Single Source of Truth）。
   - **互動卡片一律走註冊機制**：未來新增任何 Bento 互動功能卡片（Widget），必須實作 `DashboardWidgetDefinition` 並註冊至 `src/registry/widgetRegistry.ts`，禁止在 `App.tsx` 中硬編碼條件分支。
   - **自訂卡片 URL 安全檢查**：使用者透過介面或 JSON 匯入新增自訂卡片時，必須強制驗證 URL 僅允許 `http://` 或 `https://` 協議，禁止 `javascript:` 等危險協議。
2. **憑證與 Token 安全紅線**：
   - **嚴禁**將真實的 `OAuth Client ID`、`API Key` 或 `Gemini API Key` 硬編碼並提交至程式碼庫（Git）。
   - **嚴禁**將 OAuth `access_token` 寫入 `localStorage` 或 `sessionStorage`；Access Token 僅允許保存於 React 記憶體狀態中。
   - OAuth Scopes 必須使用完整的官方 URI（`openid profile email`、`https://www.googleapis.com/auth/gmail.readonly`、`https://www.googleapis.com/auth/calendar.events`、`https://www.googleapis.com/auth/drive.metadata.readonly`），禁止使用不完整網域。
3. **強制錯誤處理與載入體驗**：
   - 所有非同步 API 呼叫必須包含 `try-catch`、`Skeleton` 載入狀態與友善錯誤提示；遇到 `401 / 403` 時必須顯示「重新授權」操作按鈕。
4. **不可任意更動之文件**：
   - 未經使用者同意，不得刪除或覆寫 `prompt.md` 與 `Skill.md`。

---

## 4. 工作流程要求 (Workflow Requirements)

1. **文件先行與同步更新**：
   - 新增服務卡片、調整 API Scope 或修改版面架構時，必須先同步更新 `PRD.md` 與 `DESIGN.md`。
   - 每次完成功能變更後，必須更新 `README.md` 的「版本紀錄 (Changelog)」。
2. **Demo Mode 同步維護**：
   - 任何新增至 Bento Grid 的即時資料欄位，都必須在 `src/data/demoData.ts` 補上對應模擬資料，確保 Demo Mode 永遠可完整預覽。
3. **驗證與測試要求**：
   - 專案建立後，每次提交或完成功能前必須執行：
     - `npm run build`（確保 TypeScript 編譯與 Vite 打包 0 錯誤）
     - `npm test`（確保 Vitest 服務層與元件測試全數通過）
