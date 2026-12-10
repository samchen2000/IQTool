# PRD — Philips Project UVC Camera & Serial IQ 除錯工具

> **專案名稱**：Philips IQ Tool（UVC Camera 影像檢視與序列埠 IQ 指令除錯工具）  
> **文件版本**：v1.1  
> **最後更新**：2026-12-10  

---

## 1. 專案概述 (Project Overview)
* **專案名稱**：UVC Camera 透過序列埠指令進行影像測試與除錯工具（Philips Project）。
* **核心目標**：使用 Python 與 **PySide6** 開發桌面視窗應用程式，即時顯示電腦連接的 UVC Camera 影像，並透過序列埠（Serial / COM）連接嵌入式開發板、路由器或交換器，讓工程師能即時下達 IQ 調校與光源控制指令、檢視即時回傳訊息，加速影像參數調校與開機除錯流程。

---

## 2. 功能需求規格 (Functional Requirements)

### 2.1 PySide6 視窗與高效影像檢視器
* **FR-01（PySide6 桌面視窗）**：採用 **PySide6 (Qt6)** 建構深色工程風格桌面視窗，支援自由拖曳調整左右分割面板（影像檢視區 / 序列埠與指令互動區）。
* **FR-02（高效影像檢視器）**：
  * 基於 `QGraphicsView` 實作高效影像顯示，影像預設於視窗中**置中顯示**，支援滑鼠滾輪縮放（Zoom In/Out）、滑鼠左鍵拖曳平移（Pan）、視窗縮放自動置中適配、一鍵「適應視窗（Fit）」與「1:1 原始比例」。
  * 狀態列即時顯示畫面解析度、FPS 與目前縮放倍率。
  * 支援一鍵截圖（Snapshot），將當前畫面存為 PNG 影像。

### 2.2 UVC Camera 連線與顯示
* **FR-03（相機掃描與選擇）**：自動偵測電腦中可用的 UVC Camera，提供下拉選單選擇與「重新掃描」按鈕。
* **FR-04（影像串流控制）**：
  * 支援解析度選單（預設 / 540×540 / 640×480 / 768×768 / 960×540 / 1080×1080 / 1280×720 / 1920×1080）。
  * 提供「開啟相機」與「關閉相機」控制，並在背景執行緒獨立擷取影像，確保 UI 操作不卡頓。

### 2.3 序列埠（Serial / COM）連線與互動對話框
* **FR-05（COM 埠自動偵測）**：透過下拉選單列出目前電腦中使用中／可用的 COM 埠（顯示埠號與裝置名稱），並提供「重新整理」按鈕。
* **FR-06（Baud Rate 速度設定）**：提供下拉選單列出常用序列埠速率：`9600`、`19200`、`38400`、`57600`、`115200`（預設）、`230400`、`460800`、`921600`。
* **FR-07（連線成功訊息提示）**：序列埠連線成功後，明確顯示「連線成功」提示訊息（包含互動對話框系統訊息、狀態指示燈更新與連線成功提示訊息框）。
* **FR-08（互動式序列埠對話框）**：
  * 即時顯示開發板回傳訊息（RX）、使用者發送指令（TX）與系統事件（SYS），並以顏色區分。
  * 支援指令輸入框（按 `Enter` 或點擊「發送」送出）、上下方向鍵切換歷史指令、換行符號選擇（`\r\n` / `\n` / `\r` / 無）、時間戳記開關、自動捲動、清除畫面與匯出紀錄。

### 2.4 Command 指令菜單與說明 / 常用範例面板
* **FR-09（指令選單）**：提供完整的 Command 下拉／列表菜單，涵蓋本專案全部 IQ 除錯與燈源控制指令。
* **FR-10（說明與常用範例顯示）**：選擇任一指令後，下方說明對話框立即顯示該指令的完整「語法」、「說明 / 常用範例」及「注意事項」。
* **FR-11（範例快速帶入與發送）**：提供該指令的常用範例快速按鈕，點擊可一鍵填入序列埠輸入框（或雙擊直接發送），減少手動打字錯誤。
* **FR-12（危險指令防呆警示）**：當選擇 `iq_awb` 時明顯標註 AWB 模式注意事項；若使用者送出 `iq_awb model 1`，彈出風險確認對話框，提醒在 `ian.color_temp.disable: true` 下會觸發 `assert` 當機。
* **FR-13（`iq_ccm` 互動式 3×3 矩陣編輯）**：
  * 當下拉菜單選到 `iq_ccm` 時，自動發送 `iq_ccm` 查詢目前 CCM 矩陣。
  * 自動解析序列埠回傳的 `IQ_CCM: hw=... [[c00, c01, c02], [c10, c11, c12], [c20, c21, c22]]` 9 個浮點數，填入介面顯示的 9 個輸入框（3×3 排布）。
  * 使用者修改數值並點擊「確認帶入快速範例」後，自動產生 `iq_ccm <val0> ... <val8>` 並帶入快速範例列表。

---

## 3. Command 指令集參考手冊

| **指令** | **說明 / 常用範例** |
|---|---|
| `iq_status` | 查看目前 IPA 狀態、各模組開關、即時曝光/Gain、覆寫值與 5×5 AE 亮度矩陣 |
| `iq_ae_get` | 列出目前 RAM 中的所有 AGC/AE 參數 |
| `iq_ae_set <key> <val>...` | 即時修改 AGC 參數（改 `target` 時若未指定 `low`/`high` 且超出範圍會自動平移 band）：<br>`iq_ae_set target 85 low 75 high 95`<br>`iq_ae_set fn0 0.25 fm0 0.30 delay 3`<br>`iq_ae_set flicker none`（可選 `full` / `part` / `none`）<br>`iq_ae_set mode highlight`（可選 `avg` / `highlight` / `lowlight` / `thresh`）<br>`iq_ae_set hl_lo 119 hl_hi 202 hl_w 2 hl_off 0`<br>`iq_ae_set log 1`（開啟即時 AE 收斂 `IQ_AE:` 串口 log，`0` 關閉） |
| `iq_ae_weight <...>` | 設定 5×5 測光權重：`iq_ae_weight uniform` / `center` / 25 個整數 (`0..255`) |
| `iq_ae_dump` | 將目前調整好的 AE 參數印成可直接貼回 `gc2607_default.json` 的 `"agc": { ... }` JSON |
| `iq_exp [val\|0xhex\|auto]` | 讀取或手動鎖定曝光行數（會暫停 AGC），例如 `iq_exp 0x0537`；`iq_exp auto` 恢復 AGC |
| `iq_gain [idx\|auto]` | 讀取或手動鎖定 Gain LUT index (`0..max`)，例如 `iq_gain 4`；`iq_gain auto` 恢復 AGC |
| `iq_color [auto\|br/cn/st/hue]` | 例如 `iq_color br 10 cn 135 st 128 hue 0`，或 `iq_color auto` |
| `iq_gamma [auto\|<param>]` | 例如 `iq_gamma 0.50`（範圍 `0.15..3.00`），或 `iq_gamma auto` |
| `iq_awb [...]` | `iq_awb` / `iq_awb model <0..3>` / `iq_awb ct 5000` / `iq_awb wbg <r> <b>` / `iq_awb wbg auto` |
| `iq_ccm` | `iq_ccm`（查詢目前 CCM 矩陣與模式）<br>`iq_ccm auto`（恢復 IPA 自動控制）<br>`iq_ccm identity`（快速切回單位矩陣）<br>`iq_ccm 2.477 -1.383 -0.094 -0.374 1.374 0.001 -0.154 0.001 1.153`（一次設定完整 3×3 矩陣，row-major 9 個浮點數）<br>`iq_ccm row 0 2.600 -1.500 -0.100`（只修改單一列 `row <0\|1\|2> <c0> <c1> <c2>`，其餘兩列保留目前值） |
| `iq_sharpen [auto\|...]` | `iq_sharpen <h_thresh> <l_thresh> <h_coeff> <m_coeff>` 或 `iq_sharpen auto` |
| `iq_bf [auto\|<level>]` | `iq_bf <0..20>` 或 `iq_bf auto` |
| `iq_enable <mod> <0\|1>` | 開關模組：`agc`、`awb`、`gamma`、`sharpen`、`bf`、`color`、`ccm`、`blc`、`dm` |
| `iq_reset` | 將 RAM 參數全部還原為編譯進 Flash 的預設 JSON 並清除手動覆寫 |
| `iq_ae_set log <0\|1>` | 開關 AE 即時收斂串口 log |
| `camera_light_set <white\ir\nuv> <0.0~100.0>` | 設定 light source 與亮度，例如：<br>`camera_light_set white 0`（關閉白光 LED）<br>`camera_light_set white 50`（白光 50%）<br>`camera_light_set ir 100`（開啟 IR 100%）<br>`camera_light_set ir 0`（關閉 IR）<br>`camera_light_set nuv 100`（開啟 NUV 100%） |

---

## 4. 注意事項（AWB 模式與 IAN Color Temp）

| AWB 模式 | `ian.color_temp.disable: true` 的影響 |
|---|---|
| `model = 3` (`fixed_ct`，目前預設) | 無副作用，且必須關閉，否則 IAN 每幀都會覆蓋 `ct` 導致 CCM 失效。 |
| `model = 2` (`zone`) + `export_ct: true` | 無副作用，且建議關閉，由 AWB 自己發布 `ct` 給 ACC（CCM / Saturation / LSC），避免與 IAN 互搶 `ct`。 |
| `model = 0` (`gray_world`) | AWB 本身正常運作，但因 `model 0` 不會輸出 `ct`，關掉 IAN CT 後 ACC（CCM / Saturation / LSC）就沒有動態色溫可查表。 |
| `model = 1` (`ct_index`) | 唯一會出問題的模式：`model 1` 強依賴 IAN 產生的 `rg_bg.range` / `rg` / `bg`，初始化時有 `assert(esp_ipa_has_var(ipa, "rg_bg.range"))`，若切 `iq_awb model 1` 會直接觸發 assert 當機。 |

---

## 5. 非功能性需求與驗收標準
1. **回應流暢度**：相機擷取與序列埠 I/O 皆在背景執行緒執行，不得阻塞 PySide6 主事件迴圈。
2. **無硬體可測性**：核心邏輯（指令目錄、序列埠封裝、相機封裝）與 UI 嚴格解耦，可在無實體相機與無實體 COM 埠的電腦上透過 Mock 完成自動化測試。
3. **資源安全**：關閉視窗時自動釋放相機與關閉序列埠，不遺留背景執行緒或鎖死 COM 埠。
