# DESIGN.md — QCS6490 (Qualcomm Linux / Yocto) Chromatix 7 自動化 IQ 調校工具

## 1. 系統概述
本工具（`iq-cli`）旨在為搭載 Qualcomm QCS6490（Spectra 570 ISP）與 Qualcomm Linux（Yocto）的設備提供純命令列（CLI）的自動化影像品質（IQ）參數調整閉環。系統透過修改 Chromatix 7 XML 專案、編譯二進位參數檔（`.bin`）、部署至 Yocto 目標板、重啟 `qmmf-server` 並擷取影像計算客觀指標，實現單步快速驗證與自動化迭代尋優。

## 2. 系統架構流程
```text
[Host PC: Windows/Linux]                                  [Target: QCS6490 Yocto]
┌───────────────────────────────────────────┐             ┌─────────────────────────────┐
│ 1. xml_editor.py                          │             │                             │
│    解析並修改 Chromatix 7 XML (Gain/Lux)   │             │                             │
│                   │                       │             │                             │
│                   ▼                       │             │                             │
│ 2. compiler.py                            │             │                             │
│    呼叫 ParameterParser 產出 tuned.bin     │             │                             │
│                   │                       │             │                             │
│                   ▼                       │  ADB Push   │                             │
│ 3. adb_bridge.py ─────────────────────────┼────────────►│ /usr/lib/camera/            │
│    重啟 qmmf-server & 監控 journalctl      │             │ systemctl restart qmmf...   │
│                   │                       │             │              │              │
│                   ▼                       │  GStreamer  │              ▼              │
│ 4. capture_eval.py ◄──────────────────────┼─────────────│ qtiqmmfsrc 擷取 YUV/RAW/JPG │
│    計算 SNR / MTF / Delta-E 與自動 Rollback│             │                             │
└───────────────────────────────────────────┘             └─────────────────────────────┘
```

## 3. 核心模組設計規格

### 3.1 `core/xml_editor.py`（XML 參數編輯器）
* **職責**：安全讀取與修改 Chromatix 7 模組（如 `ynr10_ope`、`anr10_ope`、`asf30_ipe`、`cc13_ipe`）。
* **關鍵機制**：
  * **Trigger 區間定位**：依據輸入的 `Gain`（如 `800-1600`）或 `Lux Index`，自動搜尋對應的 `<trigger>` 節點並更新目標 Tag 數值。
  * **邊界防護（Guardrails）**：讀取 `profiles/limits.yaml`，若輸入數值超出安全範圍則拒絕寫入，防止 ISP 硬體暫存器溢位。
  * **快照備份**：每次修改前將原始 XML 複製至 `backups/<timestamp>/`。

### 3.2 `core/compiler.py`（二進位編譯器封裝）
* **職責**：封裝 Qualcomm `ParameterParser` CLI 工具，將 XML 編譯為 `.bin`。
* **標準執行介面**：
  ```bash
  ParameterParser "<out_dir>/com.qti.tuned.<sensor>.bin" r "<chromatix_proj_dir>" -m"<module>" -n"Default"
  ```
* **錯誤攔截**：解析 stdout/stderr，若發生 XSD Schema 版本不符或 XML 語法錯誤，立即回傳非零狀態碼並中斷後續部署。

### 3.3 `core/adb_bridge.py`（Yocto 裝置控制橋接）
* **職責**：處理與 QCS6490 Yocto 系統的檔案傳輸、服務重啟與日誌監控。
* **Yocto 專屬部署路徑與指令**：
  * **目標路徑**：`/usr/lib/camera/`（視具體 BSP 分區設定，可能需先執行 `mount -o remount,rw /`）。
  * **服務重啟流程**：
    ```bash
    adb shell "systemctl stop qmmf-server"
    adb push com.qti.tuned.<sensor>.bin /usr/lib/camera/
    adb shell "sync && systemctl start qmmf-server"
    ```
  * **異常監控**：背景執行 `adb shell "journalctl -u qmmf-server -f"`，若 3 秒內出現 `CamX` 或 `CHI` 載入失敗錯誤，立即觸發自動還原（Rollback）。

### 3.4 `core/capture_eval.py`（Yocto 拍圖與客觀指標計算）
* **職責**：在 Yocto 端觸發拍圖並回傳電腦計算畫質指標。
* **拍圖指令（GStreamer Pipeline）**：
  * 透過 `qtiqmmfsrc` 擷取穩定幀（跳過前 15 幀等待 3A 收斂，或指定手動曝光/Gain）：
    ```bash
    gst-launch-1.0 -e qtiqmmfsrc num-buffers=15 ! video/x-raw,format=NV12,width=1920,height=1080 ! multifilesink location=/tmp/frame_%02d.yuv
    ```
* **指標演算法**：
  * **SNR（訊噪比）**：針對灰階卡（Gray Patch）計算 \(20 \log_{10}(\mu / \sigma)\)。
  * **MTF50（銳利度）**：針對斜邊（Slanted-Edge）ROI 計算空間頻率響應。
  * **Auto-Rollback 邏輯**：若 `new_mtf < baseline_mtf * 0.85`（過度降噪導致細節嚴重遺失），自動還原上一版 `.bin` 檔。

## 4. 專案目錄結構
```text
qcs6490-iq-auto/
├── iq_cli.py                 # 主程式入口 (Python Click/Typer)
├── config.yaml               # 全域路徑設定 (ParameterParser 路徑、Sensor 名稱)
├── profiles/
│   └── limits.yaml           # 各 ISP 模組參數安全上下限定義
├── core/
│   ├── xml_editor.py
│   ├── compiler.py
│   ├── adb_bridge.py
│   └── capture_eval.py
├── backups/                  # 自動備份區 (XML 與 .bin 歷史版本)
├── captures/                 # 拉回的測試影像與指標報表 (JSON/CSV)
├── DESIGN.md                 # 本架構設計文件
└── README.md                 # 操作手冊
```
