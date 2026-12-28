# README.md — QCS6490 (Qualcomm Linux / Yocto) IQ 自動化調校操作手冊

本手冊說明如何在主機端設定環境，並透過 `iq-cli` 指令對 QCS6490（Yocto 系統）進行影像參數修改、編譯、部署與自動畫質評估。

---

## 一、 前置準備與環境檢查

### 1. 主機端環境（Host PC）
* **Python 環境**：Python 3.9 以上，安裝必要套件：
  ```bash
  pip install click pyyaml lxml numpy opencv-python
  ```
* **Qualcomm 工具鏈**：確認電腦已安裝對應 QCS6490 BSP 版本的 **Chromatix 7**，並取得 `ParameterParser` 執行檔路徑。
* **ADB 連線**：確認已安裝 `adb` 並可正常連線至開發板。

### 2. QCS6490 目標板檢查（Yocto 系統）
連接 USB Type-C 線後，執行以下指令確認開發板狀態與 Tuning 檔案路徑：
```bash
# 1. 確認裝置連線
adb devices

# 2. 確認根目錄是否為可寫入狀態 (若為 Read-Only 需重新掛載)
adb shell "mount -o remount,rw /"

# 3. 確認現有 tuned.bin 檔案名稱與位置
adb shell "ls -l /usr/lib/camera/com.qti.tuned.*"

# 4. 確認 qmmf-server 服務正常運作
adb shell "systemctl status qmmf-server"
```

---

## 二、 初始化設定 (`config.yaml`)

在專案根目錄編輯 `config.yaml`，填入你的實際環境路徑：
```yaml
host:
  parameter_parser_bin: "/opt/qualcomm/Chromatix7/ParameterParser"
  chromatix_project_dir: "./chromatix_projects/imx577_qcs6490"
  output_bin_dir: "./build_out"

target:
  sensor_bin_name: "com.qti.tuned.imx577.bin"
  camera_lib_path: "/usr/lib/camera"
  service_name: "qmmf-server"
  capture_width: 1920
  capture_height: 1080
```

---

## 三、 標準操作步驟（SOP）

### 步驟 1：建立基準線（Baseline）
在修改任何參數前，先拍攝一組原始影像並記錄客觀指標作為基準：
```bash
python iq_cli.py eval --tag "baseline_lux500"
```
* **預期輸出**：系統會透過 `qtiqmmfsrc` 擷取影像至 `./captures/baseline_lux500/`，並輸出基準 `SNR` 與 `MTF50` 數值。

### 步驟 2：單步修改參數並部署生效
修改特定 ISP 模組（例如：調整 `ynr10_ope` 在 Gain `800-1600` 區段的降噪權重），並加上 `--apply` 自動執行編譯與重啟服務：
```bash
python iq_cli.py set \
  --module ynr10_ope \
  --gain 800-1600 \
  --param denoise_weight=0.75 \
  --apply
```
* **內部執行動作**：
  1. 自動備份原始 XML 至 `./backups/`。
  2. 修改 XML 數值並呼叫 `ParameterParser` 產生新 `.bin`。
  3. 停止 `qmmf-server`、推送新 `.bin` 至 `/usr/lib/camera/` 並重啟服務。

### 步驟 3：驗證新參數畫質表現
參數生效後，執行評估指令比對與 Baseline 的差異：
```bash
python iq_cli.py eval --tag "iter1_ynr_0.75" --compare-baseline
```
* **預期輸出**：終端機將顯示指標變化表（例如 `SNR: 28.4 dB -> 31.2 dB (+2.8 dB)`，`MTF50: 0.48 -> 0.45 (-6.2%)`）。

### 步驟 4：自動化網格搜尋（全自動迭代尋優）
若要讓工具自動在指定區間尋找最佳參數組合（例如尋找最佳降噪與銳利度平衡）：
```bash
python iq_cli.py optimize \
  --module ynr10_ope \
  --gain 800-1600 \
  --param denoise_weight \
  --range 0.50:0.90:0.05 \
  --target-snr 31.0 \
  --min-mtf 0.42
```
* **執行機制**：工具將自動依序測試 `0.50, 0.55, ..., 0.90`，每次自動編譯、推檔、拍圖評估；若某次測試導致 MTF 低於 `0.42`，系統會自動觸發 **Rollback** 還原至上一個最佳版本。

### 步驟 5：緊急還原（Manual Rollback）
若測試過程中畫面異常或服務無法啟動，隨時執行以下指令還原至初始備份：
```bash
python iq_cli.py rollback --to-baseline
```

---

## 四、 常見異常排除（Troubleshooting）

| 異常現象 | 可能原因 | 解決方式 |
| :--- | :--- | :--- |
| `adb push` 出現 `Read-only file system` | Yocto 根檔案系統預設唯讀 | 執行 `adb shell "mount -o remount,rw /"` 後重試 |
| 重啟 `qmmf-server` 後相機無法開啟 | `ParameterParser` 的 XSD 版本與板端韌體不符 | 執行 `adb shell "journalctl -u qmmf-server -n 50"` 檢查 `CamX` 報錯訊息，並確認 Chromatix 版本與 BSP 一致 |
| 每次拍圖的 SNR 數值跳動劇烈 | 燈箱環境不穩或 AE/AWB 仍在收斂 | 確認測試環境光源固定，並在 `config.yaml` 中增加拍圖前的跳過幀數（建議至少跳過 15~20 幀） |
