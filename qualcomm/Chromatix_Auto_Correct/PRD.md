# PRD.md — QCS6490 (Qualcomm Linux / Yocto) Chromatix 7 自動化 IQ 調校工具

## 1. 產品願景與背景
在 Qualcomm QCS6490（Spectra 570 ISP）與 Qualcomm Linux（Yocto）平台上進行影像品質（IQ）調校時，傳統流程需仰賴人工在 Chromatix GUI 逐項修改 XML、手動編譯、透過 ADB 推送 `.bin` 至板端、重啟 `qmmf-server` 並手動拍圖分析，單次迭代耗時且容易因人為操作失誤導致系統異常。

本專案旨在打造一套名為 **`iq-cli`** 的純命令列（CLI）自動化調校工具，將「修改 → 編譯 → 部署 → 拍圖評估 → 自動回滾」封裝為標準指令，讓 IQ 工程師與 AI Coding Agent 能以高效率、低 Token 消耗且安全可控的方式完成自動化參數尋優。

## 2. 目標用戶與使用場景
* **核心用戶**：ISP 影像調校工程師、Camera 系統整合工程師、AI Coding Agent（如 Gemini CLI、Claude Code）。
* **核心場景**：
  1. **快速單步驗證**：透過一行 CLI 指令修改特定 Gain/Lux 區段的 ISP 參數並即時在 Yocto 開發板上生效。
  2. **客觀畫質回歸測試**：在固定燈箱環境下，自動擷取測試圖卡影像並計算 SNR（訊噪比）與 MTF50（銳利度），量化每次調整的得失。
  3. **無人值守自動尋優**：設定目標 SNR 與最低 MTF50 門檻，由 CLI 自動執行網格搜尋（Grid Search），尋找降噪與細節保留的最佳平衡點。

## 3. 功能性需求（Functional Requirements）

| 編號 | 模組名稱 | 功能描述 | 驗收標準（Acceptance Criteria） |
| :--- | :--- | :--- | :--- |
| **FR-01** | **精準參數修改** (`set`) | 支援指定 Chromatix 7 模組（如 `ynr10_ope`、`anr10_ope`、`asf30_ipe`）、Trigger 區間（Gain 或 Lux）與目標參數鍵值進行修改。 | 1. 修改前自動備份原始 XML。<br>2. 僅修改指定區間節點，不破壞 XML 結構與註解。<br>3. 超出 `limits.yaml` 安全範圍時拒絕寫入並報錯。 |
| **FR-02** | **自動二進位編譯** (`build`) | 封裝 `ParameterParser` 命令列工具，將修改後的 XML 專案編譯為目標 `.bin` 檔。 | 1. 編譯成功產出有效 `.bin` 檔。<br>2. 若發生 XSD 版本不符或語法錯誤，立即捕捉錯誤訊息並回傳非零退出碼。 |
| **FR-03** | **Yocto 自動部署** (`deploy`) | 透過 ADB 停止 `qmmf-server`、推送 `.bin` 至 `/usr/lib/camera/` 並重啟服務。 | 1. 自動處理 Yocto 根目錄唯讀掛載問題（`remount,rw`）。<br>2. 重啟後監控 `journalctl` 3 秒，若出現 CamX/CHI 載入錯誤立即觸發自動還原。 |
| **FR-04** | **拍圖與指標評估** (`eval`) | 透過 `qtiqmmfsrc` 擷取穩定幀並拉回主機，自動計算 ROI 區域的 SNR 與 MTF50。 | 1. 支援跳過初始未收斂幀數（預設 15 幀）或鎖定手動曝光/Gain。<br>2. 輸出 JSON/CSV 報表，並支援與 Baseline 數值進行百分比差異比對。 |
| **FR-05** | **自動尋優與回滾** (`optimize` / `rollback`) | 支援指定參數區間進行步進迭代測試，並具備異常與指標惡化自動回滾機制。 | 1. 當 `MTF50` 低於設定門檻或服務崩潰時，自動還原至上一個最佳 `.bin` 版本。<br>2. 支援隨時透過指令一鍵還原至初始 Baseline。 |

## 4. 非功能性需求（Non-Functional Requirements）
* **高穩定性與安全性**：任何部署失敗或 ISP 崩潰不得使 QCS6490 開發板陷入無限重啟或相機服務永久失效，必須保證 100% 可回滾至 Baseline。
* **AI 友善與低 Token 消耗**：所有 CLI 指令的標準輸出（Stdout）必須精簡、結構化（支援 `--json` 輸出），嚴禁將數萬行的 XML 內容直接印出至終端機。
* **跨平台相容性**：主機端 Python CLI 需同時支援 Linux（Ubuntu）與 Windows 開發環境。

## 5. 專案範圍界定（Scope）
* **包含（In-Scope）**：Chromatix 7 XML 解析與修改、CLI 封裝、ADB 與 `qmmf-server` 控制、GStreamer 拍圖、灰階 SNR 與斜邊 MTF50 計算。
* **不包含（Out-of-Scope）**：Chromatix GUI 視覺化介面開發、Sensor Driver 暫存器底層開發、自動光學對焦馬達（VCM）硬體校準。
