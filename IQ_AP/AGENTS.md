# AGENTS.md — IQ_AP AI 開發代理與協作規範

本文件依據 `PRD.md` (v0.4) 與 `DESIGN.md` (v0.4) 制定，規範所有協助開發 `IQ_AP`（PySide6 桌面版影像調整與品質測試工具 AP）的 AI Agent 與協作者之架構紅線、實作規範與驗收標準。

---

## 1. 任務啟動前必讀順序
執行任何規劃、程式撰寫或重構前，必須先閱讀以下文件：
1. `README.md`：專案現況、已鎖定規格摘要、目錄結構與最新修改紀錄
2. `PRD.md`：MVP 完整功能規格（8 大算子、Linear RGB 選項、6 大指標與 ROI 互動要求）
3. `DESIGN.md`：PySide6 分層架構、`ImageBuffer`、`color_space.py`、`roi.py`、`ImageOperator`、`IQMetric`、`ImageLoader` 介面與 Windows 打包／DLL 預留設計

---

## 2. 核心架構紅線 (Architecture Guardrails)

1. **PySide6 專屬 UI 層與核心嚴格解耦**
   - UI 層一律使用 **PySide6**，禁止混用 PyQt5/PyQt6、Tkinter 或 Web UI 框架。
   - `src/iq_ap/core/`、`src/iq_ap/io/` 與 `src/iq_ap/native/` **嚴禁 import `PySide6`**；所有算子、指標、色彩轉換、格式載入與 DLL 橋接都必須能脫離 GUI 獨立運作與進行 `pytest` 單元測試。
2. **統一影像容器與顯式色彩空間追蹤 (`ImageBuffer` & `color_space.py`)**
   - 跨模組傳遞影像必須使用 `ImageBuffer`（預設 `RGB`、`float32`、C-contiguous），並顯式維護 `transfer` 屬性（`"sRGB"` 或 `"LINEAR"`）。
   - 所有 sRGB ↔ Linear RGB 轉換必須集中呼叫 `core/color_space.py` 的標準 **IEC 61966-2-1** 函式，**禁止**在個別算子中以近似 `** 2.2` 自行轉換。
   - 支援 Linear RGB 模式的算子（Exposure、White Balance、CCM）由 Pipeline 統一依 `linear_color_ops` 開關管理進出轉換，離開 Pipeline 時必須確保輸出為 `"sRGB"`。
   - OpenCV 的 `BGR` 或 `uint8` 轉換邊界必須封裝於個別算子或 `io/` 內部，不得外洩。
3. **算子、指標與影像格式皆走註冊機制**
   - **調參算子（8 大 MVP 與後續擴充）**：必須繼承 `ImageOperator`、實作 `param_specs()` 與 `apply()` 並註冊至 `registry`。
   - **量化指標（6 大 MVP）**：必須實作統一 `IQMetric` 介面並回傳結構化 `MetricResult`，禁止在指標計算函式內直接呼叫繪圖視窗。
   - **影像格式載入**：所有格式解碼必須實作 `ImageLoader` 並註冊至 `io/loaders/`；禁止在 UI 或 Controller 中寫死副檔名判斷分支，以利後續開啟 RAW / Bayer / YUV 等格式。
4. **不可阻塞 PySide6 主執行緒**
   - Pipeline 運算、高解析度匯出、6 大量化指標計算與未來外部 DLL 呼叫，一律透過 `app/worker.py`（`QThreadPool`）非同步執行，並以 `job_id` 取消／丟棄過時任務。

---

## 3. MVP 關鍵指標與 ROI 實作規範
實作以下三個重點 IQ 測試模組時，必須嚴格遵守已定案規格：
- **ColorChecker (`colorchecker.py` & `ColorCheckerROI`)**：
  - 支援手動四角點 Homography 投影生成 24 個 `PatchROI`，且**必須支援每個色塊（Patch 1~24）獨立覆寫位置 `(cx, cy)` 與大小 `(width, height)`**；指標計算必須讀取 24 個 `PatchROI` 實際座標，不可忽略個別設定。
- **Uniformity (`uniformity.py` & `UniformityROI`)**：
  - 採用**中心 + 四角（5 區）**配置，回傳結果**必須同時包含 `Corner/Center`（四角個別與平均）與 `Min/Center`**，並附上 5 區亮度與色彩（`R/G`、`B/G`）統計。
- **MTF (SFR) (`mtf_sfr.py`)**：
  - 核心頻率軸以 **`cy/px`** 計算，輸出必須**同時包含 SFR 曲線與 `MTF50`、`MTF30`、`MTF20`**；單位切換（`cy/px`、`LW/PH`、`lp/mm`）應採純換算函式即時更新顯示，無須重跑 FFT。

---

## 4. Windows 單檔打包與未來 DLL 規範

### 4.1 Windows 單一執行檔（PyInstaller）相容要求
- **內建唯讀資源**（如 `resources/colorchecker_srgb_ref.json`、圖示）：一律透過 `utils/paths.py` 的 `resource_path()` 存取，確保開發環境與 PyInstaller `sys._MEIPASS` 皆能正確定位，嚴禁使用硬編碼相對路徑。
- **外部可讀寫檔案**（Preset、匯出影像／報告、未來的外部 DLL）：一律存放在使用者指定路徑或執行檔所在目錄（`Path(sys.executable).parent`），禁止寫入臨時目錄 `sys._MEIPASS`。
- 新增第三方相依套件時，須確認其具備 Windows 64-bit wheel 且不會破壞 `build/iq_ap.spec` 打包流程。

### 4.2 外部 DLL 呼叫規範（Phase 2 預留約束）
- 所有外部 DLL 載入與呼叫必須集中封裝於 `src/iq_ap/native/`（如 `dll_bridge.py`），並以 `ImageOperator` 或 `IQMetric` 介面包裝後提供給上層使用，禁止在 `ui/` 直接使用 `ctypes`。
- 呼叫 DLL 函式前，必須明確設定 `argtypes` 與 `restype`，確保傳入陣列為 `np.ascontiguousarray` 且型別／維度符合 ABI，並將錯誤碼轉譯為 Python 例外。

---

## 5. 開發流程與數值安全規範
1. **文件先行與同步紀錄**：
   - 新增或調整規格、演算法公式、Preset Schema 時，先更新 `PRD.md` / `DESIGN.md`。
   - 每次完成架構文件修訂或功能變更後，必須更新 `README.md` 的「修改紀錄 (Changelog)」，簡短敘述修改項目與內容。
   - 每次完成功能變更後，修改過的操作內容如有改變，必須同步更新 `USER_MANUAL.md` 中的對應操作說明。
2. **Python 程式碼與數值安全**：
   - 全部公開 API 須具完整 Python 3.11+ Type Hints。
   - 算子**嚴禁原地修改（in-place mutate）**傳入的 `ImageBuffer.data`，以免破壞原圖與 Pipeline 節點快取。
   - 所有數值運算必須防範除以零、`NaN`、`Inf` 與異常形狀輸入；幾何／矩陣算子（CCM、Distortion、Uniformity）須於 docstring 明確標註公式定義、座標中心與邊界填充模式。
3. **品質檢查指令**（專案程式碼初始化後強制執行）：
   - `ruff check .` 與 `ruff format --check .`
   - `pytest`

---

## 6. 測試與驗收標準
- **色彩空間測試**：驗證 IEC 61966-2-1 sRGB ↔ Linear RGB 往返誤差 `< 1e-6` 與極值安全；驗證 Linear RGB 開關與 Pipeline 快取正確聯動。
- **8 大算子測試**：涵蓋預設參數恆等性、調整方向驗證、輸入不可變性（Immutability）與邊界極端值防護。
- **6 大指標測試**：以程式合成測試圖驗證理論值，特別包含：ColorChecker 個別 `PatchROI` 覆寫生效、Uniformity 5 區 `Corner/Center` 與 `Min/Center` 數值正確、MTF(SFR) 的 `MTF50/30/20` 與單位換算正確。
- **整合與打包測試**：驗證 Preset（含 `linear_color_ops`）存取往返一致性、Pipeline 快取一致性，以及 Windows 單檔打包的啟動與資源載入煙霧測試。

---

## 7. 安全與協作限制
- 禁止將機密金鑰、本機絕對路徑或受版權／保密限制的客戶測試圖檔提交至專案或雲端資料夾。
- 變更既有 Preset Schema 造成不向下相容，或執行刪除／覆蓋既有資料等破壞性動作前，須先徵得使用者確認。
