### 提示詞(1)
請幫我建立一個現代化、支援響應式設計（RWD）的「Google 個人全能工作台 (Google Workspace All-in-One Dashboard)」單頁式網頁應用程式（SPA），使用 React 與 Tailwind CSS 開發。

### 1. 核心驗證與環境設定
- 採用純前端架構（無需自建後端伺服器），整合 **Google Identity Services (GIS)** 進行 OAuth 2.0 登入驗證，並載入 **Google API Client Library (gapi)**。
- 在畫面右上角提供「Google 帳號登入 / 登出」按鈕，登入後顯示使用者的頭像與名稱。
- 在設定區塊提供一個輸入框，讓我可以動態貼上自己的 `Google Cloud OAuth Client ID` 與 `API Key`（並儲存在瀏覽器的 localStorage 中方便測試），同時提供「載入模擬測試資料 (Demo Mode)」的切換開關，讓我在還沒設定好 API 金鑰前也能預覽完整介面與互動效果。
- 申請的 OAuth Scopes 需包含：
  - `https://googleapis.com` (讀取信件)
  - `https://googleapis.com` (檢視與新增日曆行程)
  - `https://googleapis.com` (搜尋與檢視雲端硬碟檔案)

### 2. 介面佈局與視覺風格
- 採用類似 Notion 與 Linear 的極簡現代風格，支援深色/淺色模式切換。
- **左側邊欄（可收合）**：提供快速導覽與常用 Google 服務的外部快捷啟動按鈕（Docs, Sheets, Slides, Keep, Gemini, NotebookLM）。
- **主畫面（Bento Grid 便當盒卡片式排版）**：
  1. **今日行程卡片 (Google Calendar)**：抓取並顯示今日與未來 3 天的日曆行程（時間、標題、會議連結按鈕），並內建「快速新增行程」的簡易表單（輸入標題與時間即可呼叫 Calendar API 建立）。
  2. **重要收件匣卡片 (Gmail)**：抓取並顯示最新 5 封未讀或重要信件（寄件者、主旨、摘要），點擊可展開閱讀純文字內容。
  3. **最近檔案與搜尋卡片 (Google Drive)**：頂部有即時搜尋框（呼叫 Drive API 搜尋檔名），下方列出最近編輯的 6 個檔案，顯示檔案類型圖示（文件、試算表、簡報、PDF）與點擊直接開啟的連結。
  4. **快速筆記與 AI 摘要區 (整合 Gemini API)**：一個常駐的快速記事本，並附帶一顆「一鍵整理今日重點」按鈕，可將今日的行程與未讀信件標題傳送給 Gemini API，自動生成今日待辦建議。

### 3. 程式碼與錯誤處理要求
- 確保所有 API 呼叫都有完整的 `try-catch` 錯誤處理與 Loading 載入動畫（Skeleton 骨架屏）。
- 若 Token 過期或權限不足，顯示友善的提示訊息與重新授權按鈕。
- 請在程式碼註解中清楚標示出需要填入 Google Cloud 憑證的位置，並確保單一檔案結構清晰易於維護。

### 4. 包含的卡片

1. AI 創作與多媒體生成（核心亮點區）
這區最適合放在網頁最顯眼的位置，結合了對話、研究與影音生成工具：
* Gemini 應用程式 [免費 / Pro 進階]
	• 功能細項：對話問答、程式撰寫、深度研究（Deep Research）、排程任務（Tasks）。Pro 會員解鎖 Gemini Neon 深度分析與 1M 脈絡窗口。
* NotebookLM [免費 / Pro 擴充]
	• 功能細項：上傳 PDF/網頁/影片進行知識庫建構、自動生成摘要、語音導讀（Audio Overview）與精準問答。Pro 享有更高筆記本與來源數量上限。
* Google Flow [Pro 會員專屬]
	• 功能細項：AI 影音創作工作流平台，整合影片生成（如 Veo 模型）與視覺敘事編輯。
* Google Flow Music [Pro 會員專屬]
	• 功能細項：AI 音樂與配樂生成（對應 Lyria 模型），Pro 享有每月 10,000 點、同時 12 項生成任務與商業授權。
* Imagen / Nano Banana（圖像生成） [免費 / Pro 進階]
	• 功能細項：文字轉圖片、圖片局部重繪與風格編輯。

2. 雲端辦公與生產力（Workspace 套件）
這區是日常文書與協作的基礎，網頁設計上可標註「內建 Gemini 輔助」：
* Google 雲端硬碟 (Drive) [免費 15GB / Pro 5TB]
	* 功能細項：檔案儲存、跨裝置同步、權限分享、AI 檔案內容摘要與搜尋。
* Google 文件 (Docs) [免費 / 內建 AI]
	* 功能細項：雲端文書編輯、多人即時協作、AI 幫我寫（Help me write）與潤飾。
* Google 試算表 (Sheets) [免費 / 內建 AI]
	* 功能細項：數據處理、公式運算、圖表製作、AI 自動生成表格與數據分類。
* Google 簡報 (Slides) [免費 / 內建 AI]
	* 功能細項：線上簡報製作、版面設計、AI 生成簡報配圖與講稿。
* Google Vids [Workspace / Pro 專屬]
	* 功能細項：AI 協作式工作影片製作，可將文件直接轉為簡報影片、自動配音與剪輯。
* Google 表單 (Forms) [免費]
	* 功能細項：問卷調查、活動報名表、線上自動批改測驗。
• Google Keep [免費]
	* 功能細項：輕量級便利貼、待辦清單、語音轉文字筆記、圖片文字擷取（OCR）。

3. 溝通協作與時間管理
適合歸類為「日常聯繫與排程」區塊：
* Gmail [免費 / 內建 AI]
	* 功能細項：電子郵件收發、垃圾信過濾、AI 信件摘要與自動擬稿回覆。
* Google 日曆 (Calendar) [免費]
	* 功能細項：行程規劃、會議室預約、跨平台提醒、預約時間表（Appointment Schedules）。
* Google Meet [免費 / Pro 進階]
	* 功能細項：線上視訊會議、螢幕分享、即時翻譯字幕、AI 會議紀錄摘要。
* Google Chat [免費]
	* 功能細項：團隊即時通訊、專案討論空間（Spaces）與機器人串接。
* Google 通訊錄 (Contacts) [免費]
	* 功能細項：跨裝置聯絡人雲端備份、重複聯絡人合併。

4. 開發者、數據與自動化工具（極客專區）
這區針對網頁開發、程式執行與自動化腳本設計：
* Google AI Studio [免費 / Pro 高額度]
	* 功能細項：Gemini 系列模型測試、System Prompt 調整、取得 API Key 串接自家網頁或應用程式。
* Google Antigravity [免費 / Pro 高額度]
	* 功能細項：代理式（Agentic）AI 開發環境，協助自動化寫碼、除錯與專案建構。
* Google Colab [免費 / Pro 算力擴充]
	* 功能細項：雲端 Jupyter Notebook 環境、免設定執行 Python、免費與付費 GPU/TPU 算力（Pro 享每月 200 運算單位）。
* Google Apps Script [免費]
	* 功能細項：基於 JavaScript 的雲端腳本平台，可用來自動化串接 Gmail、Sheets、Drive 與外部 API。
* Google Sites (協作平台) [免費]
	* 功能細項：免寫程式（No-code）拖拉式快速建立內部網站或個人作品集。
* Google Analytics (GA4) & Search Console [免費]
	* 功能細項：網站流量數據分析、使用者行為追蹤、SEO 搜尋排名監控。

5. 生活導航、影音娛樂與搜尋入口
日常高頻使用的入口網站與生活工具：
* Google 搜尋 (Search) [免費 / AI 模式]
	* 功能細項：網頁資訊檢索、AI Overview 總結、鏡頭搜尋（Google Lens）。
* Google 地圖 (Maps) [免費]
	* 功能細項：即時路況導航、大眾運輸規劃、3D 街景、在地商家評論與清單收藏。
* Google 相簿 (Photos) [免費 / Pro AI 編輯]
	* 功能細項：照片影片自動備份、AI 人臉與物件搜圖、魔術修圖（Magic Editor）、Pro 享相片轉影片進階生成。
* Google 翻譯 (Translate) [免費]
	* 功能細項：130+ 語言即時文字翻譯、相機鏡頭即時翻譯、雙向語音對話翻譯。
* YouTube & YouTube Music [免費 / Pro 附帶 Lite 版]
	* 功能細項：長短影音觀看、創作者頻道管理、音樂串流播放（Pro 方案包含 YouTube Premium Lite 減少廣告權益）。

### 提示詞(2)
在google_integration_tool 資料夾下
1. 我要用 "images/"的圖片嵌入對應的卡片中, , 圖片位置在"功能細項說明"的這一列,佔1/4 的位置.
2. 新增自訂功能卡片中 增加一個"選擇圖片"的選項, 會讀取"images/"所有的圖片並顯示出來選擇.
