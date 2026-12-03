# IQ_AP — System & Technical Design (DESIGN)

> **專案名稱**：IQ_AP（Python 影像調整與品質測試工具 AP）  
> **對應需求文件**：`PRD.md` (v0.4)  
> **文件狀態**：MVP 架構設計定案（v0.4 — 可進入專案建置）  
> **最後更新**：2026-12-03

---

## 1. 系統架構總覽 (Architecture Overview)
本工具採用**分層解耦架構（Layered Architecture）**，確保影像處理、色彩空間轉換、IQ 量化分析、格式解碼與未來外部 DLL 呼叫皆完全獨立於 PySide6 UI 層：

```mermaid
flowchart TD
    UI["UI Layer (PySide6 Desktop GUI: Viewer, Interactive ROI Overlay, Param Panel, Charts)"]
    CTRL["Application Layer (AppState, Controller, Undo/Redo, QThreadPool Worker)"]
    PIPE["Processing Pipeline Engine (Ordered Steps + Linear RGB Block Management + Node Cache)"]
    OPS["Image Operators Registry (8 MVP Python Operators + Color Space Module)"]
    NATIVE["Native / DLL Adapter Layer (Phase 2: ctypes/cffi Bridge -> ImageOperator)"]
    METRICS["IQ Metrics & Chart Engine (PSNR, SSIM, Laplacian, ColorChecker, MTF/SFR, 5-Zone Uniformity)"]
    IO["I/O & Loader Registry (Standard Loader -> Future RAW/YUV Loaders, Preset/CSV IO)"]

    UI --> CTRL
    CTRL --> PIPE
    CTRL --> METRICS
    CTRL --> IO
    PIPE --> OPS
    OPS -.-> NATIVE
```

### 各層職責邊界
1. **UI Layer (`ui/`)**：使用 **PySide6** 實作視窗、高效影像檢視器（Zoom/Pan/Split View）、互動 ROI 圖層（通用框、斜邊框、ColorChecker 四角點＋24 色塊個別位置／大小微調、Uniformity 5 區顯示）、參數面板與圖表顯示；**不包含任何演算法實作**。
2. **Application Layer (`app/`)**：管理應用狀態（原圖、Reference 圖、Pipeline 設定、Linear RGB 開關、ROI 標定狀態、Undo/Redo）、Preview Proxy 調度與 `QThreadPool` 非同步任務取消機制。
3. **Core Engine (`core/`)**：純 Python 數值運算核心，涵蓋 `ImageBuffer`、`color_space.py`（sRGB ↔ Linear RGB / Lab）、8 大 MVP 算子、Pipeline 快取引擎、`roi.py` 幾何模型與 6 大 MVP 量化指標。
4. **I/O & Format Loader Layer (`io/`)**：透過 `LoaderRegistry` 管理影像讀寫（MVP 啟用常見格式 Loader，後續按功能註冊 RAW/YUV 等專用 Loader），以及 Preset 與量測報表匯出。
5. **Native / DLL Adapter Layer (`native/` — Phase 2 預留)**：以 `ctypes` 封裝外部 C/C++ DLL，統一轉換為 `ImageOperator` 或 `IQMetric` 介面接入 Pipeline，不影響上層架構。

---

## 2. 技術選型 (Locked Tech Stack)

| 層級 | 鎖定方案 | 備選 / 補充 | 說明 |
| --- | --- | --- | --- |
| Python 版本 | **Python 3.11 (64-bit)** | Python 3.12 | 兼顧型別語法、科學套件 wheel 完整度與 PyInstaller 穩定性 |
| GUI 框架 | **PySide6 (Qt6)** | — | 原生桌面視窗、`QGraphicsView` 支援流暢縮放與互動 ROI 圖層、LGPL 授權 |
| 影像與數值核心 | **NumPy + OpenCV (`opencv-python`) + SciPy** | `scikit-image`（選用） | OpenCV 處理濾波/畸變/色彩轉換，SciPy 支撐 SFR 的 FFT/擬合與曲線運算 |
| 圖表繪製 | **pyqtgraph** | `matplotlib` (QtAgg) | 即時繪製直方圖與 MTF (SFR) 互動曲線 |
| 設定與 Schema | **Pydantic v2** | `PyYAML` | 驗證 Preset JSON/YAML 結構與算子參數範圍 |
| 測試與品質 | **pytest + ruff** | `mypy` | 算子與指標自動化驗證、統一程式碼風格 |
| Windows 打包 | **PyInstaller (`--onefile --windowed`)** | Nuitka | 第一版產出單一 Windows `.exe` |
| 後續 DLL 呼叫 | **Python `ctypes`**（預設） | `cffi` / `pybind11` | 零額外編譯依賴，適合動態載入 Windows 64-bit `.dll` |

---

## 3. 專案目錄結構規劃 (Project Structure)

```text
IQ_AP/
├── PRD.md
├── DESIGN.md
├── README.md
├── AGENTS.md
├── pyproject.toml
├── build/
│   └── iq_ap.spec                     # PyInstaller Windows 單檔打包設定
├── resources/                         # 內建靜態資源（透過 utils/paths.py 存取）
│   ├── colorchecker_srgb_ref.json     # 標準 24 色卡參考值 (sRGB / CIE Lab)
│   └── icons/
├── src/
│   └── iq_ap/
│       ├── __init__.py
│       ├── main.py                    # PySide6 GUI 進入點
│       ├── utils/
│       │   └── paths.py               # PyInstaller sys._MEIPASS 資源與外部 DLL 路徑解析
│       ├── app/
│       │   ├── state.py               # 全域狀態、ROI 模型狀態與 Undo/Redo Stack
│       │   ├── controller.py          # UI 與 Core 橋接控制層
│       │   └── worker.py              # QRunnable / QThreadPool 非同步任務與取消控制
│       ├── core/                      # 純影像運算與量化引擎（嚴禁 import PySide6）
│       │   ├── image_buffer.py        # ImageBuffer（RGB float32 + transfer 標記）
│       │   ├── color_space.py         # IEC 61966-2-1 sRGB <-> Linear RGB & CIE Lab
│       │   ├── roi.py                 # RectROI, SlantedEdgeROI, ColorCheckerROI, UniformityROI
│       │   ├── operator_base.py       # ImageOperator 與 ParamSpec 定義
│       │   ├── registry.py            # Operator / Metric 註冊表
│       │   ├── pipeline.py            # Pipeline 執行、Linear 區塊自動轉換與節點快取
│       │   ├── operators/             # MVP 8 大調參算子
│       │   │   ├── exposure.py        # 1. 曝光 (EV) [支援 Linear RGB]
│       │   │   ├── white_balance.py   # 2. 白平衡 (R/G/B Gain) [支援 Linear RGB]
│       │   │   ├── gamma.py           # 3. Gamma 校正
│       │   │   ├── sharpen.py         # 4. 銳化 (Unsharp Mask)
│       │   │   ├── denoise.py         # 5. 降噪 (Gaussian / Bilateral / NL-Means)
│       │   │   ├── ccm.py             # 6. 3x3 色彩校正矩陣 [支援 Linear RGB]
│       │   │   ├── distortion.py      # 7. 鏡頭畸變 (k1, k2, k3, p1, p2)
│       │   │   └── uniformity.py      # 8. 均勻性 / 陰影校正 (LSC)
│       │   └── metrics/               # MVP 6 大量化指標
│       │       ├── base.py            # IQMetric 介面與 MetricResult
│       │       ├── psnr.py            # 1. PSNR (全參考)
│       │       ├── ssim.py            # 2. SSIM (全參考)
│       │       ├── laplacian.py       # 3. Laplacian 銳利度 (無參考)
│       │       ├── colorchecker.py    # 4. ColorChecker 24 色差 (支援逐塊 ROI)
│       │       ├── mtf_sfr.py         # 5. MTF (SFR) 曲線 + MTF50/30/20 + 單位換算
│       │       ├── uniformity.py      # 6. 5 區 Uniformity (Corner/Center & Min/Center)
│       │       └── histogram.py       # RGB / Luma 直方圖統計
│       ├── io/
│       │   ├── loaders/               # 可擴充影像格式載入器
│       │   │   ├── base.py            # ImageLoader 抽象介面與 LoaderRegistry
│       │   │   └── standard_loader.py # MVP：PNG / JPG / BMP / TIFF
│       │   ├── image_saver.py         # 影像匯出（還原 bit depth 與格式）
│       │   ├── preset_io.py           # Preset JSON/YAML 讀寫與 Pydantic 驗證
│       │   └── report_exporter.py     # 指標結果 CSV/JSON 匯出
│       ├── native/                    # Phase 2 預留：外部 DLL 橋接層
│       │   ├── __init__.py
│       │   └── dll_bridge.py          # ctypes 載入、ABI 封裝、Buffer 傳遞與錯誤處理
│       └── ui/                        # PySide6 介面元件
│           ├── main_window.py
│           ├── image_viewer.py        # QGraphicsView：縮放、平移、Split View
│           ├── roi_overlay.py         # 互動 ROI 圖層（含 ColorChecker 四角點＋24 色塊拖曳）
│           ├── param_panel.py         # 參數面板（含 Linear RGB 開關與 3x3 CCM 表格）
│           ├── pipeline_panel.py      # 算子清單、排序、開關與重置
│           └── metrics_panel.py       # 指標表、ColorChecker 逐塊微調表、SFR 曲線與單位切換
└── tests/
    ├── unit/                          # 色彩空間、8 算子、6 指標、ROI 模型單元測試
    ├── integration/                   # Pipeline 快取、Linear 區塊轉換、Preset 整合測試
    └── fixtures/                      # 合成測試圖生成工具（斜邊、漸暈、色卡、棋盤格）
```

---

## 4. 核心介面與資料模型設計 (Core Models & Interfaces)

### 4.1 統一影像容器與色彩空間管理 (`ImageBuffer` & `color_space.py`)
```python
@dataclass
class ImageBuffer:
    data: np.ndarray                          # RGB float32, C-contiguous, nominal [0.0, 1.0]
    color_space: Literal["RGB", "GRAY"] = "RGB"
    transfer: Literal["sRGB", "LINEAR"] = "sRGB"
    bit_depth: int = 8
    source_format: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
```
- **標準轉換函式 (`core/color_space.py`)**：實作標準 **IEC 61966-2-1** `srgb_to_linear()` 與 `linear_to_srgb()`（處理負值與超界值保護，不以粗略 `** 2.2` 近似）。
- **Linear RGB 運算管理（Exposure / WB / CCM）**：
  - 每個算子宣告 `supports_linear_rgb: bool`（`Exposure`、`WhiteBalance`、`CCM` 為 `True`，其餘預設 `False`）。
  - Pipeline 設定包含 `linear_color_ops: bool`（亦可於單一算子或全域設定，預設集中由 Pipeline 設定開關控制並寫入 Preset JSON）。
  - 當 `linear_color_ops=True` 時，Pipeline 執行器會檢查目前 `buffer.transfer` 與下一步驟所需 `transfer`：
    - 若連續數步皆為 Linear 算子（例如 `Exposure → WB → CCM`），僅在進入第一張 Linear 算子前執行一次 `sRGB → LINEAR`，離開最後一個 Linear 算子後執行一次 `LINEAR → sRGB`，避免反覆來回轉碼。
    - 確保進入顯示層或 sRGB 算子時，影像必定處於 `transfer == "sRGB"`。

### 4.2 可擴充影像格式載入器 (`ImageLoader` & `LoaderRegistry`)
```python
class ImageLoader(ABC):
    loader_id: str
    supported_extensions: tuple[str, ...]

    @abstractmethod
    def can_load(self, path: Path) -> bool: ...

    @abstractmethod
    def load(self, path: Path, options: dict[str, Any] | None = None) -> ImageBuffer: ...
```
- MVP 僅註冊 `StandardImageLoader`（PNG/JPG/BMP/TIFF）；後續依功能擴充 RAW / Bayer / YUV 時，只需新增 Loader 並註冊。

### 4.3 算子介面與 8 大 MVP 算子 (`ImageOperator` & `ParamSpec`)
- `ParamSpec` 支援型別：`float`、`int`、`bool`、`choice`、`matrix3x3`。
- 8 大 MVP 算子：
  1. **Exposure**（`supports_linear_rgb=True`）：$I_{out} = I_{in} \cdot 2^{\text{EV}}$
  2. **White Balance**（`supports_linear_rgb=True`）：通道乘上 `[r_gain, g_gain, b_gain]`
  3. **Gamma**：$I_{out} = \text{clip}(I_{in}, 0, 1)^{1/\gamma}$
  4. **Sharpening**：Unsharp Mask（強度、半徑、閾值）
  5. **Denoising**：支援 Gaussian / Bilateral / Fast NL-Means 切換與強度控制
  6. **CCM**（`supports_linear_rgb=True`）：3x3 矩陣色彩變換（含可選列歸一化）
  7. **Distortion**：OpenCV 針孔畸變模型（$k_1, k_2, k_3, p_1, p_2$）搭配 `cv2.remap`
  8. **Uniformity (LSC)**：徑向多項式陰影補償 $G(r) = 1 + c_1 r^2 + c_2 r^4 + c_3 r^6$（支援亮度同步或 R/G/B 獨立係數）

### 4.4 ROI 幾何模型與 6 大量化指標 (`core/roi.py` & `core/metrics/`)

#### A. ColorChecker ROI 與色差分析 (`ColorCheckerROI`)
```python
@dataclass
class PatchROI:
    patch_id: int          # 1..24 (標準 4x6 色卡順序)
    cx: float              # 中心 X (pixel)
    cy: float              # 中心 Y (pixel)
    width: float           # 取樣框寬 (pixel)
    height: float          # 取樣框高 (pixel)
    overridden: bool = False  # True 表示使用者已手動個別微調過此色塊

@dataclass
class ColorCheckerROI:
    corners: list[tuple[float, float]]  # [TL, TR, BR, BL] 四角點座標
    default_patch_scale: float = 0.5    # 預設取樣框佔單格寬高比例 (避開黑邊)
    patches: list[PatchROI] = field(default_factory=list)  # 長度 24
```
- **互動行為**：
  - 使用者拖拉 `corners` 四角點時，系統透過單應性矩陣（Homography, `cv2.getPerspectiveTransform`）自動重新投影計算 24 個色塊中心與預設大小，更新所有 `overridden == False` 的色塊（並提供「全部重置依四角點重算」按鈕）。
  - 使用者點選任一色塊（1~24）時，可於畫面上直接拖曳位置／邊角縮放，或在參數列表輸入 `(cx, cy, width, height)` 精確微調，該色塊即標記 `overridden = True`。
- **計算輸出**：依 24 個 `PatchROI` 取均值（sRGB → CIE Lab），與內建 `resources/colorchecker_srgb_ref.json` 比對，輸出每個色塊與整體平均／最大 $\Delta E_{00}$、$\Delta E_{76}$、灰階白平衡誤差與飽和度偏差。

#### B. Uniformity 5 區分區與雙指標 (`UniformityROI`)
- **分區配置（中心 + 四角共 5 區）**：
  - `Center`（中心）、`TopLeft`、`TopRight`、`BottomLeft`、`BottomRight`。
  - 預設取樣框寬高為影像尺寸的 10%（可調），四角取樣框中心位於距各角指定邊距比例（如 10%，可調）。
- **核心公式（以各區平均亮度 $Y_i$ 計算，並同步提供 $R/G$、$B/G$ 色彩偏移）**：
  - 各角對中心比：$\text{Corner}_k / \text{Center} = \frac{Y_{\text{corner}, k}}{Y_{\text{center}}} \times 100\%$（$k \in \{\text{TL, TR, BL, BR}\}$）
  - 四角平均對中心比：$\text{CornerAvg} / \text{Center} = \frac{\frac{1}{4}\sum_{k} Y_{\text{corner}, k}}{Y_{\text{center}}} \times 100\%$
  - 最低值對中心比：$\text{Min} / \text{Center} = \frac{\min(Y_{\text{center}}, Y_{\text{TL}}, Y_{\text{TR}}, Y_{\text{BL}}, Y_{\text{BR}})}{Y_{\text{center}}} \times 100\%$
- **呈現內容**：摘要面板同時明確列出 **`Corner/Center`**（四角個別與四角平均）與 **`Min/Center`**，搭配 5 區數值明細表與畫面疊圖。

#### C. MTF (SFR) 曲線與多閾值＋單位換算 (`mtf_sfr.py`)
- **計算流程**：於斜邊 ROI 轉灰階（必要時可選先轉 Linear 以符 ISO 12233 線性亮度假設）→ 偵測斜邊角度與次像素邊緣位置 → 4x 過採樣建立 ESF → 微分與 Hamming 窗得 LSF → FFT 正規化得 SFR 曲線。
- **核心輸出**：
  - 原生空間頻率軸一律以 **`cy/px`**（範圍 `0.0` ~ `0.5 cy/px`）計算與儲存。
  - 透過內插同時輸出 **`MTF50`、`MTF30`、`MTF20`**（以及 `MTF @ Nyquist (0.5 cy/px)`）。
  - **單位切換換算函式**：
    - `cy/px`：$f_{\text{cy/px}}$（預設）
    - `LW/PH`：$f_{\text{LW/PH}} = f_{\text{cy/px}} \times 2 \times H_{\text{image}}$
    - `lp/mm`：$f_{\text{lp/mm}} = \frac{f_{\text{cy/px}}}{\text{pixel\_pitch\_mm}}$（由使用者輸入感測器像元尺寸 $\mu\text{m}$ 時啟用）
  - 切換單位時，曲線 X 軸與 `MTF50 / MTF30 / MTF20` 數值即時同步換算更新，無須重跑 FFT。

#### D. 統一指標輸出結構 (`MetricResult`)
```python
@dataclass
class MetricResult:
    metric_id: str
    summary: dict[str, float]
    tables: dict[str, list[dict[str, Any]]]
    curves: dict[str, tuple[list[float], list[float]]]
    overlays: list[dict[str, Any]]
    metadata: dict[str, Any] = field(default_factory=dict)
```

### 4.5 Preset JSON 格式 (含 Linear RGB 設定)
```json
{
  "schema_version": "1.0",
  "name": "iq_tuning_v1",
  "linear_color_ops": true,
  "steps": [
    { "op_id": "exposure", "enabled": true, "params": { "ev": 0.3 } },
    { "op_id": "white_balance", "enabled": true, "params": { "r_gain": 1.05, "g_gain": 1.0, "b_gain": 0.95 } },
    { "op_id": "ccm", "enabled": true, "params": { "matrix": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], "normalize_rows": true } }
  ]
}
```

### 4.6 未來外部 DLL 呼叫架構預留 (`native/dll_bridge.py`)
1. **外掛目錄機制**：於 `.exe` 同層的 `plugins/dll/` 或使用者自訂路徑動態載入 64-bit DLL，不打包進單一 `.exe`。
2. **統一橋接介面**：`NativeDllOperator` 繼承 `ImageOperator`，使用 `ctypes.CDLL` 並嚴格設定 `argtypes`/`restype`，傳遞 C-contiguous `float32`/`uint8` 指標、尺寸與參數，回傳狀態碼轉為 Python 例外。
3. **執行緒安全**：透過 Worker 執行緒呼叫並對非執行緒安全 DLL 加上 `threading.Lock` 保護。

---

## 5. 關鍵機制與 Windows 單檔打包設計
- **Preview Proxy + Pipeline 節點快取 + `QThreadPool` 取消機制**：快取鍵需包含 `linear_color_ops` 狀態與前序算子雜湊，確保切換 Linear RGB 模式時立即正確失效快取並重算。
- **Windows 單檔打包 (`build/iq_ap.spec`)**：
  - 採 PyInstaller `--onefile --windowed` 產出單一 `IQ_AP.exe`。
  - 內建資源（`colorchecker_srgb_ref.json` 等）一律經 `utils/paths.py` 的 `resource_path()` 解析（相容 `sys._MEIPASS`）。
  - 外部 Preset、匯出檔案與未來 DLL 走 `.exe` 同層（`Path(sys.executable).parent`）或使用者自選路徑。

---

## 6. 測試與驗證策略 (Testing Strategy)
1. **色彩空間測試 (`tests/unit/test_color_space.py`)**：驗證 sRGB ↔ Linear RGB 往返最大誤差 `< 1e-6`，並驗證邊界 `0.0`、`1.0` 與負值保護。
2. **8 大算子與 Linear 區塊測試 (`tests/unit/test_operators.py`, `test_pipeline.py`)**：
   - 驗證預設參數恆等性、調整方向、不可原地修改輸入、`NaN`/`Inf` 防護。
   - 驗證 `linear_color_ops=True` 與 `False` 時 Exposure / WB / CCM 的預期差異，以及相鄰 Linear 算子僅做一次進出轉換且輸出 `transfer == "sRGB"`。
3. **6 大指標測試 (`tests/unit/test_metrics.py`)**：
   - PSNR / SSIM / Laplacian 理論值測試。
   - ColorChecker：理想 24 色卡圖 $\Delta E \approx 0$；驗證個別覆寫單一 `PatchROI` 位置與大小後，取樣結果確實反映新框選區域。
   - MTF (SFR)：合成斜邊圖驗證 `MTF50 < MTF30 < MTF20` 單調遞增關係，以及 `cy/px`、`LW/PH`、`lp/mm` 單位換算精確度。
   - Uniformity：均勻純色圖 `Corner/Center == 100%` 且 `Min/Center == 100%`；人造暗角圖驗證 4 個角與 `Min/Center` 計算數值精確吻合。
4. **Windows 單檔打包煙霧測試**：驗證單一 `IQ_AP.exe` 啟動、資源載入、執行運算與匯出正常。

---

## 7. 架構決策紀錄 (ADR)

| 編號 | 決策主題 | 確認決議 | 狀態 |
| --- | --- | --- | --- |
| D-01 | GUI 技術選型 | 鎖定 **PySide6 (Qt6)** 桌面原生視窗 | **已確認** |
| D-02 | 輸入影像格式策略 | MVP 支援常見格式（PNG/JPG/BMP/TIFF），透過 `LoaderRegistry` 預留後續擴充 | **已確認** |
| D-03 | MVP 核心算子與指標 | 8 大算子 + 6 大量化指標 | **已確認** |
| D-04 | 散佈與擴充方式 | 第一版 PyInstaller 打包為 Windows 單檔 `.exe`；Phase 2 透過 `native/dll_bridge.py` 呼叫外部 DLL | **已確認** |
| D-05 | 內部色彩工作空間 | 提供 **Exposure / WB / CCM 先轉 Linear RGB 再運算** 選項，以 IEC 61966-2-1 轉換並由 Pipeline 合併管理 | **已確認** |
| D-06 | ColorChecker ROI 互動 | 手動拉四角點對齊 24 色塊，並支援**個別設定每個色塊的位置與大小**（`PatchROI.overridden`） | **已確認** |
| D-07 | Uniformity 分區與公式 | 採用**中心 + 四角（5 區）**，同時列出 **`Corner/Center`**（個別與平均）與 **`Min/Center`** | **已確認** |
| D-08 | MTF (SFR) 顯示與單位 | 顯示 SFR 曲線，同時列出 **`MTF50` / `MTF30` / `MTF20`**，核心採 `cy/px` 並支援單位切換（`cy/px`、`LW/PH`、`lp/mm`） | **已確認** |
| D-09 | Phase 2 外部 DLL ABI | 待進入 Phase 2 時依實際 C/C++ DLL 規格定案（預留 64-bit `ctypes` C ABI 橋接） | Phase 2 |
