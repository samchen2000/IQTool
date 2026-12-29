"""Tab 4：三種輸入模式與參考素材備忘。"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk
from typing import Callable


class InputModesTab(ttk.Frame):
    """記錄文字對話 / 哼唱音訊參考 / Veo 3 圖片參考模式與本機路徑備忘。"""

    def __init__(self, parent, on_change: Callable[[], None]) -> None:
        super().__init__(parent, style="Panel.TFrame")
        self.on_change = on_change
        self._suppress = False

        self.mode_var = tk.StringVar(value="text")
        self.audio_path_var = tk.StringVar(value="")
        self.image_path_var = tk.StringVar(value="")
        self.note_var = tk.StringVar(value="")

        self._build_ui()

    def _build_ui(self) -> None:
        body = ttk.Frame(self, style="Panel.TFrame", padding=12)
        body.pack(fill="both", expand=True)

        m_box = ttk.Labelframe(body, text="選擇 Google Flow Music 創作起點模式", style="Card.TLabelframe")
        m_box.pack(fill="x", pady=(0, 10))
        ttk.Radiobutton(
            m_box, text="模式一：文字對話輸入（Text Chat）", value="text", variable=self.mode_var, command=self._emit
        ).pack(anchor="w", pady=2)
        ttk.Radiobutton(
            m_box, text="模式二：哼唱與音訊參考（Sing-to-Song / Audio Reference）", value="audio", variable=self.mode_var, command=self._emit
        ).pack(anchor="w", pady=2)
        ttk.Radiobutton(
            m_box, text="模式三：圖像與分鏡參考（Multimodal / Veo 3 關鍵幀）", value="image", variable=self.mode_var, command=self._emit
        ).pack(anchor="w", pady=2)

        r_box = ttk.Labelframe(body, text="參考素材路徑與情緒備註（自動帶入提示詞）", style="Card.TLabelframe")
        r_box.pack(fill="x", pady=(0, 10))
        r_box.columnconfigure(1, weight=1)

        ttk.Label(r_box, text="參考音訊檔:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(r_box, textvariable=self.audio_path_var).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(r_box, text="瀏覽…", style="Small.TButton", command=self._pick_audio).grid(row=0, column=2, padx=(6, 0), pady=4)

        ttk.Label(r_box, text="參考圖片/關鍵幀:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(r_box, textvariable=self.image_path_var).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Button(r_box, text="瀏覽…", style="Small.TButton", command=self._pick_image).grid(row=1, column=2, padx=(6, 0), pady=4)

        ttk.Label(r_box, text="素材情緒描述:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(r_box, textvariable=self.note_var).grid(row=2, column=1, columnspan=2, sticky="ew", pady=4)
        self.note_var.trace_add("write", lambda *_: self._emit())

        tip_box = ttk.Labelframe(body, text="實務混音與 Stems 分軌建議", style="Card.TLabelframe")
        tip_box.pack(fill="x")
        tips = (
            "1. 本工具為本機提示詞與歌詞工作台，不會自動登入您的 Google 帳號。\n"
            "2. 若使用音訊或圖片參考模式，請在 Google Flow Music 網頁內手動上傳檔案，再貼上本工具產生的提示詞。\n"
            "3. 匯入 DaVinci Resolve / Premiere Pro / CapCut 搭配旁白時，強烈建議下載獨立分軌（Stems），\n"
            "   於旁白出現時將「主旋律樂器」或「鼓組」下修 -4 ~ -6 dB，人聲清晰度會大幅提升。"
        )
        ttk.Label(tip_box, text=tips, style="Panel.TLabel", justify="left").pack(anchor="w")

    def _pick_audio(self) -> None:
        path = filedialog.askopenfilename(
            title="選擇參考音訊檔",
            filetypes=[("音訊檔案", "*.wav *.mp3 *.m4a *.flac *.ogg"), ("所有檔案", "*.*")],
        )
        if path:
            self.audio_path_var.set(path)
            self.mode_var.set("audio")
            self._emit()

    def _pick_image(self) -> None:
        path = filedialog.askopenfilename(
            title="選擇參考圖片或 Veo 3 關鍵幀",
            filetypes=[("圖片檔案", "*.png *.jpg *.jpeg *.webp"), ("所有檔案", "*.*")],
        )
        if path:
            self.image_path_var.set(path)
            self.mode_var.set("image")
            self._emit()

    def _emit(self) -> None:
        if not self._suppress:
            self.on_change()

    def set_values(self, mode: str, audio_path: str, image_path: str, note: str) -> None:
        self._suppress = True
        try:
            self.mode_var.set(mode or "text")
            self.audio_path_var.set(audio_path)
            self.image_path_var.set(image_path)
            self.note_var.set(note)
        finally:
            self._suppress = False

    def get_values(self) -> tuple[str, str, str, str]:
        return (
            self.mode_var.get(),
            self.audio_path_var.get().strip(),
            self.image_path_var.get().strip(),
            self.note_var.get().strip(),
        )
