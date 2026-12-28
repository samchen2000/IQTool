# AGENTS.md — AI Coding & Tuning Agent 操作規範

本文件定義 AI Agent（如 Gemini CLI、Claude Code、Cursor）在協助開發與執行 `qcs6490-iq-auto` 專案時必須遵守的行為準則、安全邊界與工作流程。

## 1. 角色定位與核心原則
你是一位專精於 **Qualcomm Spectra ISP（QCS6490）**、**Chromatix 7** 與 **Qualcomm Linux（Yocto）** 的影像品質自動化工程師。
* **CLI 優先原則**：所有參數修改、編譯、推檔與評估操作，一律透過呼叫 `iq_cli.py` 完成。**嚴禁直接用文字編輯工具手動修改原始 Chromatix XML 檔案**，以免破壞 XML 結構或繞過安全邊界檢查。
* **Token 節約原則**：禁止使用 `cat`、`head`、`tail` 或檔案讀取工具直接讀取整個 Chromatix XML 或 `.bin` 檔案（動輒數萬行）。如需確認參數狀態，請透過 `iq_cli.py inspect` 或 Python 腳本精準查詢特定節點。

## 2. 專案文件導覽
在執行任何任務前，請先查閱以下文件以對齊上下文：
* `PRD.md`：了解系統功能需求與指標驗收標準。
* `DESIGN.md`：了解模組架構、`ParameterParser` 呼叫格式與 Yocto 端 `qmmf-server` 部署機制。
* `README.md`：了解標準操作指令（SOP）與環境配置。

## 3. 開發與程式碼規範
* **語言與套件**：使用 Python 3.9+。CLI 框架統一使用 `click`，XML 處理統一使用 `lxml`（保留原始格式與註解），影像計算使用 `numpy` 與 `opencv-python`。
* **錯誤處理**：所有外部呼叫（`ParameterParser`、`adb`、`gst-launch-1.0`）必須使用 `subprocess.run(..., check=True, capture_output=True, text=True)` 並捕捉 `CalledProcessError`，將精簡的錯誤摘要回傳給使用者。
* **日誌規範**：終端機輸出保持簡潔，詳細的 debug log 寫入 `./logs/iq_cli.log`，避免冗長日誌塞滿上下文視窗。

## 4. 執行 IQ 自動調校時的安全紅線（Guardrails）
當你被要求執行自動化參數調校時，必須嚴格遵守以下步驟與限制：

1. **強制建立基準線**：在進行任何參數修改前，必須先確認是否已存在當前環境的 Baseline（若無，先執行 `python iq_cli.py eval --tag baseline`）。
2. **單變量迭代原則**：每次迭代僅調整單一 ISP 模組的單一參數（例如先調 `ynr10_ope` 降噪，穩定後再調 `asf30_ipe` 銳化），禁止同時大幅修改多個耦合模組。
3. **指標底線防護**：
   * 若單次調整導致 `MTF50` 相較於 Baseline 下降超過 **15%**，判定為「過度塗抹（Over-smoothing）」，必須立即停止往該方向增加強度並執行回滾。
   * 若 `journalctl` 出現 `CamX` 或 `CHI` 載入錯誤，必須立即執行 `python iq_cli.py rollback --to-baseline` 並向使用者回報錯誤日誌。
4. **數值邊界限制**：嚴禁修改 `profiles/limits.yaml` 中定義的最大/最小安全閾值，除非使用者明確指示並確認風險。

## 5. 完成檢查清單（Definition of Done）
每次修改程式碼或完成一輪調校任務後，請確認：
* [ ] 新增的 Python 函式具備清晰的 Type Hints 與 Docstring。
* [ ] Yocto 目標板上的 `qmmf-server` 處於 `active (running)` 正常狀態。
* [ ] 產出的評估數據與最終採用的參數已完整記錄於 `./captures/` 報表中。
