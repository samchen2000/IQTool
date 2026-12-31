# IQ_AP

一款以 Python + **PySide6** 開發的 **Windows 桌面版影像調整與影像品質（Image Quality, IQ）測試工具 AP**，整合即時調參預覽、視覺對比與 ROI 標定、客觀 IQ 量化分析，以及 Preset 存取功能；第一版提供 **Windows 單一執行檔（`.exe`）** PyInstaller 打包設定，並於 `native/` 預留後續外部 **DLL 演算法呼叫** 橋接架構。

> 目前專案已完成 **MVP 骨架、核心引擎、PySide6 桌面 GUI、PyInstaller 打包設定與 34 項自動化測試（v0.5）**。

## MVP 核心功能摘要
- **桌面介面（PySide6）**：縮放平移、Fit / 100%、Before/After 與 Split View 對比、即時直方圖、像素 `(x, y)` RGB 檢視、資料夾瀏覽與互動 ROI 疊圖
- **輸入格式**：MVP 支援常見格式（PNG / JPG / BMP / TIFF，8-bit / 16-bit），透過 `LoaderRegistry` 預留後續擴充（如 RAW / Bayer / YUV）
- **色彩空間設定**：提供 **Exposure / White Balance / CCM** 先轉 **Linear RGB**（IEC 61966-2-1）再運算的開關，由 Pipeline 合併管理連續線性區塊
- **8 大調參算子**：曝光（Exposure）、白平衡（White Balance）、Gamma、銳化（Sharpening）、降噪（Denoising）、CCM (3x3)、Distortion（畸變）、Uniformity（均勻性 / LSC）
- **6 大量化指標**：
  - PSNR、SSIM、Laplacian 銳利度
  - **ColorChecker**：手動拖拉四角點對齊 24 色塊，並支援個別設定每一個色塊（Patch 1~24）的位置與大小
  - **MTF (SFR)**：繪製 SFR 曲線，同時顯示 `MTF50`、`MTF30`、`MTF20`，支援空間頻率單位即時切換（`cy/px`、`LW/PH`、`lp/mm`）
  - **Uniformity**：中心 + 四角（5 區），同時列出 `Corner/Center`（四角個別與平均）與 `Min/Center`
- **散佈與擴充**：提供 `build/iq_ap.spec` 與 `build/build_windows.bat` 產出 Windows 單一 `.exe`；於 `src/iq_ap/native/dll_bridge.py` 預留外部 DLL 動態載入介面

## 專案文件導覽
- [`PRD.md`](./PRD.md)：產品需求規格（v0.4 定案版）
- [`DESIGN.md`](./DESIGN.md)：系統架構與技術設計（v0.4 定案版）
- [`AGENTS.md`](./AGENTS.md)：AI 開發代理與協作規範（v0.4 定案版）
- [`USER_MANUAL.md`](./USER_MANUAL.md)：IQ_AP 使用者操作手冊（v0.6）
- [`BUILD_GUIDE.md`](./BUILD_GUIDE.md)：Windows + VS Code 編譯與打包流程說明（v0.7）

## 專案目錄結構
```text
IQ_AP/
├── .vscode/                       # VS Code 工作區設定（settings / launch / tasks / extensions）
├── PRD.md
├── DESIGN.md
├── README.md
├── AGENTS.md
├── USER_MANUAL.md                 # 使用者操作手冊
├── BUILD_GUIDE.md                 # VS Code 編譯與打包流程說明
├── pyproject.toml
├── requirements.txt               # 固定版本相依套件清單（已驗證 Windows 打包）
├── build/
│   ├── iq_ap.spec                 # PyInstaller Windows --onefile --windowed 設定
│   └── build_windows.bat          # Windows 一鍵打包腳本
├── resources/
│   └── colorchecker_srgb_ref.json # 標準 24 色卡 D65 sRGB 參考值
├── src/iq_ap/
│   ├── main.py                    # PySide6 GUI 進入點
│   ├── utils/paths.py             # PyInstaller sys._MEIPASS 資源路徑解析
│   ├── core/                      # 純影像運算與量化引擎（零 UI 依賴）
│   │   ├── image_buffer.py
│   │   ├── color_space.py
│   │   ├── roi.py
│   │   ├── operator_base.py
│   │   ├── registry.py
│   │   ├── pipeline.py
│   │   ├── operators/             # 8 大 MVP 調參算子
│   │   └── metrics/               # 6 大 MVP 量化指標 + 直方圖
│   ├── io/                        # LoaderRegistry、影像存檔、Preset 與 CSV/JSON 報告
│   ├── native/dll_bridge.py       # Phase 2 預留：ctypes 外部 DLL 橋接層
│   ├── app/                       # AppState (Undo/Redo)、QThreadPool Worker、Controller
│   └── ui/                        # MainWindow、ImageViewer、ROIOverlay、Pipeline/Param/Metrics 面板
└── tests/
    ├── fixtures/synthetic.py      # 合成測試圖（斜邊、24 色卡、漸暈、棋盤格）
    ├── unit/                      # 色彩空間、8 算子、6 指標單元測試
    └── integration/               # Pipeline 快取、I/O、架構紅線與 PySide6 GUI 煙霧測試
```

## 快速開始 (開發與測試)
```bash
# 1. 建立虛擬環境並安裝套件
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"

# 2. 啟動桌面應用程式
iq-ap
# 或 python -m iq_ap.main

# 3. 執行程式碼檢查與自動化測試
ruff check src tests
pytest -v
```

## Windows 單一執行檔打包
於 Windows 64-bit 環境直接執行：
```bat
build\build_windows.bat
```
或手動執行：
```bat
pyinstaller --clean --noconfirm build\iq_ap.spec
```
產出檔案位於 `dist\IQ_AP.exe`。

---

## 修改紀錄 (Changelog)

| 日期 | 版本 | 修改項目 | 修改簡述 |
| --- | --- | --- | --- |
| 2026-12-31 | v0.11 | `core/roi.py`, `core/metrics/mtf_sfr.py`, `app/state.py`, `app/controller.py`, `ui/roi_overlay.py`, `ui/image_viewer.py`, `ui/metrics_panel.py`, `ui/main_window.py`, `tests/`, `PRD.md`, `USER_MANUAL.md` | 擴充 **MTF (SFR) 斜邊框**支援設定 `1~10` 組（預設 `1`）編號（`#1`~`#10`）與多色區分四角框：每框皆可拖曳移動、四角拉伸時顯示紅色手型游標；點擊「計算量化指標」於同一 MTF (SFR) 曲線圖以對應顏色繪製多條曲線、下方提供 `#1`~`#N` 曲線顯示複選框，並於明細表同步列出各組編號的 MTF50/30/20、Nyquist 與斜邊角度（支援 `cy/px` / `LW/PH` / `lp/mm` 即時切換）。 |
| 2026-12-24 | v0.10.1 | `core/color_space.py`, `app/worker.py`, `app/controller.py`, `tests/integration/test_gui_smoke.py` | 修正 UVC Camera 即時串流時發生 `numpy._ArrayMemoryError`（記憶體配置失敗）問題：優化 `srgb_to_linear` / `linear_to_srgb` 為純 `float32` 低峰值記憶體實作、`FunctionWorker`／`AsyncTaskManager` 完成後立即解除閉包與訊號參考、即時串流停用冗餘 `preview_proxy` 與逐幀快取累積。 |
| 2026-12-14 | v0.10 | `io/camera_service.py`, `app/camera_worker.py`, `app/controller.py`, `ui/main_window.py`, `core/operators/white_balance.py`, `core/color_space.py`, `core/metrics/colorchecker.py`, `core/roi.py`, `ui/roi_overlay.py`, `ui/metrics_panel.py`, `tests/`, `PRD.md`, `USER_MANUAL.md` | 新增 **UVC Camera** 連線（支援 `2592x1944` / `1920x1080 (Default)` / `1280x720`、即時套用 Pipeline 調參、支援 IQ Metrics 量化計算與 `bmp/jpg/jpeg/png/tif/tiff` 擷取存檔）；白平衡 R/G/B 增益上限調升至 `8.0`；ColorChecker 將 $\Delta E_{76}$ 改為 $\Delta C_{ab}$；SNR (`#19~#24`) ROI 取消任意透視變形，改為可拖曳平移與水平矩形拉伸。 |
| 2026-12-11 | v0.9 | `core/operators/white_balance.py`, `core/operators/hsv.py`, `core/roi.py`, `core/metrics/distortion.py`, `core/registry.py`, `app/`, `ui/`, `tests/`, `PRD.md`, `USER_MANUAL.md` | 白平衡 R/G/B 增益上限調升至 `6.0`；新增 Pipeline **HSV 色彩調整**算子（Hue/Saturation/Value 範圍 `0~255`，預設 `128`）；新增 **Distortion (%)** 量化測試（支援棋盤格／圓點陣列／網格線，輸出 Maximum/Minimum Optical Distortion % 與 SMIA TV Distortion % 及視場畸變曲線圖表）與鎖定比例四角框 ROI 疊圖。 |
| 2026-12-08 | v0.8 | `core/roi.py`, `core/metrics/snr.py`, `core/registry.py`, `app/`, `ui/`, `tests/`, `USER_MANUAL.md`, `AGENTS.md` | 新增 ColorChecker `#19~#24` 灰階 6 區 **SNR（R/G/B/Y-SNR 與 SNR_BW）** 量化測試與互動四角點＋單塊微調 ROI 疊圖、RGBY 菱形虛線 SNR 曲線圖；整合前次 ROI 拖曳／紅色手型游標、MTF50/30/20 `LW/PH`、Uniformity 1/6 可移動 5 區、獨立 HTML 說明視窗與 `AGENTS.md` / `USER_MANUAL.md` 同步更新。 |
| 2026-12-03 | v0.7 | `BUILD_GUIDE.md`, `requirements.txt`, `.vscode/`, `README.md` | 新增 VS Code 工作區設定（`settings.json` / `launch.json` / `tasks.json` / `extensions.json`）、固定版本 `requirements.txt` 與 Markdown 編譯流程說明 `BUILD_GUIDE.md`，並打包完整專案原始碼 `IQ_AP_source.zip` 上傳至 Google Drive `IQ_AP` 資料夾。 |
| 2026-12-03 | v0.6 | `USER_MANUAL.md`, `README.md`, `build/iq_ap.spec` | 新增 Markdown 操作手冊（安裝啟動、介面導覽、Pipeline 與 8 算子參數、ROI 標定、6 大指標判讀、Preset/匯出、典型流程與 FAQ）並上傳至 Google Drive IQ_AP 資料夾；`iq_ap.spec` 改為 `upx=False`，完成 `IQ_AP.exe` 單檔打包並上傳。 |
| 2026-12-03 | v0.5 | `pyproject.toml`, `resources/`, `src/iq_ap/`, `build/`, `tests/`, `README.md` | 完成專案骨架與完整 MVP 程式碼實作：建置 UI 獨立的 `core/`（`ImageBuffer`、IEC 61966-2-1 `color_space`、8 大調參算子、Linear RGB 合併與節點快取 `ProcessingPipeline`、6 大量化指標含 ColorChecker 逐塊 ROI／5 區 Uniformity／MTF50-30-20 與單位切換）、`io/`（`LoaderRegistry`、Preset JSON/YAML、CSV/JSON 報表）、`native/dll_bridge.py` 預留層、`app/` 非同步 `QThreadPool` 控制層、PySide6 桌面 GUI（含 Split View 與互動 ROI 疊圖）、PyInstaller Windows 單檔打包設定（`build/iq_ap.spec`）與 34 項單元／整合／GUI 煙霧測試全數通過。 |
| 2026-12-03 | v0.4 | `PRD.md`, `DESIGN.md`, `AGENTS.md`, `README.md` | 鎖定四項細部規格並完成 MVP 設計定案：ColorChecker 四角點＋逐塊設定、Uniformity 5 區 `Corner/Center` & `Min/Center`、MTF50/30/20 與單位切換、Exposure/WB/CCM 的 Linear RGB 運算選項。 |
| 2026-12-03 | v0.3 | `PRD.md`, `DESIGN.md`, `AGENTS.md`, `README.md` | 鎖定核心規格：PySide6 桌面視窗、常見格式輸入與 `LoaderRegistry`、8 大調參算子、6 大量化指標、Windows 單檔 `.exe` 打包與 Phase 2 DLL 呼叫架構。 |
| 2026-12-03 | v0.2 | `PRD.md`, `DESIGN.md`, `AGENTS.md`, `README.md` | 針對「Python 影像調整測試工具 AP」建立完整 `PRD.md`、`DESIGN.md`、`AGENTS.md` 框架與 `README.md` 修改紀錄。 |
| 2026-12-03 | v0.1 | `PRD.md`, `DESIGN.md`, `README.md`, `AGENTS.md` | 初始化專案四份核心 Markdown 文件空白範本並建立於 `IQ_AP/` 專案資料夾。 |
