# IQ_AP 編譯流程說明（Windows + VS Code）

> 適用版本：IQ_AP v0.7 ｜ 目標平台：Windows 10/11 x64 ｜ 產出：`dist\IQ_AP.exe`（單一執行檔）

---

## 目錄
1. [環境需求](#1-環境需求)
2. [解壓縮與開啟專案](#2-解壓縮與開啟專案)
3. [專案結構速覽](#3-專案結構速覽)
4. [建立虛擬環境與安裝套件](#4-建立虛擬環境與安裝套件)
5. [在 VS Code 執行與除錯](#5-在-vs-code-執行與除錯)
6. [程式碼檢查與單元測試](#6-程式碼檢查與單元測試)
7. [打包 IQ_AP.exe](#7-打包-iq_apexe)
8. [VS Code 任務一覽](#8-vs-code-任務一覽)
9. [常見問題排除](#9-常見問題排除)
10. [附錄：純命令列流程](#10-附錄純命令列流程)

---

## 1. 環境需求

| 項目 | 版本 / 說明 |
| --- | --- |
| 作業系統 | Windows 10 / 11（64 位元） |
| Python | **3.11.x（64 位元）**，建議從 [python.org](https://www.python.org/downloads/windows/) 安裝，勾選「Add python.exe to PATH」與「py launcher」 |
| VS Code | 最新版 |
| VS Code 擴充套件 | Python (`ms-python.python`)、Python Debugger (`ms-python.debugpy`)、Pylance、Ruff (`charliermarsh.ruff`) — 開啟專案時 VS Code 會自動提示安裝 |
| 磁碟空間 | 約 2 GB（虛擬環境 + 打包暫存） |

> [!NOTE]
> 專案在 Python 3.11 + `requirements.txt` 固定版本下驗證過可成功打包。Python 3.12 也可執行，但若改用不同版本，請自行驗證測試與打包結果。

確認 Python 安裝：
```powershell
py -3.11 --version
```

---

## 2. 解壓縮與開啟專案

1. 從 Google Drive「IQ_AP」資料夾下載 `IQ_AP_source.zip`。
2. 解壓縮到**不含中文與空白的路徑**，例如 `D:\Projects\IQ_AP`。
3. 開啟 VS Code →「File → Open Folder…」→ 選擇 `IQ_AP` 資料夾。
4. 若右下角跳出「安裝建議的擴充功能」，點選 **Install All**。
5. 若詢問「是否信任此資料夾作者」，選擇 **Yes, I trust the authors**。

---

## 3. 專案結構速覽

```text
IQ_AP/
├── .vscode/                 # VS Code 設定（settings / launch / tasks / extensions）
├── build/
│   ├── iq_ap.spec           # PyInstaller 打包設定（--onefile --windowed, upx=False）
│   └── build_windows.bat    # 一鍵打包批次檔（不使用 VS Code 時）
├── resources/               # 色卡參考值等資源，打包時會一併嵌入
├── src/iq_ap/               # 主程式（main.py 為進入點）
│   ├── core/  io/  native/  # 純運算層（不可 import PySide6）
│   └── app/   ui/  utils/   # GUI 與控制層
├── tests/                   # 單元 / 整合 / GUI 煙霧測試
├── pyproject.toml           # 套件定義、pytest 與 ruff 設定
├── requirements.txt         # 固定版本相依清單（建議使用）
└── *.md                     # PRD / DESIGN / AGENTS / README / USER_MANUAL / BUILD_GUIDE
```

---

## 4. 建立虛擬環境與安裝套件

### 方法 A：使用 VS Code 任務（推薦）
按 `Ctrl+Shift+P` → 輸入 **Tasks: Run Task**，依序執行：

1. **`IQ_AP: 1. 建立虛擬環境 (.venv)`**
2. **`IQ_AP: 2. 安裝相依套件`**（會安裝 `requirements.txt` 並以 editable 模式安裝 `iq_ap`）

### 方法 B：在 VS Code 終端機手動執行
`Ctrl+`` ` 開啟終端機（PowerShell）：
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e . --no-deps
```

### 選擇直譯器
`Ctrl+Shift+P` → **Python: Select Interpreter** → 選擇 `.\.venv\Scripts\python.exe`。
（`.vscode/settings.json` 已預設此路徑，通常會自動套用。）

> [!TIP]
> PowerShell 若出現「已停用指令碼執行」，請先執行：
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

---

## 5. 在 VS Code 執行與除錯

1. 切換到左側「Run and Debug」（`Ctrl+Shift+D`）。
2. 上方下拉選單選擇 **`IQ_AP: 執行 GUI`**。
3. 按 **F5** 啟動，IQ_AP 主視窗會出現；可在程式碼中設定中斷點逐步除錯。

等效命令列：
```powershell
.\.venv\Scripts\python.exe -m iq_ap.main
```

---

## 6. 程式碼檢查與單元測試

| 動作 | VS Code 任務 | 命令列 |
| --- | --- | --- |
| Lint + 格式檢查 | `IQ_AP: 3. 程式碼檢查 (ruff)` | `python -m ruff check src tests` / `python -m ruff format --check src tests` |
| 執行全部測試 | `IQ_AP: 4. 執行測試 (pytest)` | `python -m pytest -v` |
| 測試除錯 | F5 選 `IQ_AP: 執行全部測試 (pytest)` | — |

也可以使用左側「Testing」(燒杯圖示) 面板逐一執行或除錯單一測試。

預期結果：**34 passed**。GUI 煙霧測試會自動使用 `offscreen` 模式，不會跳出視窗。

> [!IMPORTANT]
> 依 `AGENTS.md` 規範，提交修改前應確認 ruff 與 pytest 全數通過，並在 `README.md` 修改紀錄新增一筆。

---

## 7. 打包 IQ_AP.exe

### 方法 A：VS Code 建置快捷鍵（推薦）
按 **`Ctrl+Shift+B`**（預設建置任務 = `IQ_AP: 5. 打包 IQ_AP.exe (PyInstaller)`）。

### 方法 B：命令列
```powershell
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm build\iq_ap.spec
```

### 方法 C：批次檔（不開 VS Code）
雙擊 `build\build_windows.bat`（會自動建立 `.venv` 並安裝套件後打包）。

### 產出
| 路徑 | 說明 |
| --- | --- |
| `dist\IQ_AP.exe` | 最終單一執行檔（約 130~140 MB） |
| `build\iq_ap\` | PyInstaller 暫存資料夾，可刪除 |

打包時間約 2~5 分鐘。完成後可執行任務 **`IQ_AP: 執行打包後的 IQ_AP.exe`** 或直接雙擊驗證。

### 打包設定重點（`build/iq_ap.spec`）
- `console=False`：視窗程式，不顯示命令列黑窗。
- `datas`：將 `resources/` 嵌入 exe，執行時由 `utils/paths.py` 透過 `sys._MEIPASS` 讀取。
- `excludes`：排除 QtWebEngine、QtQuick 等未使用模組以縮小體積。
- `upx=False`：不使用 UPX 壓縮（避免防毒誤判與相容性問題）。
- 若新增動態載入的模組，請加到 `hiddenimports`；新增資源資料夾請加到 `datas`。

> [!TIP]
> 想排查 exe 啟動錯誤時，可暫時把 spec 中 `console=False` 改為 `True` 重新打包，即可在命令列看到錯誤訊息。

---

## 8. VS Code 任務一覽

| 任務名稱 | 用途 | 快捷 |
| --- | --- | --- |
| `IQ_AP: 1. 建立虛擬環境 (.venv)` | 以 Python 3.11 建立 `.venv` | — |
| `IQ_AP: 2. 安裝相依套件` | 安裝 `requirements.txt` + editable 安裝專案 | — |
| `IQ_AP: 3. 程式碼檢查 (ruff)` | Lint 與格式檢查 | — |
| `IQ_AP: 4. 執行測試 (pytest)` | 執行 34 項測試 | — |
| `IQ_AP: 5. 打包 IQ_AP.exe (PyInstaller)` | 產生 `dist\IQ_AP.exe` | `Ctrl+Shift+B` |
| `IQ_AP: 執行打包後的 IQ_AP.exe` | 啟動打包結果 | — |

| 除錯設定（F5） | 用途 |
| --- | --- |
| `IQ_AP: 執行 GUI` | 以原始碼啟動並除錯 GUI |
| `IQ_AP: 執行全部測試 (pytest)` | 以除錯模式執行測試 |

---

## 9. 常見問題排除

| 症狀 | 原因 / 解法 |
| --- | --- |
| `py` 不是內部或外部命令 | 未安裝 py launcher；改用 `python -m venv .venv`，並確認 `python --version` 為 3.11 |
| `ModuleNotFoundError: iq_ap` | 未執行 `pip install -e . --no-deps`，或 VS Code 未選到 `.venv` 直譯器 |
| `ModuleNotFoundError: tests` | 請在專案根目錄執行 pytest（`pyproject.toml` 已設定 `pythonpath=["."]`） |
| PowerShell 無法執行 `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| 執行 GUI 出現 `qt.qpa.plugin: Could not load the Qt platform plugin "windows"` | 重新安裝 PySide6：`pip install --force-reinstall PySide6==6.8.3`；確認路徑不含中文 |
| 打包時 `PermissionError` / 無法覆寫 `dist\IQ_AP.exe` | 先關閉正在執行的 IQ_AP.exe，或暫停防毒即時掃描後重試 |
| exe 雙擊後無反應 | 將 spec 改 `console=True` 重新打包查看錯誤；確認 `resources/` 存在 |
| Windows SmartScreen 阻擋 | 點「其他資訊 → 仍要執行」；正式發佈可考慮程式碼簽章 |
| 防毒軟體誤判 | PyInstaller 單檔常見情形；可將 `dist\` 加入排除清單或改用 `--onedir` |
| 想改用較新版套件 | 可改用 `pip install -e ".[dev]"`（依 `pyproject.toml` 的下限版本安裝最新版），但需重新跑測試與打包驗證 |

---

## 10. 附錄：純命令列流程

```powershell
# 1) 進入專案
cd D:\Projects\IQ_AP

# 2) 建立並啟用虛擬環境
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3) 安裝套件
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e . --no-deps

# 4) 檢查與測試
python -m ruff check src tests
python -m pytest -v

# 5) 從原始碼執行
python -m iq_ap.main

# 6) 打包單一執行檔
python -m PyInstaller --clean --noconfirm build\iq_ap.spec

# 7) 執行結果
.\dist\IQ_AP.exe
```
## 以模組方式執行（.\.venv\Scripts\python.exe -m iq_ap.main）
## 直接執行檔案（.\.venv\Scripts\python.exe src\iq_ap\main.py）
## 執行環境提醒
`settings.json` 與 `launch.json` 均已設定使用 `IQ_AP\.venv\Scripts\python.exe`。
## 若您在終端機手動執行，請先切換到 `d:\IQ app\python\IQTool\IQ_AP` 目錄並使用該目錄的 .venv Python 執行（勿使用系統全域 Python，因為全域環境未安裝 PySide6 等相依套件）：
