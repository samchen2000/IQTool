# Google 個人全能工作台 (Google Workspace All-in-One Dashboard)

![Status](https://img.shields.io/badge/status-v0.3.0-blue)
![Stack](https://img.shields.io/badge/stack-React%20%2B%20TypeScript%20%2B%20Tailwind%20CSS-38bdf8)
![Architecture](https://img.shields.io/badge/architecture-Pure%20Frontend%20SPA-22c55e)

一款極簡現代、支援響應式設計（RWD）與深淺色模式的**個人 Google 全能工作台**。整合 **Google Identity Services (GIS)**、**Calendar / Gmail / Drive API**、**Gemini AI 今日重點整理**，並內建 **Demo Mode（免憑證模擬預覽）** 與 **5 大分類 28 項 Google 生態系服務**快捷啟動目錄。

---

## 環境需求與安裝步驟

### 1. 系統環境
- **Node.js**：v20.0.0 以上（建議 LTS）
- **npm**：v10.0.0 以上

### 2. 安裝相依套件
```bash
npm install
```

### 3. 環境變數與 Google Cloud 憑證設定
本專案支援兩種設定方式：
1. **介面動態設定（推薦）**：啟動後點擊右上角「設定（齒輪圖示）」，填入 `Google Cloud OAuth Client ID`、`Google API Key`（選填）與 `Gemini API Key`（儲存於瀏覽器 `localStorage`）；或直接開啟 **Demo Mode** 免憑證預覽。
2. **環境變數範本（`.env.example`）**：可複製 `.env.example` 為 `.env`，預先填入 `VITE_GOOGLE_CLIENT_ID`、`VITE_GOOGLE_API_KEY`、`VITE_GEMINI_API_KEY`（**請勿將 `.env` 提交至 Git**）。

---

## 申請 Google Cloud OAuth 2.0 Client ID 完整步驟

請使用你的個人 Google 帳號登入 [Google Cloud Console](https://console.cloud.google.com/)，依序完成以下 6 個步驟：

### 步驟 1：建立或選擇專案
1. 點擊頁面左上角的**專案下拉選單** → 點擊 **「新增專案 (New Project)」**。
2. 輸入專案名稱（例如 `my-google-workspace-dashboard`），點擊 **「建立 (Create)」**。
3. 建立完成後，確認左上角已切換至剛建立的專案。

### 步驟 2：啟用所需的 3 項 Google API
在左側導覽選單前往 **「API 和服務 (APIs & Services)」→「程式庫 (Library)」**，依序搜尋並點擊 **「啟用 (Enable)」**：
1. **Google Calendar API**（讀取與快速新增行程）
2. **Gmail API**（讀取最新未讀與重要信件）
3. **Google Drive API**（搜尋與檢視最近編輯檔案）

### 步驟 3：設定 OAuth 同意畫面（Google Auth Platform）
1. 前往 **「Google Auth Platform」→「總覽 (Overview)」**（舊版介面為「API 和服務」→「OAuth 同意畫面」），點擊 **「開始使用 (Get started)」**。
2. **應用程式資訊**：填入應用程式名稱（例如 `My Personal Workspace`）與使用者支援電子郵件（填自己的 Gmail）。
3. **目標對象 (Audience)**：個人 Gmail 帳號選擇 **「外部 (External)」**。
4. **聯絡資訊**：填入自己的 Email，勾選同意政策後點擊 **「建立 (Create)」**。

### 步驟 4：將自己的帳號加入測試使用者（重要！）
因為個人專案預設處於「測試中 (Testing)」狀態，**未加入測試清單的帳號登入會被拒絕**：
1. 前往 **「Google Auth Platform」→「目標對象 (Audience)」**（或 OAuth 同意畫面頁面的 Test users 區塊）。
2. 在 **「測試使用者 (Test users)」** 點擊 **「+ ADD USERS」**。
3. 輸入你要登入工作台的 **個人 Gmail 信箱** 並儲存。

> **選配（設定權限範圍 Scopes）**：若介面要求預先勾選 Scopes，可加入：
> - `.../auth/userinfo.profile`、`.../auth/userinfo.email`
> - `https://www.googleapis.com/auth/gmail.readonly`
> - `https://www.googleapis.com/auth/calendar.events`
> - `https://www.googleapis.com/auth/drive.metadata.readonly`

### 步驟 5：建立 OAuth 2.0 用戶端 ID (Client ID)
1. 前往 **「Google Auth Platform」→「用戶端 (Clients)」**（或「API 和服務」→「憑證」→「+ 建立憑證」→「OAuth 用戶端 ID」）。
2. **應用程式類型 (Application type)**：選擇 **「網頁應用程式 (Web application)」**。
3. **名稱**：輸入 `Localhost Dashboard`。
4. **已授權的 JavaScript 來源 (Authorized JavaScript origins)**：點擊 **「+ 新增 URI」**，加入本機開發網址：
   - `http://localhost:5173`
   - （若未來使用其他 Port 或部署至正式網域，也一併加入，**注意結尾不要加斜線 `/`**）
5. **已授權的重新導向 URI (Authorized redirect URIs)**：本專案採用 GIS Token Client 彈窗模式，通常可留空；若需保險也可加入 `http://localhost:5173`。
6. 點擊 **「建立 (Create)」**，複製產出的 **用戶端 ID**（格式為 `xxxxxxxxxxxx-xxxxxxxxxxxxxxxx.apps.googleusercontent.com`）。

### 步驟 6：貼回本工作台並登入
1. 啟動本專案（`npm run dev`）並開啟 `http://localhost:5173`。
2. 點擊右上角 **「設定（齒輪圖示）」**。
3. 將步驟 5 複製的字串貼入 **「Google Cloud OAuth 2.0 Client ID」**，關閉 **Demo Mode**（或先儲存後再點登入），按下 **「儲存設定」**。
4. 點擊右上角 **「Google 登入」**，選擇你的 Google 帳號並勾選授權即可載入即時資料。

> **選配：取得 Gemini API Key（供「一鍵整理今日重點」使用）**
> 詳細步驟請見下方「申請 Google API Key 完整步驟」第 B 節。

### 常見 OAuth 授權錯誤排除
| 錯誤訊息 | 原因 | 解決方式 |
| --- | --- | --- |
| `Error 400: origin_mismatch` | 目前瀏覽器網址未加入白名單 | 確認「已授權的 JavaScript 來源」包含精確的 `http://localhost:5173`（不可有結尾 `/`），儲存後等待約 1～5 分鐘生效 |
| `Error 403: access_denied` | 應用程式處於測試狀態，登入帳號不在測試清單 | 回到步驟 4，將你的 Gmail 加入 **Test users** |
| 顯示「Google 尚未驗證這個應用程式」 | 個人測試專案正常提示 | 點擊左下角 **「進階 (Advanced)」→「前往 ...（不安全）」** 即可繼續授權自己的帳號 |

---

## 申請 Google API Key 完整步驟

本工作台的設定視窗包含兩組 API Key（可依需求申請）：
1. **Google Cloud API Key**：供前端 `gapi` 初始化與識別專案（選填）。
2. **Gemini API Key**：供「一鍵整理今日重點」呼叫 Gemini 模型使用（推薦申請）。

### A. 申請 Google Cloud API Key（Google Cloud Console）
1. 登入 [Google Cloud Console](https://console.cloud.google.com/)，確認左上角已切換到你建立的專案（與 OAuth 2.0 Client ID 同一專案）。
2. 左側選單前往 **「API 和服務 (APIs & Services)」→「憑證 (Credentials)」**。
3. 點擊上方 **「+ 建立憑證 (+ CREATE CREDENTIALS)」→「API 金鑰 (API key)」**。
4. 系統會立即產出一組以 `AIzaSy...` 開頭的金鑰，點擊複製按鈕保存。
5. **設定安全限制（強烈建議）**：點擊該金鑰名稱進入「編輯 API 金鑰」頁面：
   - **應用程式限制 (Application restrictions)**：選擇 **「網站 (Websites)」**，新增允許的 HTTP 參照網址：
     - `http://localhost:5173/*`
   - **API 限制 (API restrictions)**：選擇 **「限制金鑰 (Restrict key)」**，僅勾選 **Google Calendar API**、**Gmail API**、**Google Drive API**。
   - 點擊 **「儲存 (Save)」**（約 1～5 分鐘生效）。
6. 回到本工作台右上角 **「設定（齒輪圖示）」**，貼入 **「Google Cloud API Key」** 欄位並儲存。

### B. 申請 Gemini API Key（Google AI Studio）
1. 前往 [Google AI Studio — API Keys](https://aistudio.google.com/apikey) 並使用 Google 帳號登入。
2. 點擊 **「Create API key (建立 API 金鑰)」**，選擇既有或新建的 Google Cloud 專案。
3. 複製產出的金鑰（格式同為 `AIzaSy...`）。
4. 回到本工作台右上角 **「設定（齒輪圖示）」**，貼入 **「Gemini API Key」** 欄位並點擊 **「儲存設定」**。
5. 回到主畫面「快速筆記與 AI 摘要」卡片，點擊 **「一鍵整理今日重點」** 即可測試真實 Gemini AI 摘要。

> **安全提醒**：請勿將任何 `AIzaSy...` API Key 直接寫死在程式碼中或提交到公開 Git 儲存庫；本工作台僅將金鑰儲存於你本機瀏覽器的 `localStorage` 中。

---

## 啟動與執行指令

### Windows 一鍵啟動（推薦）
直接雙擊專案根目錄的 **[start_dashboard.bat](./start_dashboard.bat)**，系統會自動完成：
1. 首次檢查並安裝 `node_modules`（若尚未安裝）
2. 於背景視窗啟動 Python Google News RSS 代理伺服器（`http://127.0.0.1:5178`）
3. 啟動前端 Vite 伺服器（`http://localhost:5173`）並自動開啟瀏覽器

### 手動指令啟動
```bash
# 開發模式啟動（預設 http://localhost:5173）
npm run dev

# 啟動 Python Google News RSS 代理伺服器（預設 http://127.0.0.1:5178，供即時新聞卡片使用）
npm run news-server
# 或直接執行：python server/news_rss_server.py

# TypeScript 型別檢查與正式打包
npm run build

# 預覽正式打包結果
npm run preview

# 執行自動化單元與元件測試
npm test
```

---

## 文件導覽

- [USER_MANUAL.md](./USER_MANUAL.md) — 使用者操作手冊（介面導覽、Demo Mode、Google 登入、四大互動卡片、自訂卡片與 FAQ）
- [PRD.md](./PRD.md) — 產品需求文件（專案目標、MVP 功能清單、使用者流程、非功能需求）
- [DESIGN.md](./DESIGN.md) — 系統與視覺設計規範（技術棧、API 與資料模型、Notion/Linear 風格與 RWD 斷點、目錄結構）
- [AGENTS.md](./AGENTS.md) — AI 協作與開發守則（Coding Style、安全紅線與工作流程要求）

---

## 版本紀錄 (Changelog)

| 日期 | 版本 | 變更摘要 |
| --- | --- | --- |
| 2026-12-30 | `v0.3.0` | 於「個人即時工作台」新增 **即時新聞 (Google News RSS + Python)** Bento 互動卡片：新增純標準庫 Python RSS 代理 `server/news_rss_server.py`、設定 Vite `/api/news` Proxy、建立 `newsApi.ts` 與 `NewsCard.tsx`（支援 5 大主題切換、關鍵字搜尋與 Demo Mode）並註冊至 `widgetRegistry.ts`。 |
| 2026-12-30 | `v0.2.4` | 新增使用者操作手冊 `USER_MANUAL.md`，涵蓋快速啟動、介面總覽、Google 登入、四大互動卡片、Widget 管理、自訂功能卡片（含 `images/` 圖片選擇與 JSON 備份）與 FAQ。 |
| 2026-12-30 | `v0.2.3` | 新增 `src/data/imageRegistry.ts` 自動掃描 `images/` 所有圖片；將 28 張內建服務卡片嵌入對應圖片（位於功能細項說明列右側佔 `1/4` 寬度），並於「新增／編輯自訂功能卡片」彈窗加入可視化圖片選擇器。 |
| 2026-12-30 | `v0.2.2` | 於 `README.md` 補充完整的 **Google Cloud API Key**（含網站 HTTP Referrer 與 API 限制設定）與 **Gemini API Key** 申請步驟。 |
| 2026-12-30 | `v0.2.1` | 於 `README.md` 補充完整的 Google Cloud OAuth 2.0 Client ID 申請 6 步驟教學、Gemini API Key 取得方式與常見 OAuth 錯誤排除表。 |
| 2026-12-30 | `v0.2.0` | 依據 `DESIGN.md` 與 `AGENTS.md` 完成 Vite + React 19 + TypeScript + Tailwind CSS v4 專案骨架與完整功能實作：GIS OAuth 2.0 驗證、4 大 Bento 互動卡片（Calendar / Gmail / Drive / Notes+Gemini AI）、5 大分類 28 項 Google 服務目錄、可擴充自訂卡片（CRUD + 釘選 + JSON 匯入匯出）與可插拔 `WidgetRegistry`，並通過 `npm run build` 與 Vitest 測試。 |
| 2026-12-30 | `v0.1.1-alpha` | 擴充「可增加功能卡片」雙層架構設計：新增使用者介面自訂服務卡片（新增／編輯／刪除／釘選／隱藏／JSON 匯入匯出）與開發者可插拔 Bento `widgetRegistry` 註冊機制，同步更新 `PRD.md`、`DESIGN.md` 與 `AGENTS.md`。 |
| 2026-12-30 | `v0.1.0-alpha` | 依據 `Skill.md` 完成專案初始化四份核心設計文件（`PRD.md`、`DESIGN.md`、`AGENTS.md`、`README.md`），修正 OAuth 2.0 Scopes 定義並鎖定純前端 SPA 模組化架構。 |
