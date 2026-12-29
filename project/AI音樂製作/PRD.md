# PRD.md — Google Flow Music 提示詞與歌詞編輯器（Python GUI）產品需求文件

> **專案名稱**：FlowMusic Prompt & Lyrics Studio（Google Flow Music 桌面工作台）  
> **目標目錄**：`sam-study-web/學習資料/AI音樂製作/`  
> **參考基準**：[`Google_Flow_Music_教學說明.md`](Google_Flow_Music_教學說明.md) 與 Google Flow Music（Lyria 模型）官方功能  
> **文件狀態**：v1.0 規劃草案（尚未開始實作程式碼）

---

## 1. 產品願景與背景

使用 **Google Flow Music**（底層為 Google **Lyria** 音樂生成模型，支援 `48kHz` 立體聲輸出、對話式局部精修、跨輪歌詞編輯與 Stems 分軌匯出）時，創作者經常面臨以下痛點：
1. **提示詞結構容易遺漏**：忘記加上 `instrumental only, no vocals`、精準 BPM 或旁白頻段留白描述，導致 AI 誤生人聲或節奏失準。
2. **歌詞段落難以版本管理**：完整歌曲需要規劃 `[Intro]`、`[Verse]`、`[Chorus]`、`[Bridge]`、`[Outro]`，並經常需要針對特定段落改寫或翻譯而不破壞既有結構。
3. **對話式微調指令重複輸入**：換主唱性別、指定 `1:15～1:45` 局部改編、強化低頻或抽離人聲等指令每次都要重打。
4. **範本與專案無法系統化保存**：無法將不同影片專案（短劇配樂、科技展示、Lo-Fi 教學、人聲歌曲）的提示詞、歌詞與參考素材資訊存檔重用。

本工具以 **Python 原生桌面 GUI（Zero-Dependency `tkinter` / `ttk`）** 打造，提供一個**可下拉/勾選組合、可自由編輯、即時檢查並一鍵複製匯出**的 Google Flow Music 提示詞與歌詞工作台。

---

## 2. 目標使用者與核心使用情境

| 使用者角色 | 主要需求 | 典型操作流程 |
| :--- | :--- | :--- |
| **短影音 / 教學創作者** | 快速產出不含人聲、預留旁白空間的 BGM | 選擇範本（如「科技與光學產品展示」）→ 微調 BPM 與混音留白 → 檢查警示 → 一鍵複製貼到 Google Flow Music |
| **AI 歌曲創作者** | 結構化編排與編輯多段落歌詞，支援跨輪修改與多語翻譯 | 切換為「完整人聲歌曲」→ 在歌詞編輯器新增/排序段落並編輯歌詞 → 產生「局部改詞 / 保留旋律翻譯」對話指令 |
| **影像 / ISP 工程師（Sam）** | 為 Veo 3 關鍵幀、產品展示與個人影音保留一致的音樂設定檔 | 記錄參考圖片/音訊路徑 → 組合 6 要素提示詞 → 儲存為 JSON 專案檔或匯出 Markdown 筆記 |

---

## 3. 功能需求規劃（Functional Requirements）

### 3.1 提示詞建構器（Prompt Builder — 對應 Lyria 6 要素公式）
* **輸出格式切換**：
  * **快速原型格式（Quick Format）**：適合快速測試曲風與氛圍。
  * **進階精準格式（Structured Format）**：完整輸出 6 要素結構化英文提示詞。
* **6 大可選且可編輯模組**：
  1. **曲風與時代（Genre & Era）**：下拉選單 + 可複選融合標籤 + 自訂輸入欄（如 Cinematic Ambient、Lo-Fi Hip Hop、Synthwave、Indie Pop-Rock、Orchestral Hybrid）。
  2. **情緒與氛圍（Mood & Atmosphere）**：可複選情緒標籤（Melancholic、Uplifting、Nostalgic、Heroic、Cozy、Moody）+ 自由補充。
  3. **樂器配置（Instrumentation）**：依類別（鍵盤、弦樂、吉他/貝斯、打擊、合成器/管樂）快速勾選並支援質感修飾詞（如 `warm analog`、`solo acoustic`、`muted`）。
  4. **速度 BPM 與節奏（Tempo & Rhythm）**：數值輸入/滑桿（`40 ~ 200 BPM`）+ 情境區間快捷鍵（抒情 `65~85`、Lo-Fi `80~100`、科技 `110~125`、熱血 `125~140`）+ 節奏特色描述。
  5. **人聲設定 / 純演奏（Vocals / Instrumental）**：
     * 單選切換：`純背景音樂（Instrumental Only）` 或 `含人聲歌曲（Vocal Track）`。
     * 勾選純配樂時自動附加 `instrumental only, no vocals`。
     * 含人聲時可選擇性別、音色質感、和聲與演唱語言（繁體中文 / English / 日本語 / 雙語混合）。
  6. **結構與混音空間（Structure & Mix）**：可勾選 `clean mix leaving generous mid-range space for dialogue`（預留旁白空間）、`wide concert hall reverb`、`soft natural fade-out`、`loop-friendly arrangement` 等選項與能量起伏描述。

### 3.2 提示詞即時預覽與黃金守則檢核（Validator）
* **即時同步預覽區**：右側/下方提供可**手動二次編輯**的最終提示詞文字框（支援「鎖定手動編輯」開關，避免覆蓋使用者親手修改的句子）。
* **Dos & Don'ts 自動檢核**：
  * 若選擇「純配樂」卻出現 `song` 或缺乏 `no vocals` → 顯示黃色提醒與「一鍵修正」。
  * 若未填寫具體數字 BPM → 顯示建議補充 BPM。
  * 若偵測到疑似指名歌手/作曲家寫法（如 `in the style of ...`）→ 提示改用編曲元素描述，提高穩定度與合規性。

### 3.3 結構化歌詞編輯器（Lyrics Editor — 對應 Google Flow Music 歌詞與 Lyria 4 特性）
* **段落積木管理**：
  * 支援新增、刪除、複製、上移、下移段落：`[Intro]`、`[Verse 1]`、`[Pre-Chorus]`、`[Chorus]`、`[Verse 2]`、`[Bridge]`、`[Outro]` 及自訂標籤。
  * 每個段落皆可獨立填入歌詞文字，並可選填該段情緒/編曲備註（例如 `quiet piano`、`anthemic drums`、`whispered vocal`）。
* **多語與字數/行數統計**：
  * 即時顯示各段行數與總字數（支援中文字數 / 英文單字數切換參考），避免單段過長造成 AI 念白急促。
* **跨輪改詞與保留旋律翻譯指令（Lyria 4 Co-production）**：
  * 可指定單一段落產生 **「重寫該段歌詞」** 或 **「保留原旋律與伴奏並翻譯為目標語言」** 的對話指令，一鍵複製貼入 Google Flow Music。
* **純歌詞 / 含標籤預覽與匯出**：一鍵切換是否保留 `[Chorus]` 等結構標籤，支援單獨複製歌詞或與提示詞合併輸出。

### 3.4 三種輸入模式規劃區（Input Modes）
* 對應 Google Flow Music 網站功能，記錄本次創作起點：
  1. **文字對話輸入（Text Chat）**
  2. **哼唱與音訊參考（Sing-to-Song / Audio Reference）**：可選擇本地音訊檔路徑（`.wav`/`.mp3`/`.m4a`）作為備註，並自動產生搭配引導語（例如 *"Use this hummed melody as the chorus..."*）。
  3. **圖像與分鏡參考（Multimodal / Image Input）**：可選擇參考圖/Veo 3 關鍵幀路徑，記錄畫面冷暖色調與情緒關鍵字（如 `rainy night city`），自動帶入提示詞氛圍。
* *註*：本工具為**本機提示詞與歌詞工作台**，不會未經授權爬取或自動登入 Google 帳號；提供「開啟 Google Flow Music 網站」按鈕與檔案路徑提示，由使用者於瀏覽器內自行上傳音訊/圖片並貼上提示詞。

### 3.5 對話式 AI 製作人精修助理（Follow-up Editing Assistant）
* 內建 `Google_Flow_Music_教學說明.md` 第 4.1 節的 5 大類微調範本：
  * 更換主唱性別 / 樂器（`Change vocalist / swap instrument`）
  * 指定時間區間編曲（`From mm:ss to mm:ss, strip back / add...`）
  * 強化低頻 / 節奏顆粒（`Punchier bass / tighter snare`）
  * 曲風翻轉保留旋律（`Genre Flip`）
  * 分離人聲或重寫段落歌詞（`Isolate vocal stem / rewrite verse`）
* 提供參數填空欄位（時間起訖、目標樂器、目標曲風、目標段落），即時組合中英對照的追問指令並一鍵複製。

### 3.6 範本庫、專案存檔與匯出（Presets & Export）
* **內建 6 組實戰範本**（直接取自 `Google_Flow_Music_教學說明.md` 第 6 節）：
  1. 寫實情感短劇配樂（《無聲的肩膀》72 BPM）
  2. 科技與光學產品展示（115 BPM）
  3. 電影級史詩與大片過場（80 BPM）
  4. Lo-Fi 放鬆工作與程式教學（82 BPM）
  5. 賽博龐克 / 科幻工業風（122 BPM）
  6. 完整人聲歌曲（96 BPM，含預設段落歌詞範本）
* **自訂範本與專案管理**：儲存/讀取/另存/刪除 `.json` 專案檔，保留提示詞選項、手動微調結果、全部歌詞段落、輸入模式與微調紀錄。
* **匯出格式**：
  * **剪貼簿一鍵複製**：`複製提示詞`、`複製歌詞`、`複製完整創作包（Prompt + Lyrics）`、`複製精修指令`。
  * **檔案匯出**：`.txt`（純文字）、`.md`（結構化 Markdown 創作單，方便收入 `學習資料/`）、`.json`（完整專案備份）。
* **Stems 混音備忘**：於匯出面板附帶簡易提示（如 DaVinci Resolve / Premiere 旁白出現時將主旋律/鼓組下修 `-4 ~ -6 dB`）。

---

## 4. 非功能需求（Non-Functional Requirements）

1. **零外部依賴優先（Zero-Dependency Default）**：優先採用 Python 3.10+ 標準函式庫（`tkinter`、`ttk`、`json`、`pathlib`、`webbrowser`、`re`），無需 `pip install` 即可於 Windows 桌面直接啟動。
2. **效能與即時性**：下拉切換、勾選標籤、BPM 滑桿拖曳與歌詞編輯皆須在本地瞬間更新預覽（`< 50ms`），無卡頓或阻塞。
3. **資料安全與合規**：所有專案與範本僅儲存於使用者本機；不要求輸入 Google 帳號密碼、不內嵌任何 API Key，亦不繞過網站登入與驗證機制。
4. **中文排版與可讀性**：完整支援繁體中文與英文混排（`Microsoft JhengHei` / `Noto Sans TC` + `Consolas` / `JetBrains Mono`），所有 BPM、時間碼與字數採用等寬字體呈現。
5. **可擴充性**：引擎邏輯（提示詞組裝、規則檢核、存檔讀寫）與 GUI 介面分離，未來若欲改寫為 Web 版互動工具或串接官方 Lyria API，可直接重用核心邏輯。

---

## 5. 開發階段規劃（Milestones）

* **Phase 1 — MVP（核心可用版）**：
  * 暗房風格主視窗、6 要素提示詞建構器、Quick/Structured 格式切換、Dos & Don'ts 檢核、6 組內建範本、一鍵複製提示詞。
* **Phase 2 — 歌詞與精修工作台**：
  * 結構化歌詞段落編輯器（新增/排序/編輯/統計）、跨輪改詞與保留旋律翻譯指令產生器、對話式 AI 製作人精修指令庫。
* **Phase 3 — 專案持久化與多模態備忘**：
  * JSON 專案存檔/讀取、Markdown / TXT 匯出、音訊與圖片參考路徑記錄、開啟 Google Flow Music 網站捷徑。
* **Phase 4（可選延伸）**：
  * 若未來使用者有需求，可評估將提示詞與歌詞結構同步設計為 `ai_interactive/` 下的 HTML 互動產生器網頁。

---

## 6. 不在本次範圍內（Out of Scope）

* 直接自動化控制瀏覽器登入 Google 帳號或自動點擊生成按鈕。
* 未經官方授權之音訊下載、爬蟲或帳號額度繞過。
* 本機端音樂合成或取代 Google Lyria 模型推論。
* 本機 DAW 多軌混音或 Stems 波形剪輯功能。
