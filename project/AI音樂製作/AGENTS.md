# AGENTS.md — AI 開發協作與程式碼規範（FlowMusic Studio）

本文件規範 AI 程式設計助手在實作與維護 **Google Flow Music 提示詞與歌詞編輯器（Python GUI）** 時，必須遵守的架構邊界、技術棧限制與驗收標準。

---

## 1. 權威參考文件（Source of Truth）

實作或修改任何程式前，必須優先參照同目錄下的文件：
* **`Google_Flow_Music_教學說明.md`**：提示詞 6 要素公式、Dos & Don'ts、6 組實戰範本與對話精修指令的內容來源。
* **`PRD.md`**：功能範圍、使用者情境與分階段開發目標（Phase 1～3）。
* **`DESIGN.md`**：暗房配色、字體、雙欄版面線框與微互動體驗標準。
* **`README.md`**：建議目錄結構、執行方式與版本紀錄。

---

## 2. 技術棧與依賴鐵律

1. **零外部依賴原則（Zero-Dependency Default）**：
   * 預設僅使用 Python 3.10+ 標準函式庫：`tkinter`、`tkinter.ttk`、`tkinter.filedialog`、`tkinter.messagebox`、`json`、`dataclasses`、`pathlib`、`re`、`webbrowser`、`datetime`、`ctypes`（Windows DPI 選用）。
   * 未經使用者明確要求，**禁止**引入 `PyQt`、`PySide`、`wxPython`、`customtkinter`、`requests`、`selenium` 或 `playwright`。
2. **禁止未授權自動化與網路操作**：
   * 本專案為**純本機提示詞與歌詞工作台**。
   * **嚴禁**撰寫任何自動登入 Google 帳號、爬取網頁、繞過驗證或要求使用者輸入帳號密碼/Cookie 的程式碼。
   * 導向外部網站僅可使用 `webbrowser.open(...)`。
3. **跨資料夾隔離**：
   * 本工具所有程式碼與設定檔僅放置於 `學習資料/AI音樂製作/` 下的獨立子資料夾（如 `flow_music_studio/`），**不得**改動上層 `sam-study-web` 網站的 `css/`、`js/`、`study_notes/`、`isp_tuning/` 或入口 `.html`。

---

## 3. 架構分層與職責分離

實作時必須將「純邏輯引擎」與「Tkinter GUI 元件」嚴格分離：

```text
flow_music_studio/
├── main.py                     # 程式進入點、高 DPI 設定、主視窗組裝
├── theme.py                    # DESIGN.md 色彩常數與 ttk 主題設定
├── models.py                   # MusicProject / PromptConfig / LyricSection 資料模型
├── prompt_engine.py            # 純函數：提示詞組裝、Dos & Don'ts 檢核、精修與翻譯指令生成
├── storage.py                  # JSON 讀寫、TXT / Markdown 匯出、路徑安全處理
├── data/
│   └── default_presets.json    # 選項字典、6 組預設範本與精修指令模板
└── ui/
    ├── __init__.py
    ├── prompt_builder.py       # Tab 1：Lyria 6 要素提示詞建構器
    ├── lyrics_editor.py        # Tab 2：結構化歌詞編輯器
    ├── editing_assistant.py    # Tab 3：對話式精修指令產生器
    ├── input_modes.py          # Tab 4：三種輸入模式與參考檔案備忘
    └── preview_panel.py        # 右側：即時預覽、鎖定開關、檢核列表與複製/匯出動作列
```

* **`prompt_engine.py` 鐵律**：不得 `import tkinter`；所有函數須為可獨立單元測試的純函數（Pure Functions），並附帶 Type Hints 與簡潔繁體中文 docstring。
* **`theme.py` 鐵律**：GUI 元件中禁止到處寫死 Hex 色碼，必須統一引用 `theme.COLORS[...]` 或定義好的 ttk style。
* **狀態管理**：使用單一 `ProjectState` 透過回呼（callback）同步更新右側預覽與底部狀態列，避免各 Tab 各自維護矛盾狀態。

---

## 4. 程式品質與安全性要求

1. **檔案編碼統一**：所有 `.json`、`.txt`、`.md` 讀寫一律明確指定 `encoding="utf-8"`（Windows 環境避免預設 `cp950` 造成亂碼或 `UnicodeEncodeError`）。
2. **例外處理**：載入損毀或欄位缺失的 JSON 專案檔時，必須捕獲 `OSError` / `json.JSONDecodeError` / `KeyError` 並以繁體中文友善提示，不可讓整個 GUI 崩潰。
3. **路徑安全**：使用 `pathlib.Path` 處理相對路徑（如讀取 `data/default_presets.json` 應相對於 `__file__` 定位，確保從任何工作目錄啟動 `main.py` 皆能正常運作）。
4. **命名規範**：
   * 模組與檔名：`snake_case.py`
   * 類別：`PascalCase`
   * 函數與變數：`snake_case`
   * 常數：`UPPER_SNAKE_CASE`

---

## 5. 驗收標準（Definition of Done）

每次完成功能實作或修改後，必須執行以下檢查：
1. **語法與匯入檢查**：執行 `python -m py_compile` 通過所有 `.py` 檔案。
2. **核心引擎無 GUI 驗證**：於命令列直接測試 `prompt_engine.py`（含純配樂必含 `instrumental only, no vocals`、BPM 格式、結構化歌詞合併、Dos & Don'ts 警告與翻譯指令產生）。
3. **實際啟動驗證**：確認從根目錄與子目錄執行 `python main.py` 皆可正常載入 `default_presets.json`，且無 traceback 錯誤。
4. **文件同步**：若新增或調整設定欄位、快捷鍵或匯出格式，須同步更新本資料夾內的 `README.md`。
