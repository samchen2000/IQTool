"""右側即時預覽、Dos & Don'ts 檢核、複製與匯出動作面板。"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from prompt_engine import ValidationItem
from theme import COLORS, FONTS


class PreviewPanel(ttk.Frame):
    """顯示可手動編輯的最終提示詞、即時檢核結果、歌詞預覽與快捷按鈕。"""

    def __init__(
        self,
        parent,
        on_manual_edit: Callable[[], None],
        on_rebuild: Callable[[], None],
        on_autofix: Callable[[], None],
        on_copy_prompt: Callable[[], None],
        on_copy_lyrics: Callable[[], None],
        on_copy_all: Callable[[], None],
        on_export: Callable[[], None],
    ) -> None:
        super().__init__(parent, style="Panel.TFrame", padding=(10, 10, 10, 10))
        self.on_manual_edit = on_manual_edit
        self._suppress_text = False

        self.lock_var = tk.BooleanVar(value=False)
        self.include_tags_var = tk.BooleanVar(value=True)
        self.include_notes_var = tk.BooleanVar(value=True)

        # 提示詞預覽
        p_box = ttk.Labelframe(self, text="提示詞即時預覽（可直接手動微調）", style="Card.TLabelframe")
        p_box.pack(fill="both", expand=True, pady=(0, 8))

        self.prompt_text = tk.Text(
            p_box,
            height=9,
            wrap="word",
            undo=True,
            bg=COLORS["BG_INPUT"],
            fg=COLORS["TEXT_PRIMARY"],
            insertbackground=COLORS["TEXT_PRIMARY"],
            selectbackground=COLORS["BORDER_STRONG"],
            highlightthickness=1,
            highlightbackground=COLORS["BORDER_SUBTLE"],
            highlightcolor=COLORS["BORDER_STRONG"],
            bd=0,
            padx=10,
            pady=8,
            font=FONTS["MONO"],
        )
        self.prompt_text.pack(fill="both", expand=True, pady=(0, 6))
        self.prompt_text.bind("<KeyRelease>", self._handle_key_edit)

        p_ctrl = ttk.Frame(p_box, style="Panel.TFrame")
        p_ctrl.pack(fill="x")
        ttk.Checkbutton(p_ctrl, text="鎖定手動編輯（不自動覆蓋）", variable=self.lock_var).pack(side="left")
        ttk.Button(p_ctrl, text="依表單重建", style="Small.TButton", command=on_rebuild).pack(side="right")

        # 黃金守則檢核
        v_box = ttk.Labelframe(self, text="Lyria 黃金守則檢核（Dos & Don'ts）", style="Card.TLabelframe")
        v_box.pack(fill="x", pady=(0, 8))
        self.val_frame = ttk.Frame(v_box, style="Panel.TFrame")
        self.val_frame.pack(fill="x", pady=(0, 4))
        self.autofix_btn = ttk.Button(v_box, text="一鍵修正提醒項目", style="Small.TButton", command=on_autofix)
        self.autofix_btn.pack(anchor="e")

        # 歌詞預覽
        l_box = ttk.Labelframe(self, text="歌詞預覽", style="Card.TLabelframe")
        l_box.pack(fill="both", expand=True, pady=(0, 8))

        l_opt = ttk.Frame(l_box, style="Panel.TFrame")
        l_opt.pack(fill="x", pady=(0, 4))
        ttk.Checkbutton(l_opt, text="保留段落標籤", variable=self.include_tags_var, command=on_rebuild).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(l_opt, text="保留編曲備註", variable=self.include_notes_var, command=on_rebuild).pack(side="left")

        self.lyrics_preview = tk.Text(
            l_box,
            height=8,
            wrap="word",
            bg=COLORS["BG_INPUT"],
            fg=COLORS["TEXT_SECONDARY"],
            highlightthickness=1,
            highlightbackground=COLORS["BORDER_SUBTLE"],
            bd=0,
            padx=10,
            pady=6,
            font=FONTS["BODY"],
            state="disabled",
        )
        self.lyrics_preview.pack(fill="both", expand=True)

        # 快速動作列
        a_box = ttk.Frame(self, style="Panel.TFrame")
        a_box.pack(fill="x")
        a_box.columnconfigure(0, weight=1)
        a_box.columnconfigure(1, weight=1)

        ttk.Button(a_box, text="複製提示詞", style="Primary.TButton", command=on_copy_prompt).grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))
        ttk.Button(a_box, text="複製歌詞", command=on_copy_lyrics).grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))
        ttk.Button(a_box, text="複製完整創作包", command=on_copy_all).grid(row=1, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(a_box, text="匯出 .md / .txt…", command=on_export).grid(row=1, column=1, sticky="ew", padx=(4, 0))

    def _handle_key_edit(self, _event=None) -> None:
        if self._suppress_text:
            return
        if not self.lock_var.get():
            self.lock_var.set(True)
        self.on_manual_edit()

    def set_prompt_text(self, text: str) -> None:
        self._suppress_text = True
        try:
            self.prompt_text.delete("1.0", tk.END)
            self.prompt_text.insert("1.0", text)
        finally:
            self._suppress_text = False

    def get_prompt_text(self) -> str:
        return self.prompt_text.get("1.0", "end-1c").strip()

    def set_lyrics_preview(self, text: str) -> None:
        self.lyrics_preview.configure(state="normal")
        self.lyrics_preview.delete("1.0", tk.END)
        self.lyrics_preview.insert("1.0", text or "（尚未編輯歌詞段落，可至「歌詞編輯」分頁新增或從 Lyrics/ 載入）")
        self.lyrics_preview.configure(state="disabled")

    def render_validation(self, items: list[ValidationItem]) -> None:
        for child in self.val_frame.winfo_children():
            child.destroy()
        has_warn = False
        for item in items:
            if item.level == "ok":
                color = COLORS["STATUS_OK"]
                prefix = "● OK  "
            else:
                color = COLORS["STATUS_WARN"]
                prefix = "▲ 提醒 "
                has_warn = True
            lbl = tk.Label(
                self.val_frame,
                text=f"{prefix}{item.message}",
                bg=COLORS["BG_PANEL"],
                fg=color,
                anchor="w",
                justify="left",
                wraplength=390,
                font=FONTS["SMALL"],
            )
            lbl.pack(fill="x", pady=1)
        self.autofix_btn.configure(state="normal" if has_warn else "disabled")
