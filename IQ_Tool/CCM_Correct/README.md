# ChromaLab CCM — 24 ColorChecker 色彩校正分析桌面應用程式 (Python AP)

一套專為相機 ISP 調校、光學檢測與影像色彩實驗室設計的 Python 桌面應用程式（PyQt6 + OpenCV + NumPy + SciPy + openpyxl）。

## 核心功能
- **可移動與四點透視調整的 24 色塊 ROI 圖框**：支援整體拖曳與四角獨立拖曳，透過投影變換（Homography）精準框選傾斜拍攝之 24 ColorChecker。
- **3×3 CCM 色彩校正矩陣求解（9 個係數）**：
  - 白平衡約束最小平方法（每列總和 = 1.0）
  - 標準最小平方法（OLS）
  - Ridge 正規化求解（抗雜訊）
  - CIEDE2000 非線性最佳化（使用 `scipy.optimize.least_squares` 直接最小化 ΔE_2000）
- **完整色差指標分析**：輸出每個色塊校正前後之 **ΔE_2000** 與 **ΔC_ab**，以及全 24 色塊平均（Mean）與最大值（Max），附帶 CIE a*b* 向量圖。
- **即時預覽與參數調整**：支援原圖 ROI 模式、即時左右分割預覽、校正後全圖預覽；即時調整取樣比例、Gamma、白平衡增益與曝光補償。
- **批次處理（多執行緒）**：一次載入多張圖片或整個資料夾，背景執行緒批次計算 CCM 並彙總比較。
- **Excel 報告匯出 (.xlsx)**：自動產出含色塊底色標記、3×3 CCM 數值表、24 色塊明細與批次彙總之專業 Excel 報表。

## 專案檔案結構
```text
ChromaLab_CCM_Python_AP/
├── main.py              # PyQt6 主視窗、即時參數面板、報表檢視與批次處理介面
├── roi_canvas.py        # 互動式 4 點透視 ROI 框選畫布與即時分割預覽控制項
├── ccm_engine.py        # 24 ColorChecker 標準值、Homography 取樣、CCM 求解、ΔE_2000 / ΔC_ab 核心
├── batch_worker.py      # QThread 多執行緒批次影像分析工作器
├── excel_exporter.py    # openpyxl 格式化多工作表 Excel 報告匯出模組
├── requirements.txt     # Python 套件相依清單
└── README.md
```

## 安裝與啟動
建議使用 Python 3.10 以上版本：
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

## 打包為獨立電腦執行檔 (.exe)
```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "ChromaLab_CCM" main.py
```
打包完成後執行檔將位於 `dist/ChromaLab_CCM.exe`。
