# 產品需求文件 (PRD)：溫室與家庭水耕蔬菜早期病蟲害即時監控與影像分析系統

## 1. 專案概述 (Project Overview)
* **專案名稱**：PhytoSense-IR（雙模態紅外線植生病蟲害智慧監測系統）
* **應用場景**：溫室葉菜類栽培、家庭室內水耕系統之近距離自動化監測。
* **核心目標**：利用現有 IR LED Camera 連接電腦，透過 Python 應用程式（AP）即時擷取可見光與近紅外線影像，計算偽常態化差異植生指標（Pseudo-NDVI），並結合深度學習模型進行早期病蟲害分類與病灶熱區視覺化。
* **目標作物**：葉菜類（如：萵苣／生菜、小白菜、青江菜）。

---

## 2. 系統架構與運作流程 (System Architecture)
```
[硬體層] IR LED Camera + 補光控制 (白光/紅光 vs. 850nm IR)
│  (USB 影像串流 / Serial 光源切換訊號)
▼
[影像前處理層] OpenCV 影像對齊 ➔ 18% 灰卡光照校正 ➔ 通道分離 (Red & NIR)
│
▼
[演算與推論層] Pseudo-NDVI 矩陣計算 ➔ 葉片分割 (ROI) ➔ AI 分類模型推論
│
▼
[應用與介面層] Python GUI (即時監控畫面、NDVI 熱力圖疊加、異常告警與歷史紀錄)
```

---

## 3. 功能性需求 (Functional Requirements)

### 3.1 影像擷取與硬體控制模組 (`capture_module.py`)
* **FR-1.1 雙模態分時拍攝**：支援自動或手動觸發拍攝模式。系統依序擷取「可見光幀（Frame_VIS，提取 Red 通道）」與「近紅外幀（Frame_NIR，開啟 IR LED 擷取灰階反射）」，兩幀間隔需小於 200ms 以避免葉片晃動重影。
* **FR-1.2 單幀相容模式**：若硬體無法程式控制 LED 切換，需支援直接讀取雙帶通濾鏡（Dual-bandpass）影像，分離 R 通道（紅光）與 B/G 通道（近紅外光）。
* **FR-1.3 攝影機參數鎖定**：啟動時自動鎖定曝光時間（Exposure）、增益（Gain）與白平衡（White Balance），避免自動曝光破壞光譜數值一致性。

### 3.2 光譜校正與指標計算模組 (`ndvi_processor.py`)
* **FR-2.1 灰卡光照正規化**：使用者可框選畫面中的標準灰卡（18% Gray Card）ROI，系統以此基準動態校正環境光強度誤差。
* **FR-2.2 Pseudo-NDVI 計算**：逐像素計算植生指標，公式為：
  $[\text{Pseudo-NDVI} = \frac{\text{NIR}_{\text{norm}} - \text{Red}_{\text{norm}}}{\text{NIR}_{\text{norm}} + \text{Red}_{\text{norm}} + \epsilon}]$
  （其中 ε = 10⁻⁵ 防止分母為零）。
* **FR-2.3 背景濾除（葉片分割）**：設定 NDVI 閾值（例如 NDVI > 0.15）或結合綠色色域遮罩，自動過濾水耕栽培板、水體與背景雜訊，僅保留植物葉片區域。

### 3.3 AI 病蟲害分類與診斷模組 (`ai_classifier.py`)
* **FR-3.1 四分類即時推論**：將校正後的「RGB 影像 + Pseudo-NDVI 單通道圖」合併為 4 通道輸入（或雙流特徵融合），輸出以下 4 類別機率分布：
  1. `Healthy`（健康）
  2. `Pest_Damage`（蟲害啃食：缺刻、孔洞）
  3. `Disease`（真菌／細菌病害：葉斑、白粉、軟腐初期）
  4. `Abiotic_Stress`（非生物逆境：缺肥、缺水萎凋）
* **FR-3.2 早期預警機制**：當整體葉片健康但局部區域之 Pseudo-NDVI 連續 24 小時下降超過設定閾值（如下降 > 15%），觸發「潛伏期異常預警」。

### 3.4 即時監控使用者介面 (`app_ui.py`)
* **FR-4.1 四宮格即時視窗**：同步顯示 (1) 原始可見光畫面、(2) 近紅外灰階畫面、(3) 偽彩色 NDVI 熱力圖（Colormap: JET/RdYlGn）、(4) AI 診斷標註框與信心度。
* **FR-4.2 數據儀表板**：即時顯示當前畫面平均 NDVI、受損面積佔比（%）、分類結果與系統 FPS。
* **FR-4.3 歷史趨勢與資料匯出**：定時將時間戳記、NDVI 均值、AI 診斷結果寫入本地端 SQLite 或 CSV，並自動儲存異常事件截圖供後續模型再訓練（Retraining）。

---

## 4. 非功能性需求 (Non-Functional Requirements)
* **NFR-1 即時性效能**：在一般筆電或桌機 CPU 環境下，單次完整分析（含影像前處理 + NDVI 計算 + AI 推論）延遲需 < 500 ms（維持 ≥ 2 FPS 監控流暢度；純預覽畫面需 ≥ 15 FPS）。
* **NFR-2 模組化架構**：影像擷取、演算法計算與 UI 介面需完全解耦，方便未來替換不同型號的相機或升級 AI 權重檔（`.onnx` / `.pt`）。
* **NFR-3 離線運作能力**：所有推論與資料儲存皆於本地端執行，不依賴外部網路連線。

---

## 5. 建議技術棧與專案目錄結構 (Tech Stack & Directory)

### 技術棧選型
* **開發語言**：Python 3.9+
* **影像處理**：OpenCV (`opencv-python`), NumPy
* **深度學習推論**：ONNX Runtime（推薦，CPU 推論速度最快）或 PyTorch (`ultralytics` YOLOv8-cls / MobileNetV3)
* **GUI 框架**：PySide6 / PyQt6（適合本地端高效能即時影像視窗）
* **資料視覺化與儲存**：Matplotlib, Pandas, SQLite3

### 建議專案目錄結構
```text
PhytoSense-IR/
├── PRD.md                  # 本專案需求文件
├── requirements.txt        # Python 套件相依清單
├── config.yaml             # 相機參數、NDVI閾值、分類標籤設定檔
├── main.py                 # 主程式進入點
├── core/
│   ├── capture.py          # 相機讀取與光源時序控制
│   ├── calibration.py      # 灰卡校正與影像對齊
│   ├── ndvi_engine.py      # Pseudo-NDVI 計算與偽彩色渲染
│   └── classifier.py       # AI 模型載入與推論邏輯
├── ui/
│   └── dashboard.py        # 即時監控視窗與圖表元件
├── models/
│   └── plant_cls_v1.onnx   # 訓練完成的分類模型權重
└── data/
    ├── logs/               # 監測紀錄 CSV / SQLite
    └── captures/           # 異常告警自動存檔影像

```
---
## 6. 開發里程碑 (Development Milestones)

* **Phase 1（環境與光譜驗證）**：完成 capture.py 與 ndvi_engine.py，確認相機在開啟 IR LED 下能穩定輸出偽彩色 NDVI 熱力圖，並驗證健康與枯黃葉片的數值差異。
* **Phase 2（UI 介面與資料收集工具）**：搭建 dashboard.py，加入「一鍵標註存圖」功能，於水耕區累積 4 類目標影像資料集。
* **Phase 3（AI 模型訓練與整合）**：訓練輕量級分類模型匯出為 ONNX 格式，串接 classifier.py 實現即時病蟲害判讀與告警紀錄。
* **Phase 4（實地壓力測試）**：於溫室或水耕環境連續運行 72 小時，微調日夜光線變化下的灰卡校正與誤報率。
