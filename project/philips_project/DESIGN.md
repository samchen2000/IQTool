# DESIGN — Philips Project 系統與技術設計文件

> **專案名稱**：Philips IQ Tool  
> **對應需求文件**：`PRD.md` (v1.1)  
> **文件版本**：v1.1  
> **最後更新**：2026-12-10  

---

## 1. 系統架構總覽 (Architecture Overview)

本工具採用**分層解耦架構（Layered Architecture）**，將核心資料模型、指令目錄、序列埠 I/O 與攝影機擷取邏輯獨立於 `core/` 層，不依賴 `PySide6`，確保高可測性與可維護性。

```mermaid
flowchart TD
    UI["UI Layer (PySide6 GUI: MainWindow, ImageViewer, SerialConsole, CommandPanel)"]
    WORKERS["App Workers (QThread: CameraWorker, SerialReaderWorker)"]
    CORE_CMD["Core: Command Catalog (16 IQ/Light Commands, Examples, AWB Warning Guard)"]
    CORE_SER["Core: SerialService (pyserial wrapper, COM discovery, line-ending encoding)"]
    CORE_CAM["Core: CameraService (OpenCV UVC discovery, capture, BGR->RGB conversion)"]

    UI --> WORKERS
    UI --> CORE_CMD
    WORKERS --> CORE_SER
    WORKERS --> CORE_CAM
```

### 各層職責邊界
1. **Core Layer (`src/philips_iq_tool/core/`)** — **嚴禁 import `PySide6`**：
   * `commands.py`：定義 `CommandSpec`、`AWB_NOTES` 與 `COMMAND_CATALOG`（16 條指令完整規格、範例與危險指令檢查 `check_command_warning()`）。
   * `serial_service.py`：封裝 `pyserial` 的 COM 埠列舉、常用 Baud Rate 清單、連線/斷線、資料收發與換行符號格式化；支援依賴注入（便於單元測試使用 Mock Serial）。
   * `camera_service.py`：封裝 OpenCV UVC 相機列舉、開關、解析度設定與影格擷取（統一轉換為 RGB `numpy.ndarray`）；支援依賴注入（便於單元測試使用 Mock Capture）。
2. **Application Worker Layer (`src/philips_iq_tool/app/`)**：
   * `workers.py`：使用 `PySide6.QtCore.QThread` 實作 `CameraWorker` 與 `SerialReaderWorker`，透過 Qt Signal 安全將影像影格、序列埠接收資料與連線/錯誤狀態傳遞回主執行緒。
3. **UI Layer (`src/philips_iq_tool/ui/`)**：
   * `image_viewer.py`：基於 `QGraphicsView` + `QGraphicsScene` + `QGraphicsPixmapItem` 實作高效影像檢視器，支援滾輪以游標為中心縮放、滑鼠拖曳平移、Fit / 1:1 切換與截圖。
   * `command_panel.py`：指令菜單（下拉選單 + 搜尋/分類篩選）、下方唯讀「說明 / 常用範例」對話框（含 AWB 注意事項警示），以及可點擊的範例快捷按鈕（填入輸入框或直接發送）。
   * `serial_console.py`：COM 埠下拉選單（含重新整理）、Baud Rate 下拉選單、連線/斷線按鈕、連線狀態指示、連線成功訊息提示，以及可互動終端對話框（RX/TX/SYS 色彩區分、歷史紀錄、換行符選單、清除與匯出 Log）。
   * `main_window.py`：整合工具列（UVC Camera 選擇/解析度/截圖）、左右 `QSplitter`（左側高效影像檢視器、右側序列埠互動終端 + 指令菜單與說明面板）及狀態列。

---

## 2. 技術選型 (Tech Stack)

| 層級 | 選定技術 | 說明 |
|---|---|---|
| Python 版本 | Python 3.11+ | 完整 Type Hints 支援與穩定套件生態 |
| GUI 框架 | **PySide6 (Qt6)** | 原生視窗、`QGraphicsView` 高效影像檢視器、`QThread` 訊號槽 |
| 影像擷取 | **OpenCV (`opencv-python`) + NumPy** | Windows 支援 `CAP_DSHOW` 快速開啟 UVC Camera 並讀取影格 |
| 序列埠通訊 | **pyserial** | 跨平台列舉電腦使用中的 COM 埠與非阻塞讀取 |
| 測試與品質 | **pytest + pytest-qt + ruff** | 核心單元測試、PySide6 UI 冒煙測試與靜態風格檢查 |

---

## 3. 專案目錄結構 (Project Structure)

```text
philips_project/
├── README.md                              # 專案說明、啟動指南與修改紀錄
├── PRD.md                                 # 產品需求規格書
├── DESIGN.md                              # 系統與技術設計文件
├── AGENTS.md                              # AI 開發代理與協作規範
├── pyproject.toml                         # 專案設定與工具配置 (pytest / ruff)
├── requirements.txt                       # 執行期相依套件清單
├── .gitignore
├── src/
│   └── philips_iq_tool/
│       ├── __init__.py
│       ├── main.py                        # 應用程式進入點
│       ├── core/                          # 純 Python 核心（禁止 import PySide6）
│       │   ├── __init__.py
│       │   ├── commands.py                # Command 指令集目錄、範例與危險指令檢查
│       │   ├── serial_service.py          # COM 埠列舉與 Serial 收發服務
│       │   └── camera_service.py          # UVC Camera 偵測與影格擷取服務
│       ├── app/
│       │   ├── __init__.py
│       │   └── workers.py                 # QThread 背景擷取與序列埠讀取執行緒
│       └── ui/
│           ├── __init__.py
│           ├── image_viewer.py            # QGraphicsView 高效影像檢視器
│           ├── command_panel.py           # Command 菜單與「說明 / 常用範例」對話框
│           ├── serial_console.py          # Serial 連線控制列與互動終端對話框
│           └── main_window.py             # 主視窗與元件協調
└── tests/
    ├── test_commands.py                   # 指令目錄完整性與防呆檢查測試
    ├── test_serial_service.py             # SerialService Mock 單元測試
    ├── test_camera_service.py             # CameraService Mock 單元測試
    └── test_ui_smoke.py                   # PySide6 UI 互動與整合測試
```

---

## 4. 關鍵設計細節

### 4.1 UVC Camera 友善名稱取得與擷取
* 在 UI 層可優先透過 `PySide6.QtMultimedia.QMediaDevices.videoInputs()` 取得作業系統回報的友善相機名稱（例如 `USB2.0 HD UVC WebCam`），同時在 `core/camera_service.py` 提供純 OpenCV 掃描作為備援，確保不依賴多媒體後端也能正確開關相機。
* Windows 平台優先使用 `cv2.CAP_DSHOW` 開啟 UVC Camera，避免 MSMF 在部分 UVC 裝置上開啟緩慢或鎖死問題；若 `CAP_DSHOW` 開啟失敗則自動回退至預設後端。

### 4.2 序列埠互動與連線成功回饋
* 預設常用 Baud Rate 清單：`[9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600]`，預設選中 `115200`。
* 連線成功後：
  1. 狀態指示更新為綠色「已連線 (`COMx @ 115200`)」。
  2. 互動對話框插入系統訊息：`[SYS] 序列埠連線成功：COMx (115200 bps)`。
  3. 顯示連線成功提示訊息（`QMessageBox.information`），符合使用者明確要求「連線成功後顯示一個連線成功的訊息」。
* 讀取執行緒以短逾時（`timeout=0.1s`）循環讀取 `read(in_waiting or 1)`，以 UTF-8（`errors="replace"`）解碼並即時推送至對話框，同時在關閉時能於 100ms 內乾淨結束。

### 4.3 Command 菜單與危險指令防呆
* `COMMAND_CATALOG` 完整收錄 17 條指令（含 `iq_ccm`），每條指令包含：
  * `name`（指令名稱）
  * `syntax`（語法格式）
  * `category`（分類：`狀態查詢` / `AE / AGC` / `曝光 / Gain` / `色彩 / AWB` / `ISP / 濾波` / `系統控制` / `光源控制`）
  * `summary`（簡述）
  * `description`（詳細說明與常用範例文字）
  * `examples`（可一鍵帶入的範例清單）
  * `warning`（可選注意事項，如 `iq_awb` 附帶完整 4 種 AWB model 對照表）
* `check_command_warning(cmd: str)`：當使用者發送符合 `iq_awb model 1` 的指令時回傳警告訊息，UI 彈出確認框避免開發板意外觸發 `assert(esp_ipa_has_var(ipa, "rg_bg.range"))` 當機。
* `parse_iq_ccm_matrix(line: str)` 與 `format_iq_ccm_command(values)`：純 Python 解析 `IQ_CCM: hw=... [[...], [...], [...]]` 9 個浮點數與格式化 `iq_ccm <v0> ... <v8>` 指令，由 `MainWindow` 串接 `SerialConsoleWidget.line_received` 與 `CommandPanelWidget` 的 3×3 CCM 編輯器。

### 4.4 影像置中顯示機制
* `ImageViewerWidget` 明確設定 `setAlignment(Qt.AlignmentFlag.AlignCenter)`，並於 `fit_to_view()` 執行期間暫時切換 `TransformationAnchor` 為 `AnchorViewCenter`，再呼叫 `fitInView()` 與 `centerOn(self._pixmap_item)`，避免點擊上方工具列時因 `AnchorUnderMouse` 導致畫面偏移至左上角；同時於 `resizeEvent` 與解析度切換時自動重新適配並置中。
