# FlowMusic Prompt & Lyrics Studio（規劃中）

以 **Python 原生 GUI（`tkinter` / `ttk`）** 設計的 **Google Flow Music（Lyria）提示詞與歌詞編輯工作台**，依據 [`Google_Flow_Music_教學說明.md`](Google_Flow_Music_教學說明.md) 與 Google Flow Music 網站功能規劃。

> **目前狀態**：已完成 **FlowMusic Prompt & Lyrics Studio v1.0**（Python 3.10+ 原生 `tkinter` 桌面工作台），並已建立 `Record/`、`Lyrics/`、`Style/`、`Remix/` 四大資料庫資料夾與示範資料。

---

## 1. 核心規劃特色

* **Lyria 黃金 6 要素提示詞建構器**：以可勾選、可選擇、可編輯的表單快速組合「曲風與時代 / 情緒與氛圍 / 樂器配置 / BPM 與節奏 / 人聲或純配樂 / 結構與混音空間」，支援 **Quick** 與 **Structured** 雙格式。
* **即時檢核（Dos & Don'ts Validator）**：自動提醒漏填 BPM、純配樂誤寫 `song` 或缺乏 `no vocals`、以及疑似直接點名歌手/作曲家等問題。
* **結構化歌詞編輯器**：支援 `[Intro]`、`[Verse]`、`[Pre-Chorus]`、`[Chorus]`、`[Bridge]`、`[Outro]` 段落增刪排序、字數/行數統計，並對應 Lyria 4 產生「**局部重寫歌詞**」與「**保留原旋律翻譯**」對話指令。
* **對話式精修指令庫**：內建換主唱/樂器、指定時間區間編曲（如 `1:15～1:45`）、強化低頻、曲風翻轉、分離人聲等中英對照指令產生器。
* **內建 6 組實戰範本**：涵蓋短劇配樂、科技光學展示、史詩大片過場、Lo-Fi 放鬆工作、賽博龐克科幻與完整人聲歌曲，並支援 JSON 專案存檔與 TXT / Markdown 匯出。
* **零外部依賴**：僅使用 Python 3.10+ 標準函式庫，無需 `pip install`。

---

## 2. 本資料夾文件與預計目錄結構

```text
學習資料/AI音樂製作/
├── Google_Flow_Music_教學說明.md   # 既有教學與提示詞範本（權威內容來源）
├── PRD.md                          # 產品需求文件（功能、情境、里程碑）
├── DESIGN.md                       # GUI 設計規範（暗房配色、線框圖、微互動）
├── AGENTS.md                       # AI 開發協作規範（架構、零依賴與驗收標準）
├── README.md                       # 本文件
│
├── Record/                         # 資料庫：完整音樂專案與創作紀錄（.json / .md）
├── Lyrics/                         # 資料庫：結構化歌詞段落範本（.json）
├── Style/                          # 資料庫：Lyria 6 要素曲風/提示詞範本（.json）
├── Remix/                          # 資料庫：對話式精修/改編指令範本（.json）
│
└── flow_music_studio/              # Python GUI 應用程式目錄
    ├── main.py                     # 主程式進入點
    ├── theme.py                    # 暗房主題與色彩常數
    ├── models.py                   # 資料結構定義
    ├── prompt_engine.py            # 提示詞組裝、檢核與精修指令純邏輯引擎
    ├── storage.py                  # 四大資料庫讀寫與 TXT/MD 匯出
    ├── data/
    │   └── default_presets.json    # 內建 6 要素選項字典
    └── ui/
        ├── __init__.py
        ├── prompt_builder.py       # Tab 1：提示詞建構（串接 Style/）
        ├── lyrics_editor.py        # Tab 2：結構化歌詞編輯（串接 Lyrics/）
        ├── editing_assistant.py    # Tab 3：對話精修指令（串接 Remix/）
        ├── input_modes.py          # Tab 4：三種輸入模式備忘
        └── preview_panel.py        # 右側：即時預覽、檢核與複製/匯出
```

---

## 3. 預計執行方式（實作完成後）

```powershell
# 確認 Python 3.10+ 環境（無需安裝任何第三方套件）
python --version

# 啟動桌面工作台
python "d:\IQ app\GitHUB\sam-study-web\學習資料\AI音樂製作\flow_music_studio\main.py"
```

---

## 4. 預計快捷鍵（詳見 `DESIGN.md`）

| 快捷鍵 | 功能 |
| :--- | :--- |
| `Ctrl+S` | 儲存目前專案（`.json`） |
| `Ctrl+O` | 載入既有專案（`.json`） |
| `Ctrl+Shift+C` | 複製最終提示詞至剪貼簿 |
| `Ctrl+Shift+L` | 複製結構化歌詞至剪貼簿 |

---

## 5. 版本紀錄（Changelog）

* **v1.0.0（2026-12-28）**
  * 實作完成 **FlowMusic Prompt & Lyrics Studio** Python GUI（零外部依賴 `tkinter`/`ttk` 暗房主題）。
  * 建立 `Record/`、`Lyrics/`、`Style/`、`Remix/` 四大資料庫資料夾並內建示範範本（6 組 Style、1 組 Lyrics、5 組 Remix、1 組 Record）。
* **v0.1.0（2026-12-28）**
  * 完成 Google Flow Music Python GUI 規劃文件：`PRD.md`、`DESIGN.md`、`AGENTS.md`、`README.md`。
