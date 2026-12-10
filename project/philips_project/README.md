# 說明
## 專案製作提示詞(1)
1. 我要製作一個視窗軟體,使用 python來製作,使用 **PySide6** 實作視窗、高效影像檢視器
2. 連接 UVC camera, 視窗軟體可以選擇電腦中使用的camera, 並將camera 畫面顯示在視窗中.
3. 增加序列埠（Serial）連線：可透過 COM 埠連接路由器、交換器或嵌入式開發板，進行底層設定與開機除錯。
    - 可以設定 COM(依照目前電腦中使用中的COM,使用下拉選單來選擇)
    - 可以設定 Speed ,使用下拉選單來選擇(列出常用的).
    - 連線成功後顯示一個連線成功的訊息.
    - 在視窗中增加一個對話框,顯示訊息並可以互動.
4. 設定一個 command 的菜單 選擇指令 下面對話框會顯示"說明 / 常用範例"
command 指令集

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
| `iq_sharpen [auto\|...]` | `iq_sharpen <h_thresh> <l_thresh> <h_coeff> <m_coeff>` 或 `iq_sharpen auto` |
| `iq_bf [auto\|<level>]` | `iq_bf <0..20>` 或 `iq_bf auto` |
| `iq_enable <mod> <0\|1>` | 開關模組：`agc`、`awb`、`gamma`、`sharpen`、`bf`、`color`、`ccm`、`blc`、`dm` |
| `iq_reset` | 將 RAM 參數全部還原為編譯進 Flash 的預設 JSON 並清除手動覆寫 |
| `iq_ae_set log <0\|1>` | 開關AE |
| `camera_light_set <white\ir\nuv> <0.0~100.0>` | 設定 light source 與 亮度 例如: <br>`camera_light_set white 0`（關閉白光 LED）<br>`camera_light_set white 50`（白光 50%）<br>`camera_light_set ir 100`（開啟 IR 100%）<br>`camera_light_set ir 0`（關閉 IR）<br>`camera_light_set nuv 100`（開啟 NUV 100%） |

## 注意事項
| AWB 模式 | `ian.color_temp.disable: true` 的影響 |
|---|---|
| `model = 3` (fixed_ct，目前預設) | 無副作用，且必須關閉，否則 IAN 每幀都會覆蓋 `ct` 導致 CCM 失效。 |
| `model = 2` (zone) + `export_ct: true` | 無副作用，且建議關閉，由 AWB 自己發布 `ct` 給 ACC（CCM / Saturation / LSC），避免與 IAN 互搶 `ct`。 |
| `model = 0` (gray_world) | AWB 本身正常運作，但因 `model 0` 不會輸出 `ct`，關掉 IAN CT 後 ACC（CCM / Saturation / LSC）就沒有動態色溫可查表。 |
| `model = 1` (ct_index) | 唯一會出問題的模式：`model 1` 強依賴 IAN 產生的 `rg_bg.range` / `rg` / `bg`，初始化時有 `assert(esp_ipa_has_var(ipa, "rg_bg.range"))`，若切 `iq_awb model 1` 會直接觸發 assert 當機。 |

5. 增加 PRD.md 將程式的專案內容更新
6. 增加 DESIGN.md 
7. 增加 AGENTS.md

## 專案製作提示詞(2)
在"philips_project" 資料夾中.
1. 增加四個解析度  960x540, 540x540, 1080x1080, 768x768
2. 請幫我分析影像顯示 在視窗中的位置偏左上,請幫我居中.
3. 在"選擇指令"下拉菜單中 增加 command 指令選項

| **指令** | **說明 / 常用範例** |
|---|---|
| iq_ccm | `iq_ccm` (查詢目前 CCM 矩陣與模式)<br>`iq_ccm auto` (恢復 IPA 自動控制) <br>`iq_ccm identity` (快速切回單位矩陣（方便對照效果）)<br>`iq_ccm 2.477 -1.383 -0.094 -0.374 1.374 0.001 -0.154 0.001 1.153` (一次設定完整 3×3 矩陣（依 row-major 順序給 9 個浮點數）)<br>`iq_ccm row 0 2.600 -1.500 -0.100`(只修改單一列（row <0\1\2> <c0> <c1> <c2>，其餘兩列保留目前值）,iq_ccm row 0 2.600 -1.500 -0.100) |
4. 當下拉菜單選到 iq_ccm 會先下 指令`iq_ccm` , 讀取serial 對話框中  "IQ_CCM: hw=ON [[1.000, 0.000, 0.000], [0.000, 1.000, 0.000], [0.000, 0.000, 1.000]]" 的 九個浮點數的數值, 之後在視窗介面中,出現九個輸入框,將數值顯示在輸入框中,我可以輸入數值,確認後, 帶入快速範例對話框中,格式為 : `iq_ccm <val> <val> <val> <val> <val> <val> <val> <val> <val>`
5. 遵守"AGENTS.md"的規範
---

## 快速啟動指南

### 1. 環境建置
於 `philips_project` 資料夾內建立虛擬環境並安裝依賴：
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 啟動應用程式
```powershell
.venv\Scripts\python.exe -m philips_iq_tool.main
```
（若尚未以可編輯模式安裝，請先設定 `PYTHONPATH=src` 或執行 `pip install -e .`）

### 3. 執行自動化測試與風格檢查
```powershell
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\python.exe -m ruff check src tests
```

## 修改紀錄 (Changelog)
- **2026-12-10 (v0.1.1)**：新增 4 組解析度（`540×540`、`768×768`、`960×540`、`1080×1080`）；修正 `ImageViewerWidget` 影像偏左上問題並確保縮放/調整視窗時置中顯示；新增 `iq_ccm` 指令選項與 3×3 CCM 矩陣互動編輯器（選取 `iq_ccm` 自動查詢、解析 `IQ_CCM:` 9 個浮點數填入輸入框、確認後帶入快速範例列表）；同步更新 `PRD.md` 與 `DESIGN.md`。
- **2026-12-10 (v0.1.0)**：建立 PySide6 UVC Camera 檢視器與序列埠 IQ 指令除錯工具（含 16 條指令菜單與說明/範例面板、COM/Baud 設定、互動對話框、`iq_awb model 1` 防呆提示），更新 `PRD.md` 並新增 `DESIGN.md`、`AGENTS.md` 與完整自動化測試。


