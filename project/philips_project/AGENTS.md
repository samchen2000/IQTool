# AGENTS.md — Philips Project AI 開發代理與協作規範

本文件依據 `PRD.md` (v1.0) 與 `DESIGN.md` (v1.0) 制定，規範所有協助開發 `philips_project`（Philips IQ Tool）的 AI Agent 與協作者之架構紅線、實作規範與驗收標準。

---

## 1. 任務啟動前必讀順序
執行任何規劃、程式撰寫或重構前，必須先閱讀以下文件：
1. `README.md`：專案原始需求、啟動方式與修改紀錄
2. `PRD.md`：完整功能規格、16 條 IQ / 燈源控制指令集與 AWB 注意事項
3. `DESIGN.md`：分層架構、執行緒模型與目錄結構

---

## 2. 核心架構紅線 (Architecture Guardrails)

1. **PySide6 專屬 UI 層與核心嚴格解耦**
   - UI 層一律使用 **PySide6**，禁止混用 PyQt5/PyQt6 或 Tkinter。
   - `src/philips_iq_tool/core/` **嚴禁 import `PySide6`**；指令目錄、序列埠服務與攝影機服務都必須能脫離 GUI 獨立運作與進行 `pytest` 單元測試。
2. **禁止阻塞 PySide6 主執行緒**
   - UVC Camera 影格擷取（`CameraWorker`）與序列埠持續讀取（`SerialReaderWorker`）必須在獨立 `QThread` 中運行，透過 Qt Signal 更新 UI。
   - 關閉視窗（`closeEvent`）時必須正確停止所有背景執行緒並釋放相機與 COM 埠。
3. **指令集與防呆規則單一來源 (Single Source of Truth)**
   - 所有 IQ / 燈源控制指令的語法、說明、常用範例與注意事項必須集中維護於 `src/philips_iq_tool/core/commands.py`，禁止在 UI 元件中硬編碼指令文字。
   - 針對 `iq_awb model 1` 的當機風險防呆（`check_command_warning`）不可移除。

---

## 3. 開發流程與程式碼規範

1. **文件同步**：
   - 新增指令、調整 UI 互動或修改架構時，須同步更新 `PRD.md`、`DESIGN.md` 與 `README.md` 修改紀錄。
2. **Python 程式碼規範**：
   - 全部公開 API 與函式須具備 Python 3.11+ Type Hints。
   - 序列埠解碼必須使用 `errors="replace"`，避免開發板開機階段輸出非 UTF-8 位元組導致程式崩潰。
   - 影像轉換（OpenCV `BGR` → `RGB` → `QImage`）必須確保記憶體連續性並複製 `QImage` 資料，避免跨執行緒緩衝區被覆寫造成畫面撕裂或閃退。
3. **品質檢查指令（變更後必跑）**：
   - `.venv\Scripts\python.exe -m ruff check src tests`
   - `.venv\Scripts\python.exe -m pytest -v`

---

## 4. 測試與驗收標準
- **指令目錄測試 (`test_commands.py`)**：驗證 16 條指令皆存在、皆含說明與範例，且 `iq_awb model 1` 能正確觸發警告。
- **序列埠服務測試 (`test_serial_service.py`)**：以 Mock 驗證連線/斷線、常用 Baud Rate、換行符編碼與讀寫收發。
- **攝影機服務測試 (`test_camera_service.py`)**：以 Mock 驗證相機開啟、BGR→RGB 轉換、解析度設定與資源釋放。
- **UI 冒煙與互動測試 (`test_ui_smoke.py`)**：驗證主視窗啟動、選擇 Command 後下方說明框正確更新「說明 / 常用範例」、範例帶入輸入框，以及 Serial 連線成功訊息正常顯示。
