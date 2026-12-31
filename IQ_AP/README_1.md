# IQ Check & Tune AP (Python)
## 前言
### 目前從事影響處理的工作,一直想要自己設計一套簡易但功能齊全的測試與調整的工具,可以讓我快速調整參數,並可以提供更好的校正方向,自己有透過網路教學與AI 設計一些小工具,但是仍有很多項目無法實際用於心中想要的用途,所以想要全透過AI完成整套的工具,也想從中學習Python , html , CSS, markdown 還有軟硬體的搭配,透過整合學習.

## 目標計畫
1. 影像檢查項目
2. 影像調整項目
3. 參數微調項目
4. 數據導入ISP

## 工具架構

## 過程紀錄

## 問題產生原因與解決方式
### 提示詞修改項目(1)
在"IQ_AP" 資料夾中.
修改內容 :
1. 在選擇 "通用框(PSNR/SSIM/Lap)" 出現的四角框,改成放置在四角框中可以使用滑鼠移動四角框位置, 當滑鼠移動到可以拉伸四角的位置時,將手型滑鼠符號改成紅色,確定可以進行拉伸.
2. 在選擇 "MTF(SFR)斜邊框" 出現的四角框,改成放置在四角框中可以使用滑鼠移動四角框位置, 當滑鼠移動到可以拉伸四角的位置時,將手型滑鼠符號改成紅色,確定可以進行拉伸,增加計算MTF 關鍵數值(MTF50/MTF30/MTF20) LW/PH 的數值.
3. 在選擇 "ColorChecker24色卡" 出現的四角點對齊 , 當滑鼠移動到可以拉伸四角的位置時,將手型滑鼠符號改成紅色,確定可以進行拉伸.
4. 在選擇 "Uniformity 5區" 出現的"中心+四角五區",改成框中可以使用滑鼠移動框位置, 方框大小定為開啟影像圖片解析度圖片長寬的 1/6.
5. 每次完成功能變更後,修改過的操作內容如有改變請更新"USER_MANUAL.md" ,將此項目加入到 "AGENTS.md" 中"5. 開發流程與數值安全規範" 規範中.

### 提示詞修改項目(2)
1. 請將"USER_MENUAL.md"的文件在主視窗建立"說明(Help)"的下拉選單中
點擊後彈出獨立的說明視窗,增加一個關閉的按鍵，使用 HTML 語法, 修改更新後,會同步更新內容.

### 提示詞修改項目(3)
在"IQ_AP" 資料夾中.
修改內容 :
#### 1. 我要增加一個測試項目,計算 24color checker #19 #20 #21 #22 #23 #24 色塊中,R-SNR G-SNR B-SNR, Y-SNR 的數值
- 在"ROI 疊圖"中增加SNR選項, 選取後會出現四角框, 手動四角點對齊（含單一色塊獨立微調後）的 6 個取樣區
- 在影像品質量化測試中增加這個項目
- 並依照圖片顯示曲線圖 , 在每一次點擊"計算量化指標"會在更新數值與圖表.
#### 2. 請遵守"AGENTS.md"的規範.

### 提示詞修改項目(4)
在"IQ_AP" 資料夾中.
修改內容 :
#### 1. 我要增加一個測試項目,計算 24color checker #19 #20 #21 #22 #23 #24 色塊中,R-SNR G-SNR B-SNR, Y-SNR 的數值
- 在"ROI 疊圖"中增加SNR選項, 選取後會出現四角框, 手動四角點對齊（含單一色塊獨立微調後）的 6 個取樣區
- 在影像品質量化測試中增加這個項目
- 並依照圖片顯示曲線圖 , 在每一次點擊"計算量化指標"會在更新數值與圖表.
#### 2. 請遵守"AGENTS.md"的規範.

### 提示詞修改項目(4)
在"IQ_AP" 資料夾中.
修改內容 :
#### 1. 參數調整- 白平衡(White Balance)
- R 增益 G 增益 B 增益 最大設定值調整到 6
#### 2. 請遵守"AGENTS.md"的規範.
#### 3. 在 "處理管線(Pipeline)" 增加一個HSV (色相（Hue）、飽和度（Saturation）與明度（Value)影像功能調整項目. 
- 這三個項目 調整範圍(0~255), 初始值設定為 128 
#### 4. 我要增加一個測試項目,計算 影像中 Distortion (畸變率) 的數值
- 在"ROI 疊圖"中增加Distortion(%)選項, 選取後會出現四角框, 拉伸任一角可以自由拉伸,但比例不要改變.
- 在影像品質量化測試中增加這個項目
- 可以選擇圖片
    1. 棋盤格（Checkerboard）
    2. 圓點陣列（Dot Grid）
    3.  網格線（Grid / TV Distortion Chart）
- 輸出計算數據 
    1. Maximum Optical Distortion (as a %)
    2. Minimum Optical Distortion (as a %)
    3. SMIA TV Distortion (as a %)
- 並依照圖片顯示變形比例圖表 , 在每一次點擊"計算量化指標"會再重新計算更新數值與圖表.

### 提示詞修改項目(5)
在"IQ_AP" 資料夾中.
修改內容 :
#### 1. 增加連接 UVC camera, 視窗軟體可以選擇電腦中使用的camera, 並將camera 畫面顯示在視窗中.
1. 影像可以透過 "處理管線(Pipeline)" 內部功能進行即時調整.
2. 影像可以透過"影像品質量化分析(IQ Metrics)" 進行"計算量化指標"
3. UVC Camera 解析度設定選項"2592x1944, 1920x1080(Default), 1280x720"
4. 增加 可以擷取圖片,存成圖片檔,格式"bmp, jpg, tiff, tif, jpeg, png"
#### 2. 參數調整- 白平衡(White Balance)
- R 增益 G 增益 B 增益 最大設定值調整到 8
#### 3. 在"影像品質量化分析(IQ Metrics)" 中的"ColorChecker"
- $\Delta E_{76}$ 修改為 $\Delta C_{ab}$ 的計算 
#### 4. 在"ROI 疊圖"中"SNR(ColorCheck #19~#24)" 
- 取消任意變性,改可拖曳拉伸.
#### 5. 請遵守"AGENTS.md"的規範.

### 提示詞修改項目(6)
在"IQ_AP" 資料夾中.
1. 出現錯誤視窗訊息:
"
即時管線運算錯誤：Unable to allocate 13.3 MiB for an array with shape (1080, 1080, 3) and data type float32
Traceback (most recent call last):
  File "D:\IQ app\python\IQTool\IQ_AP\src\iq_ap\app\worker.py", line 43, in run
    result = self.fn(*self.args, **self.kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\IQ app\python\IQTool\IQ_AP\src\iq_ap\app\controller.py", line 147, in _work
    out = self.pipeline.run(frame, cfg_snapshot, use_cache=False)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\IQ app\python\IQTool\IQ_AP\src\iq_ap\core\pipeline.py", line 155, in run
    current = ensure_transfer(current, desired_transfer)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\IQ app\python\IQTool\IQ_AP\src\iq_ap\core\color_space.py", line 60, in ensure_transfer
    converted = srgb_to_linear(image.data)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^
numpy.core._exceptions._ArrayMemoryError: Unable to allocate 13.3 MiB for an array with shape (1080, 1080, 3) and data type float32
"
請幫我確認是否可以修改
2. 請遵守"AGENTS.md"的規範.

### 提示詞修改項目(7)
在"IQ_AP" 資料夾中.
修改內容 :
1. 在選擇 "MTF(SFR)斜邊框" 出現的四角框,增加可以設定數量的選項(1~10), 初始設置為 1
  - 每一個四角框可以使用滑鼠移動四角框位置, 當滑鼠移動到可以拉伸四角的位置時,將手型滑鼠符號改成紅色,確定可以進行拉伸.
  - 四角框上顯示編號.
  - 點擊"計算量化指標"依照設定的數量,顯示四角框編號與數值.
  - 使用同一個 MTF(SFR)曲線圖表,依照框選的數量,顯示在曲線圖上,並用不同顏色的曲線區分,下方增加可以勾選顯示的複選按鈕.
2. 請遵守"AGENTS.md"的規範.

## Release note



## 總結