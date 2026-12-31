# IQ_AP — Product Requirements Document (PRD)

> **專案名稱**：IQ_AP（Python 影像調整與品質測試工具 AP）  
> **文件狀態**：MVP 規格定案（v0.4 — 可進入專案建置）  
> **最後更新**：2026-12-03

---

## 1. 專案概述與背景
### 1.1 專案定位
`IQ_AP` 是一款以 Python + **PySide6** 開發的 **Windows 原生桌面應用程式（AP）**，專為影像調整與影像品質（Image Quality, IQ）測試打造，提供即時調參預覽、視覺對比分析與客觀量化指標量測。第一版將打包為 **Windows 單一執行檔（`.exe`）**，後續並規劃依需求擴充多樣化影像格式支援與外部 **DLL 演算法呼叫**。

### 1.2 欲解決的問題
- 傳統腳本式調參需反覆修改程式碼與重新執行，難以即時觀察影像細部變化。
- 參數調整過程缺乏標準化紀錄，實驗結果難以重現或交接。
- 主觀視覺檢視（Visual Inspection）與客觀量化指標（PSNR、SSIM、MTF/SFR、ColorChecker、Uniformity 等）常分散於不同工具，整合分析成本高。

---

## 2. 目標與成功指標 (Goals & Success Metrics)
### 2.1 核心目標
1. **即時互動調參**：透過 PySide6 桌面介面即時調整 8 大核心影像算子並預覽結果（並支援 Linear RGB 運算選項）。
2. **精準對比與標定**：支援縮放平移、調整前後比較、直方圖、像素值檢視，以及測試圖卡與分區 ROI 的精細微調。
3. **客觀 IQ 量化評估**：內建 6 大核心量化指標（含全參考、無參考、24 色卡、斜邊 SFR 與 5 區均勻性分析）。
4. **可重現與易散佈**：支援 Preset 存取，第一版以 Windows 單一 `.exe` 交付，免除使用者安裝 Python 環境。
5. **高擴充架構**：預留多格式影像載入介面與外部 DLL 演算法橋接能力，利於後續功能擴張。

### 2.2 成功指標
| 指標項目 | 目標值 | 備註 |
| --- | --- | --- |
| 預覽互動延遲 | 單張 1080p 預覽更新 < 150 ms | 高解析度影像互動時啟用 Preview Proxy，匯出與量測用原圖 |
| 實驗重現性 | 匯入同一 Preset（含色彩空間設定）可 100% 重現輸出影像與量化指標 | |
| 散佈便利性 | 單一 Windows `.exe` 可於無 Python 環境的 Windows 10/11 (64-bit) 機器啟動執行 | |
| 模組擴充性 | 新增影像格式、調整算子或未來 DLL 算子時，不需修改主程式 UI 框架 | |

---

## 3. 目標使用者與典型工作流程
### 3.1 目標使用者
- **IQ / ISP 調校工程師**：調整曝光、白平衡、Gamma、CCM、銳化、降噪、畸變與均勻性，並以客觀指標驗證。
- **影像演算法工程師**：快速驗證調參效果，並於後續階段串接自家 C/C++ DLL 演算法進行整合測試。
- **QA / 測試人員**：於 Windows 環境直接執行單檔 `.exe`，載入測試圖與 Preset 進行 IQ 量測與結果匯出。

### 3.2 核心使用者旅程 (User Workflow)
1. **載入影像**：開啟單張影像或載入資料夾影像清單（必要時指定 Reference 基準圖）。
2. **調整 Pipeline**：設定色彩運算模式（是否於 Linear RGB 執行曝光／白平衡／CCM），啟用、排序並微調 8 大算子，主畫面即時預覽變化。
3. **檢視與 ROI 標定**：使用縮放、Split View、直方圖與像素值檢視細節；依指標需求框選通用 ROI、斜邊 ROI、拖拉 ColorChecker 四角點（並微調單一色塊位置與大小），或檢視 Uniformity 5 區取樣框。
4. **執行量化測試**：計算並檢視各項 IQ 指標數值與圖表（SFR 曲線含 MTF50/30/20 與單位切換、24 色塊誤差表、5 區均勻度數值）。
5. **保存與匯出**：儲存參數 Preset（JSON/YAML）、匯出處理後影像與量化測試數據（CSV/JSON）。

---

## 4. 功能需求規格 (Functional Requirements)

### 4.1 影像輸入與格式支援 (Image I/O) `[MVP / P0]`
- [ ] **MVP 支援常見格式**：PNG、JPEG、BMP、TIFF（支援 8-bit 與常見 16-bit 讀取）
- [ ] **資料夾瀏覽與基準圖**：支援載入資料夾縮圖清單，並可指定 Reference 影像供全參考指標與視覺對比使用
- [ ] **可擴充格式架構（後續階段）**：依功能需求逐步開啟特定格式支援（例如相機 RAW、Bayer RAW、YUV 等），透過模組化 Loader 註冊啟用

### 4.2 影像調整管線 — MVP 8 大調參算子 `[MVP / P0]`
- **色彩運算空間設定（Linear RGB 選項）**：
  - 提供設定選項，允許 **曝光（Exposure）、白平衡（White Balance）、CCM** 在運算前先由 sRGB 轉換至 **Linear RGB（線性光域）** 執行計算，完成後再轉回 sRGB 顯示／接續非線性處理；此設定隨 Preset 一併儲存。
- **8 大調參算子**（皆支援單獨啟用／停用、調整執行順序、單項重置與全部重置）：
  1. **曝光（Exposure）**：EV 曝光增益調整（支援 Linear RGB 模式）
  2. **白平衡（White Balance）**：R / G / B 通道增益調整（範圍 `0.2 ~ 8.0`，支援 Linear RGB 模式）
  3. **Gamma**：Gamma 曲線校正
  4. **HSV 色彩調整（Hue / Saturation / Value）**：色相（Hue）、飽和度（Saturation）、明度（Value）調整，範圍 `0 ~ 255`，初始中性值 `128`
  4. **銳化（Sharpening）**：Unsharp Mask（強度、半徑、閾值）
  5. **降噪（Denoising）**：Gaussian / Bilateral / Non-Local Means 濾波降噪
  6. **CCM（Color Correction Matrix）**：3x3 色彩校正矩陣參數編輯與套用，提供列歸一化選項（支援 Linear RGB 模式）
  7. **Distortion（畸變）**：鏡頭畸變校正／模擬（徑向係數 $k_1, k_2, k_3$、切向係數 $p_1, p_2$）
  8. **Uniformity（均勻性）**：亮度／鏡頭陰影均勻性補償（徑向 Shading / LSC 校正參數）
- **操作輔助（P1）**：Undo / Redo、參數快照（Snapshot）

### 4.3 影像檢視與互動標定 (Viewer & Inspector) `[MVP / P0]`
- [ ] 流暢縮放（Zoom）、平移（Pan）、符合視窗（Fit）與 100% 原始像素檢視
- [ ] 對比模式：Before / After 快速切換、分割滑桿（Split View）、左右並排同步縮放
- [ ] 即時資訊：RGB / Luminance 直方圖（Histogram）、游標位置 `(x, y)` 與像素 RGB 值
- [ ] **測試分析專用 ROI 互動標定**：
  - **通用矩形 ROI**：供 PSNR / SSIM / Laplacian 局部量測
  - **MTF (SFR) 多組斜邊 ROI**：支援設定 `1~10` 組（預設 `1`）編號（`#1`~`#10`）與顏色區分的四角框；每組皆可滑鼠拖曳移動，滑鼠移至可拉伸四角控制點時顯示紅色手型游標
  - **ColorChecker 24 色塊 ROI**：
    - 支援**手動拖拉四角點**自動對齊產生 24 個色塊取樣框
    - 支援**個別設定每一個色塊（Patch 1~24）的位置 `(x, y)` 與框選大小 `(w, h)`**（可直接在畫面上拖動／縮放單一色塊，或在右側面板輸入精確數值，亦提供一鍵重置回四角點對齊網格）
  - **Uniformity 5 區 ROI**：疊繪 **中心（Center）+ 四角（TL / TR / BL / BR）共 5 個取樣區**，支援調整取樣區大小與距邊界比例
  - **Distortion (%) 四角框 ROI**：出現可自由拖曳與拉伸任一角的四角框，拉伸時**鎖定長寬比例不變**

### 4.4 影像品質量化測試 — MVP 6 大量化指標 `[MVP / P0]`
1. **PSNR（Peak Signal-to-Noise Ratio）**：全參考指標（需 Reference 圖），支援全圖或 ROI 計算
2. **SSIM（Structural Similarity Index）**：全參考指標（需 Reference 圖），支援全圖或 ROI 計算
3. **Laplacian 銳利度**：無參考指標（Laplacian Variance），支援全圖或 ROI 計算
4. **ColorChecker 分析**：
   - 針對手動四角點對齊（含單一色塊獨立微調後）的 24 個取樣區，計算各色塊與標準 24 色參考值之色差（$\Delta E_{00}$ / $\Delta C_{ab}$）、平均／最大色差、灰階白平衡誤差與飽和度偏差，並以表格與視覺化對比呈現
5. **MTF (SFR)**：
   - 依斜邊法（Slanted-Edge ISO 12233 基礎流程）支援同時計算 `1~10` 組斜邊 ROI 的 ESF → LSF → SFR
   - 於同一張 **SFR 曲線圖**以不同顏色繪製各編號曲線，曲線圖下方提供 `#1`~`#N` 複選框即時切換各曲線顯示／隱藏，並以明細表列出每組編號的 `MTF50`、`MTF30`、`MTF20`、`Nyquist` 與斜邊角度
   - 支援**空間頻率單位切換**：預設 **`cy/px`**（Cycles per Pixel），並可切換為 **`LW/PH`**（Line Widths per Picture Height）或 **`lp/mm`**（搭配可選 Pixel Pitch $\mu\text{m}$ 輸入）
6. **Uniformity（均勻性）**：
   - 採用 **中心 + 四角（5 區：Center, Top-Left, Top-Right, Bottom-Left, Bottom-Right）** 取樣分區
   - **同時列出 `Corner/Center`**（四角個別對中心之比例，以及四角平均對中心比例）**與 `Min/Center`**（5 區最低亮度對中心之比例）
   - 同步呈現各區亮度均值 $Y$ 與色彩均勻度（$R/G$、$B/G$ 相對中心偏移量）
7. **Distortion（畸變率 %）**：
   - 支援選擇三種測試圖類型：**棋盤格（Checkerboard）**、**圓點陣列（Dot Grid）**、**網格線（Grid / TV Distortion Chart）**
   - 輸出三大數據：**Maximum Optical Distortion (%)**、**Minimum Optical Distortion (%)**、**SMIA TV Distortion (%)**
   - 繪製正規化視場高度（0%~100%）對光學畸變率（%）之變形比例圖表，每次點擊「計算量化指標」重新計算更新數值與圖表

### 4.5 Preset 管理、匯出與後續擴充 `[MVP / Phase 2]`
- [ ] `[MVP]` 將目前 Pipeline、Linear RGB 運算設定與所有算子參數存為 JSON / YAML Preset 檔並可重新載入
- [ ] `[MVP]` 匯出處理後影像（原始解析度）與當次量化指標數據（CSV / JSON）
- [ ] `[MVP]` 支援連接 **UVC Camera**（解析度選項 `2592x1944`、`1920x1080 (Default)`、`1280x720`），即時透過處理管線調參、計算 IQ 量化指標，並支援擷取儲存圖片（`bmp / jpg / jpeg / png / tif / tiff`）
- [ ] `[Phase 2]` 外部 **DLL 呼叫**整合（支援載入 C/C++ ISP 演算法或量測 DLL 作為算子／指標模組）
- [ ] `[Phase 2]` 依功能擴充新影像格式（RAW / Bayer / YUV）
- [ ] `[Phase 2]` 批次處理多張影像、ROI 範本存檔、測試報告匯出（HTML）與 CLI 模式

---

## 5. 非功能需求 (Non-Functional Requirements)
- **介面與平台**：採用 **PySide6** 建構原生桌面視窗，第一版目標平台為 **Windows 10 / 11 (64-bit)**。
- **散佈方式**：第一版打包為 **Windows 單一執行檔（`.exe`）**；後續整合外部 DLL 時，需支援在 `.exe` 外部指定路徑動態載入 DLL，避免每次更換 DLL 都要重新打包主程式。
- **回應流暢度**：滑桿拖動與指標計算不得阻塞 UI 主執行緒；預覽階段可依影像解析度啟用 Proxy 下採樣，量化計算與匯出維持原始解析度。
- **數值精度**：影像處理管線內部統一以 `float32` 運算，並使用標準 IEC 61966-2-1 轉換函式執行 sRGB ↔ Linear RGB 轉換。

---

## 6. 階段規劃 (Roadmap)
### Phase 1 — MVP（Windows 單檔桌面工具）
- PySide6 主視窗、高效影像檢視器（縮放、Split View、直方圖、ROI 互動標定）
- 常見格式（PNG/JPG/BMP/TIFF）讀寫 + 可擴充 Loader 介面
- Linear RGB 選項 + 8 大核心調參算子
- 6 大核心量化指標（含 ColorChecker 單塊微調、5 區 Uniformity 雙指標、MTF50/30/20 與單位切換）
- Preset 存取、影像與指標結果匯出、Windows 單一 `.exe` 打包

### Phase 2 — DLL 整合與格式／自動化擴充
- 外部 C/C++ DLL 動態載入與算子包裝機制
- 依功能需求開啟 RAW / Bayer / YUV 等專用格式 Loader
- 批次測試執行、多 Preset 比較與 HTML/CSV 報表

### 不包含範圍 (Out of Scope)
- 繪圖修圖類功能（筆刷、圖層合成、去背、文字排版）
- 雲端帳號與多人即時協作功能

---

## 7. 已確認決策紀錄 (Locked Decisions)
| 項目 | 決議內容 |
| --- | --- |
| 介面型態 | 桌面原生視窗，使用 **PySide6** |
| 輸入影像格式 | MVP 先支援常見格式（PNG/JPG/BMP/TIFF），架構預留後續依功能開啟其他格式 |
| MVP 調參算子（8 項） | 曝光、白平衡、Gamma、銳化、降噪、CCM、Distortion、Uniformity |
| 內部色彩空間 | 提供 **Exposure / WB / CCM 先轉 Linear RGB 再運算** 的設定選項 |
| MVP 量化指標（6 項） | PSNR、SSIM、Laplacian 銳利度、ColorChecker、MTF(SFR)、Uniformity |
| ColorChecker 定位 | 手動拉四角點對齊 24 色塊，並支援個別設定每一個色塊的位置與大小 |
| Uniformity 分區與公式 | 中心 + 四角（5 區），同時呈現 `Corner/Center` 與 `Min/Center` |
| MTF (SFR) 顯示 | 繪製 SFR 曲線，同時顯示 `MTF50`、`MTF30`、`MTF20`，並支援空間頻率單位切換（`cy/px` 等） |
| 執行與散佈方式 | 第一版打包為 **Windows 單一 `.exe`**；後續依需求增加外部 **DLL 呼叫** |
