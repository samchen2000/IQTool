# Google Flow Music 設定與操作完全教學（含提示詞格式與範本）

> **適用對象**：想使用 AI 生成高品質背景音樂（BGM）、短影音配樂、完整人聲歌曲或分軌音訊（Stems）的創作者與工程師  
> **底層引擎**：Google **Lyria** 音樂生成模型（支援 **48kHz 立體聲**錄音室等級輸出）  
> **官方平台**：可透過 **Google Flow Music**（搭配 Google 帳號登入）與 **Google Flow / Veo 3** 影音生態系協同製作  
> **圖片路徑說明**：本文件內嵌圖片存放於 `image/ai_interactive_image/AI_Video_Generator/`，採相對於本 Markdown 的路徑 `../../image/...`；後續轉換為 `ai_interactive/` 下的 HTML 教學頁時，將路徑前綴改為 `../image/...` 即可。

---

## 目錄

1. [什麼是 Google Flow Music？核心運作架構](#1-什麼是-google-flow-music核心運作架構)
2. [事前準備與基礎設定步驟](#2-事前準備與基礎設定步驟)
3. [三種輸入模式與操作流程詳解](#3-三種輸入模式與操作流程詳解)
4. [對話式 AI 製作人精修與分軌（Stems）匯出](#4-對話式-ai-製作人精修與分軌stems匯出)
5. [Lyria 黃金音樂提示詞格式說明](#5-lyria-黃金音樂提示詞格式說明)
6. [實戰建議提示詞範本（可直接複製使用）](#6-實戰建議提示詞範本可直接複製使用)
7. [搭配 Google Flow / Veo 3 製作短片配樂的實務建議與 FAQ](#7-搭配-google-flow--veo-3-製作短片配樂的實務建議與-faq)

---

## 1. 什麼是 Google Flow Music？核心運作架構

**Google Flow Music** 是 Google 基於 **Lyria** 音樂生成模型打造的互動式 AI 音樂製作工作台。與一般「抽獎式」單次生成音樂工具最大的不同在於：它內建**對話式製作人助理（Producer Assistant）**，您不僅能生成完整編曲，還能用自然語言針對某個段落、某種樂器或人聲進行局部修改，並支援**分軌（Stems）獨立匯出**。

![Google Flow Music 核心運作架構圖](../../image/ai_interactive_image/AI_Video_Generator/music_01_flow_architecture.jpg)

### 核心特色一覽

| 特色功能 | 技術說明 | 實際創作優勢 |
| :--- | :--- | :--- |
| **錄音室音質** | 輸出 `48kHz` 立體聲音訊 | 可直接放入 YouTube、Reels、商業簡報或教學影片中無需二次升頻。 |
| **結構化編曲規劃** | 先規劃前奏、主歌、副歌、橋段與尾奏 | 避免 AI 音樂流於單調無限迴圈，具備真實情緒起伏。 |
| **多模態輸入** | 支援文字、哼唱錄音 / 音訊檔、參考圖片 | 可以直接丟入 **Veo 3** 關鍵幀截圖，生成與畫面色調契合的配樂。 |
| **對話式局部修改** | 透過聊天室指定時間點或音軌微調 | 不滿意某段鼓聲或主唱性別時，**不必整首重新生成**。 |
| **獨立分軌匯出（Stems）** | 拆分為人聲、鼓組、貝斯、樂器軌 | 匯入 DaVinci Resolve / Premiere 後可自由壓低鼓聲以凸顯旁白。 |

---

## 2. 事前準備與基礎設定步驟

### 2.1 帳號與環境設定
1. **登入 Google 帳號**：開啟 Google Flow Music 網頁或行動版應用，使用您的 Google 帳號登入。
2. **確認訂閱與使用額度**：部分進階功能（如較長曲目生成、分軌匯出等）可能依 Google AI 訂閱方案（Plus / Pro / Ultra）提供不同配額。
3. **瀏覽器與音訊裝置建議**：
   - 建議使用最新版 **Google Chrome**（桌機版）。
   - 若要使用「哼唱轉歌曲（Sing-to-Song）」功能，請事先允許瀏覽器的**麥克風存取權限**，並建議配戴耳機以避免回音干擾收音。

### 2.2 製作前的 3 項關鍵參數確認
在開始輸入提示詞前，建議先確認本次音樂的用途設定：
1. **曲目類型**：是「**純背景音樂（Instrumental BGM）**」還是「**含人聲歌曲（Vocal Track）**」？
2. **目標速度（BPM）**：抒情 / 憂鬱約 `65 ~ 85 BPM`、輕鬆 vlog / Lo-Fi 約 `80 ~ 100 BPM`、科技介紹 / 輕快節奏約 `110 ~ 125 BPM`、熱血動感約 `125 ~ 140 BPM`。
3. **混音留白需求**：若音樂下方要疊加**旁白或對白**，務必在提示詞註明 `clean mix leaving room for dialogue`（預留人聲頻段空間）。

---

## 3. 三種輸入模式與操作流程詳解

Google Flow Music 提供三種彈性的創作起點，創作者可單獨使用或混合搭配：

### 模式一：文字對話輸入（Text Chat）
1. 在製作人對話框中輸入結構化的音樂提示詞（詳見第 5 節格式）。
2. 送出後，Lyria 會先規劃曲式結構（前奏、主歌、副歌、尾奏）並生成初版音軌。
3. 試聽後直接在同一個對話串下達微調指令。

### 模式二：哼唱與音訊參考（Sing-to-Song / Audio Reference）
1. 點擊介面中的 **Add（新增）** 或 **Record（錄音）** 按鈕。
2. 直接對著麥克風哼唱一段旋律、拍打節奏，或上傳既有的吉他/鋼琴 Riff 錄音檔。
3. 搭配簡短文字指定曲風（例如：「*以這段哼唱旋律為副歌，編成溫暖的木吉他民謠*」），系統會自動圍繞您的旋律建立完整伴奏。

### 模式三：圖像與分鏡參考（Multimodal / Image Input）
1. 將您的分鏡圖、攝影作品，或 **Google Flow（Veo 3）** 產出的影片關鍵幀截圖上傳至對話框。
2. 搭配文字補充速度與純演奏標籤（例如：「*請依這張雨夜城市街景的氛圍，生成一段 80 BPM 的純鋼琴與環境音配樂，instrumental*」）。
3. 系統會擷取影像的視覺情緒與光影冷暖，生成高度契合的配樂。

---

## 4. 對話式 AI 製作人精修與分軌（Stems）匯出

初版曲目生成後，您不需要從頭「抽卡」。直接把 Google Flow Music 當作您的專屬編曲製作人，透過**連續對話**進行精細調整，最後再決定要下載完整母帶或獨立分軌：

![AI 音樂製作人對話微調與分軌匯出流程圖](../../image/ai_interactive_image/AI_Video_Generator/music_03_editing_workflow.jpg)

### 4.1 常用對話微調指令範本（Follow-up Editing Prompts）

| 調整目標 | 對話微調範例（英文效果最精準） | 中文對照 |
| :--- | :--- | :--- |
| **更換主唱性別 / 樂器** | `Change the vocalist from female to male and swap the acoustic guitar for a smooth jazz saxophone.` | 將女聲改為男聲，並把木吉他換成柔順的爵士薩克斯風。 |
| **指定時間區間編曲** | `In the bridge from 1:15 to 1:45, strip back the drums and add a solo cello. Keep the rest of the track locked.` | 在 1:15～1:45 的橋段拿掉鼓組並加入大提琴獨奏，其餘保持不變。 |
| **強化低頻 / 節奏感** | `Make the bass punchier and slightly tighten the snare drum transient.` | 讓貝斯更有彈性，並把小鼓顆粒收得更俐落。 |
| **曲風翻轉（Genre Flip）** | `Flip this acoustic chorus into a high-energy synthwave breakdown, keeping the original melody.` | 保留原旋律，將副歌轉換為高能量的合成器浪潮曲風。 |
| **分離人聲或重寫歌詞** | `Isolate the vocal stem and rewrite verse two into a softer, reflective melody.` | 獨立取出人聲軌，並將第二段主歌改寫為更柔和內斂的旋律。 |

### 4.2 匯出與剪輯整合建議
* **完整母帶（Master Track）**：適合直接上傳社群短影音、或快速作為單一 BGM 使用。
* **獨立分軌（Stems：人聲 / 鼓組 / 貝斯 / 主旋律樂器）**：強烈建議匯入 **DaVinci Resolve、Premiere Pro 或 CapCut** 時使用分軌；當旁白出現時，可單獨將「主旋律樂器」或「鼓組」音量下修 `-4 ~ -6 dB`，人聲清晰度會大幅提升。

---

## 5. Lyria 黃金音樂提示詞格式說明

要讓 Lyria 精準產出您腦海中的聲音，避免隨機飄移或誤生不需要的人聲，建議遵循 **6 要素結構公式**：

![Lyria 黃金音樂提示詞 6 要素結構圖](../../image/ai_interactive_image/AI_Video_Generator/music_02_prompt_formula.jpg)

### 5.1 標準 6 要素公式

```text
[01 曲風與時代] + [02 情緒與氛圍] + [03 樂器配置] + [04 速度 BPM 與節奏] + [05 人聲設定 / 純演奏] + [06 結構與混音空間]
```

### 5.2 兩種常用寫法

#### A. 快速原型格式（Quick Format）
* 適合快速測試曲風與氛圍：
```text
[曲風/氛圍] track/song about [主題] with [主要樂器] and [人聲類型或 instrumental].
```

#### B. 進階精準格式（Structured Format）
* 適合正式短片、廣告配樂與產品展示：
```text
[時代與曲風融合]. [情緒與氛圍描述]. Tempo around [X] BPM with [節奏特色].
Instrumentation includes [具體樂器與質感].
Vocals are [人聲特質，純配樂請填 Instrumental only, no vocals].
Production/Mix: [空間殘響、頻段留白、前奏至尾奏的能量起伏].
```

### 5.3 撰寫提示詞的 4 個黃金守則（Dos & Don'ts）
1. **✅ 純背景音樂必加 `[instrumental]` 或 `no vocals`**：避免 AI 自動加入不需要的吟唱或歌詞。
2. **✅ 使用具體數字指定 BPM**：例如 `82 BPM`、`120 BPM`，比只寫「慢」或「快」準確許多。
3. **✅ 描述「聲音物理質感」**：善用 `warm analog warmth`（溫暖類比感）、`spacious reverb`（寬廣空間殘響）、`crisp highs`（清脆高頻）、`mellow bassline`（柔和貝斯線）。
4. **❌ 避免直接點名特定歌手或作曲家**：不要寫 `in the style of Hans Zimmer`，改為描述其**編曲元素**（例如 `staccato string ostinatos, warm French horns, and deep sub-bass pulses`），生成品質更穩定也更合規。

---

## 6. 實戰建議提示詞範本（可直接複製使用）

以下整理 6 組針對本網站與日常影片創作的高實用性範本，涵蓋 **短劇配樂、科技光學介紹、Lo-Fi 教學與完整歌曲**：

### 範本 1：寫實情感短劇配樂（適配《無聲的肩膀》15 秒短影音）
> 對應專案內 [`15秒短影片腳本.md`](15秒短影片腳本.md)：前段低沉憂鬱鋼琴單音，後段加入穩定低沉節拍與共鳴。

```text
Cinematic emotional ambient background track, starting with sparse, melancholic solo acoustic piano notes in a dimly lit intimate space, gradually introducing a steady, deep minimalist heartbeat-like kick pulse and subtle warm cello pad around the midpoint. Heavy, realistic, resilient mood. Slow tempo at 72 BPM. Clean modern mix leaving generous mid-range space for a Chinese voiceover, soft natural fade-out, instrumental only, no vocals.
```

### 範本 2：科技與光學產品展示（適合鏡頭模組 / ISP 測試展示）
```text
Uplifting corporate tech-electronic background music, clean muted electric guitar plucks layered with optimistic marimba, delicate shimmering synthesizer arpeggios, and tight modern electronic percussion. Bright, innovative, precise, and forward-moving atmosphere. Mid-tempo at 115 BPM. Crystal-clear studio production, balanced low end leaving room for technical narration, instrumental only.
```

### 範本 3：電影級史詩與大片過場（搭配 Veo 3 空拍/建築運鏡）
```text
Cinematic orchestral hybrid trailer score, sweeping lush strings, warm French horns, subtle pulsing low analog synth drones, and deep cinematic taiko hits building gently over time. Awe-inspiring, spacious, and heroic mood. Slow-building tempo at 80 BPM with wide concert hall reverb, clean dynamic build, instrumental only.
```

### 範本 4：Lo-Fi 放鬆工作與程式/教學背景音樂
```text
Chill Lo-Fi hip hop background beat, warm Rhodes electric piano seventh chords, mellow upright bassline, soft vinyl crackle texture, and brushed jazz snare groove. Relaxing, nostalgic, and cozy late-night darkroom coding vibe. Steady 82 BPM, smooth loop-friendly arrangement, no sudden loudness spikes, instrumental only.
```

### 範本 5：賽博龐克 / 科幻工業風（搭配 SAM-01 機器人模型展示）
```text
Retro-futuristic synthwave electronic background track, pulsing 1980s analog bassline, dark metallic percussion hits, shimmering glass synthesizer pads, and crisp gated-reverb snare. Moody, mechanical, nocturnal cyberpunk industrial energy. Driving tempo at 122 BPM, high-gloss polished mix, instrumental only.
```

### 範本 6：完整人聲歌曲（含曲式結構與歌詞情緒）
```text
A warm indie pop-rock song about finishing a late-night engineering project and walking home under the city rain. Nostalgic yet hopeful mood. Mid-tempo around 96 BPM with steady acoustic drums, clean electric guitar arpeggios, and warm bass. Clear, expressive male vocals with subtle vocal harmonies in the chorus. Structure: quiet piano intro, intimate first verse, uplifting anthemic chorus, gentle guitar bridge, warm fading outro.
```

---

## 7. 搭配 Google Flow / Veo 3 製作短片配樂的實務建議與 FAQ

### 推薦影音整合工作流
1. **先定分鏡秒數**：確認影片總長與情緒轉折點（如 `0–5s` 鋪陳、`5–10s` 堆疊、`10–15s` 釋放）。
2. **用關鍵幀生音樂**：把 **Google Flow (Veo 3)** 最具代表性的 1 張關鍵幀截圖丟進 **Google Flow Music**，搭配第 6 節範本生成對應情緒與 BPM 的純音樂（`instrumental`）。
3. **精修並匯出分軌**：在對話中調整樂器比例與高潮時間點，下載分軌或母帶音訊。
4. **進剪輯軟體對拍**：將 Veo 3 影片（保留環境音效如雨聲、鍵盤聲）與 Flow Music 配樂（獨立調整音量與淡入淡出）於 DaVinci Resolve / Premiere / CapCut 完成最終混音。

### 常見問題（FAQ）

**Q1：為什麼提示詞沒寫唱歌，AI 還是自己生出人聲？**  
A：請務必在提示詞結尾明確加上 `instrumental only, no vocals`，且避免使用 `song`（容易被理解為有歌詞的歌曲），改用 `background track`、`score` 或 `instrumental piece`。

**Q2：用中文寫提示詞還是英文寫效果比較好？**  
A：Google Flow Music 支援中文對話；但若涉及精準的曲風融合（如 `Lo-Fi Rhodes`、`staccato strings`）、混音空間術語（`spacious reverb`、`clean mid-range`）與段落指令，建議使用英文提示詞範本，或先用中文請 AI 翻譯成第 5 節的標準英文格式。

**Q3：配樂音量蓋過了旁白怎麼辦？**  
A：可在對話中要求 `reduce percussion and mid-range melody density`，或是匯出 **Stems（分軌）** 後在剪輯軟體單獨拉低主旋律與鼓組軌道，並加上 Sidechain / 閃避壓縮（Audio Ducking）。

**Q4：這份教學後續轉成網頁時，適合加入哪些互動功能？**  
A：建議將第 5 節的 **「6 要素提示詞公式」** 設計成可勾選組合的 **音樂提示詞產生器（含一鍵複製按鈕）**，並將第 6 節的 6 組範本製作成可分類切換的卡片區塊。

## 8. 可以請AI幫忙製作一個 提示詞的工具
![提示詞建構](../../image/ai_interactive_image/AI_Video_Generator/music_prompt_1.PNG)
![歌詞編輯](../../image/ai_interactive_image/AI_Video_Generator/music_prompt_2.PNG)