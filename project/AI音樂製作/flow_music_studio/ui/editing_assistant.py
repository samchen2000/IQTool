"""Tab 3：對話式 AI 製作人精修指令產生器（含 Remix/ 資料庫管理）。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

import prompt_engine
import storage
from theme import COLORS, FONTS


class EditingAssistantTab(ttk.Frame):
    """組合 Google Flow Music 連續對話精修指令並支援 Remix/ 資料庫讀寫。"""

    PRESET_TYPES = [
        ("更換主唱性別 / 樂器", "swap"),
        ("指定時間區間編曲", "time_range"),
        ("強化低頻 / 節奏顆粒", "mix_punch"),
        ("曲風翻轉保留旋律", "genre_flip"),
        ("分離人聲 / 重寫段落", "stem_rewrite"),
    ]

    def __init__(
        self,
        parent,
        on_copy_text: Callable[[str, str], None],
        on_status: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, style="Panel.TFrame")
        self.on_copy_text = on_copy_text
        self.on_status = on_status

        self.remix_db_var = tk.StringVar(value="")
        self._remix_paths = {}
        self.preset_type_var = tk.StringVar(value="swap")

        self.from_vocal_var = tk.StringVar(value="女聲 (female)")
        self.to_vocal_var = tk.StringVar(value="男聲 (male)")
        self.from_inst_var = tk.StringVar(value="木吉他 (acoustic guitar)")
        self.to_inst_var = tk.StringVar(value="柔順爵士薩克斯風 (smooth jazz saxophone)")
        self.start_time_var = tk.StringVar(value="1:15")
        self.end_time_var = tk.StringVar(value="1:45")
        self.section_var = tk.StringVar(value="橋段 (bridge)")
        self.target_genre_var = tk.StringVar(value="高能量合成器浪潮 (high-energy synthwave breakdown)")
        self.custom_note_var = tk.StringVar(value="其餘段落保持不變 (Keep the rest of the track locked.)")
        self.zh_preview_var = tk.StringVar(value="")

        self._build_ui()
        self.refresh_remix_db()
        self._update_output()

    def _build_ui(self) -> None:
        top_bar = ttk.Frame(self, style="Panel.TFrame", padding=(10, 8, 10, 6))
        top_bar.pack(fill="x")
        ttk.Label(top_bar, text="Remix 資料庫:", style="Panel.TLabel").pack(side="left")
        self.db_combo = ttk.Combobox(top_bar, textvariable=self.remix_db_var, state="readonly", width=26)
        self.db_combo.pack(side="left", padx=(6, 4))
        ttk.Button(top_bar, text="載入", style="Small.TButton", command=self._load_selected_remix).pack(side="left", padx=2)
        ttk.Button(top_bar, text="儲存至 Remix/", style="Small.TButton", command=self._save_current_remix).pack(side="left", padx=2)
        ttk.Button(top_bar, text="重整", style="Small.TButton", command=self.refresh_remix_db).pack(side="left", padx=2)

        body = ttk.Frame(self, style="Panel.TFrame", padding=(10, 4, 10, 10))
        body.pack(fill="both", expand=True)

        # 微調類型
        t_box = ttk.Labelframe(body, text="選擇對話精修類型", style="Card.TLabelframe")
        t_box.pack(fill="x", pady=(0, 8))
        for idx, (label, key) in enumerate(self.PRESET_TYPES):
            ttk.Radiobutton(
                t_box,
                text=label,
                value=key,
                variable=self.preset_type_var,
                command=self._update_output,
            ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 16), pady=2)

        # 參數填空
        p_box = ttk.Labelframe(body, text="調整參數（可自由修改）", style="Card.TLabelframe")
        p_box.pack(fill="x", pady=(0, 8))
        p_box.columnconfigure(1, weight=1)
        p_box.columnconfigure(3, weight=1)

        fields = [
            ("原人聲:", self.from_vocal_var, "目標人聲:", self.to_vocal_var),
            ("原樂器/元素:", self.from_inst_var, "目標樂器/元素:", self.to_inst_var),
            ("起始時間:", self.start_time_var, "結束時間:", self.end_time_var),
            ("目標段落:", self.section_var, "目標曲風/旋律:", self.target_genre_var),
        ]
        for r, (l1, v1, l2, v2) in enumerate(fields):
            ttk.Label(p_box, text=l1, style="Panel.TLabel").grid(row=r, column=0, sticky="w", padx=(0, 6), pady=3)
            ttk.Entry(p_box, textvariable=v1).grid(row=r, column=1, sticky="ew", padx=(0, 12), pady=3)
            ttk.Label(p_box, text=l2, style="Panel.TLabel").grid(row=r, column=2, sticky="w", padx=(0, 6), pady=3)
            ttk.Entry(p_box, textvariable=v2).grid(row=r, column=3, sticky="ew", pady=3)
            v1.trace_add("write", lambda *_: self._update_output())
            v2.trace_add("write", lambda *_: self._update_output())

        ttk.Label(p_box, text="補充備註:", style="Panel.TLabel").grid(row=4, column=0, sticky="w", padx=(0, 6), pady=3)
        ttk.Entry(p_box, textvariable=self.custom_note_var).grid(row=4, column=1, columnspan=3, sticky="ew", pady=3)
        self.custom_note_var.trace_add("write", lambda *_: self._update_output())

        # 輸出區
        out_box = ttk.Labelframe(body, text="生成的英文精修指令（貼入 Google Flow Music 對話框）", style="Card.TLabelframe")
        out_box.pack(fill="both", expand=True)

        self.en_text = tk.Text(
            out_box,
            height=6,
            wrap="word",
            bg=COLORS["BG_INPUT"],
            fg=COLORS["TEXT_PRIMARY"],
            insertbackground=COLORS["TEXT_PRIMARY"],
            highlightthickness=1,
            highlightbackground=COLORS["BORDER_SUBTLE"],
            bd=0,
            padx=10,
            pady=8,
            font=FONTS["MONO"],
        )
        self.en_text.pack(fill="both", expand=True, pady=(0, 6))
        ttk.Label(out_box, textvariable=self.zh_preview_var, style="Panel.TLabel", wraplength=600).pack(anchor="w", pady=(0, 8))
        ttk.Button(
            out_box,
            text="複製精修指令",
            style="Primary.TButton",
            command=lambda: self.on_copy_text(self.en_text.get("1.0", "end-1c").strip(), "已複製對話精修指令"),
        ).pack(anchor="e")

    def _update_output(self) -> None:
        en, zh = prompt_engine.build_remix_command(
            preset_type=self.preset_type_var.get(),
            from_vocal=self.from_vocal_var.get(),
            to_vocal=self.to_vocal_var.get(),
            from_instrument=self.from_inst_var.get(),
            to_instrument=self.to_inst_var.get(),
            start_time=self.start_time_var.get(),
            end_time=self.end_time_var.get(),
            target_section=self.section_var.get(),
            target_genre=self.target_genre_var.get(),
            custom_note=self.custom_note_var.get(),
        )
        self.en_text.delete("1.0", tk.END)
        self.en_text.insert("1.0", en)
        self.zh_preview_var.set(f"中文對照：{zh}")

    def refresh_remix_db(self) -> None:
        paths = storage.list_db_entries("Remix")
        self._remix_paths = {p.stem: p for p in paths}
        names = list(self._remix_paths.keys())
        self.db_combo["values"] = names
        if names and self.remix_db_var.get() not in self._remix_paths:
            self.remix_db_var.set(names[0])

    def _load_selected_remix(self) -> None:
        name = self.remix_db_var.get()
        path = self._remix_paths.get(name)
        if not path:
            return
        try:
            data = storage.load_json_file(path)
            self.preset_type_var.set(str(data.get("preset_type", "swap")))
            self.from_vocal_var.set(str(data.get("from_vocal", "")))
            self.to_vocal_var.set(str(data.get("to_vocal", "")))
            self.from_inst_var.set(str(data.get("from_instrument", "")))
            self.to_inst_var.set(str(data.get("to_instrument", "")))
            self.start_time_var.set(str(data.get("start_time", "")))
            self.end_time_var.set(str(data.get("end_time", "")))
            self.section_var.set(str(data.get("target_section", "")))
            self.target_genre_var.set(str(data.get("target_genre", "")))
            self.custom_note_var.set(str(data.get("custom_note", "")))
            self._update_output()
            self.on_status(f"已載入 Remix 指令：{name}", "ok")
        except Exception as exc:
            messagebox.showerror("載入失敗", f"無法讀取 Remix 檔案：\n{exc}")

    def _save_current_remix(self) -> None:
        name = simpledialog.askstring("儲存至 Remix 資料庫", "請輸入精修指令名稱：", initialvalue=self.remix_db_var.get())
        if not name or not name.strip():
            return
        try:
            en_val = self.en_text.get("1.0", "end-1c").strip()
            data = {
                "name": name.strip(),
                "category": "Remix",
                "preset_type": self.preset_type_var.get(),
                "from_vocal": self.from_vocal_var.get().strip(),
                "to_vocal": self.to_vocal_var.get().strip(),
                "from_instrument": self.from_inst_var.get().strip(),
                "to_instrument": self.to_inst_var.get().strip(),
                "start_time": self.start_time_var.get().strip(),
                "end_time": self.end_time_var.get().strip(),
                "target_section": self.section_var.get().strip(),
                "target_genre": self.target_genre_var.get().strip(),
                "custom_note": self.custom_note_var.get().strip(),
                "english_template": en_val,
            }
            path = storage.save_db_entry("Remix", name.strip(), data)
            self.refresh_remix_db()
            self.remix_db_var.set(path.stem)
            self.on_status(f"已儲存至 Remix/{path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("儲存失敗", f"無法儲存 Remix 檔案：\n{exc}")
