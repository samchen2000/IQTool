"""Tab 1：Lyria 黃金 6 要素提示詞建構器（含 Style/ 資料庫管理）。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

from models import PromptConfig
import storage
from theme import COLORS, FONTS


class PromptBuilderTab(ttk.Frame):
    """提供可勾選、可選擇與可自訂的 6 要素提示詞編輯介面。"""

    def __init__(
        self,
        parent,
        options: dict,
        on_change: Callable[[], None],
        on_status: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, style="Panel.TFrame")
        self.options = options
        self.on_change = on_change
        self.on_status = on_status
        self._suppress_events = False

        self.genre_labels: dict[str, str] = self.options.get("genre_labels", {})
        self.genre_zh_to_en: dict[str, str] = {v: k for k, v in self.genre_labels.items()}
        self.mood_labels: dict[str, str] = self.options.get("mood_labels", {})
        self.inst_labels: dict[str, str] = self.options.get("instrument_labels", {})
        self.rhythm_labels: dict[str, str] = self.options.get("rhythm_labels", {})
        self.rhythm_zh_to_en: dict[str, str] = {v: k for k, v in self.rhythm_labels.items()}
        self.vocal_style_labels: dict[str, str] = self.options.get("vocal_style_labels", {})
        self.vocal_zh_to_en: dict[str, str] = {v: k for k, v in self.vocal_style_labels.items()}
        self.mix_labels: dict[str, str] = self.options.get("mix_labels", {})

        # 變數
        self.format_var = tk.StringVar(value="structured")
        self.genre_var = tk.StringVar(value="")
        self.genre_extra_var = tk.StringVar(value="")
        self.mood_extra_var = tk.StringVar(value="")
        self.inst_extra_var = tk.StringVar(value="")
        self.bpm_var = tk.IntVar(value=115)
        self.bpm_label_var = tk.StringVar(value="115 BPM")
        self.rhythm_var = tk.StringVar(value="")
        self.is_instrumental_var = tk.BooleanVar(value=True)
        self.vocal_style_var = tk.StringVar(value="")
        self.vocal_lang_var = tk.StringVar(value="繁體中文 (Traditional Chinese)")
        self.vocal_harmonies_var = tk.BooleanVar(value=False)
        self.structure_extra_var = tk.StringVar(value="")

        self.mood_vars: dict[str, tk.BooleanVar] = {}
        self.inst_vars: dict[str, tk.BooleanVar] = {}
        self.mix_vars: dict[str, tk.BooleanVar] = {}
        self.style_db_var = tk.StringVar(value="")
        self._style_paths = {}

        self._suppress_events = True
        try:
            self._build_ui()
            self.refresh_style_db()
        finally:
            self._suppress_events = False

    def _build_ui(self) -> None:
        # 頂部 Style/ 資料庫與格式切換列
        top_bar = ttk.Frame(self, style="Panel.TFrame", padding=(10, 8, 10, 4))
        top_bar.pack(fill="x")

        ttk.Label(top_bar, text="Style 資料庫:", style="Panel.TLabel").pack(side="left")
        self.style_combo = ttk.Combobox(
            top_bar, textvariable=self.style_db_var, state="readonly", width=26
        )
        self.style_combo.pack(side="left", padx=(6, 4))
        ttk.Button(top_bar, text="載入", style="Small.TButton", command=self._load_selected_style).pack(side="left", padx=2)
        ttk.Button(top_bar, text="儲存至 Style/", style="Small.TButton", command=self._save_current_style).pack(side="left", padx=2)
        ttk.Button(top_bar, text="重整", style="Small.TButton", command=self.refresh_style_db).pack(side="left", padx=2)

        # 格式切換
        fmt_row = ttk.Frame(self, style="Panel.TFrame", padding=(10, 2, 10, 6))
        fmt_row.pack(fill="x")
        ttk.Label(fmt_row, text="輸出格式：", style="Panel.TLabel").pack(side="left")
        ttk.Radiobutton(
            fmt_row, text="進階精準（6 要素）", value="structured", variable=self.format_var, command=self._emit_change
        ).pack(side="left", padx=(4, 12))
        ttk.Radiobutton(
            fmt_row, text="快速原型（Quick）", value="quick", variable=self.format_var, command=self._emit_change
        ).pack(side="left")

        # 可捲動主區域
        scroll_host = ttk.Frame(self, style="Panel.TFrame")
        scroll_host.pack(fill="both", expand=True, padx=4, pady=(0, 6))

        self.canvas = tk.Canvas(
            scroll_host,
            bg=COLORS["BG_PANEL"],
            highlightthickness=0,
            bd=0,
        )
        scrollbar = ttk.Scrollbar(scroll_host, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="Panel.TFrame", padding=(8, 4, 12, 12))

        self.inner.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self._canvas_window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self._canvas_window, width=e.width),
        )
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 滑鼠滾輪支援（僅在滑鼠位於此區域時）
        self.canvas.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", self._on_mousewheel))
        self.canvas.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))

        # 01 曲風與時代
        f1 = ttk.Labelframe(self.inner, text="01 曲風與時代（Genre & Era）", style="Card.TLabelframe")
        f1.pack(fill="x", pady=(0, 8))
        f1.columnconfigure(1, weight=1)
        ttk.Label(f1, text="主曲風:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        genre_display_values = [self.genre_labels.get(g, g) for g in self.options.get("genres", [])]
        genre_cb = ttk.Combobox(f1, textvariable=self.genre_var, values=genre_display_values)
        genre_cb.grid(row=0, column=1, sticky="ew", pady=3)
        genre_cb.bind("<<ComboboxSelected>>", lambda _e: self._emit_change())
        self.genre_var.trace_add("write", lambda *_: self._emit_change())

        ttk.Label(f1, text="主題/類型補充:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=3)
        genre_extra_entry = ttk.Entry(f1, textvariable=self.genre_extra_var)
        genre_extra_entry.grid(row=1, column=1, sticky="ew", pady=3)
        self.genre_extra_var.trace_add("write", lambda *_: self._emit_change())

        # 02 情緒與氛圍
        f2 = ttk.Labelframe(self.inner, text="02 情緒與氛圍（Mood & Atmosphere）", style="Card.TLabelframe")
        f2.pack(fill="x", pady=(0, 8))
        mood_grid = ttk.Frame(f2, style="Panel.TFrame")
        mood_grid.pack(fill="x")
        for idx, mood in enumerate(self.options.get("moods", [])):
            var = tk.BooleanVar(value=False)
            self.mood_vars[mood] = var
            cb = ttk.Checkbutton(
                mood_grid,
                text=self.mood_labels.get(mood, mood),
                variable=var,
                command=self._emit_change,
            )
            cb.grid(row=idx // 3, column=idx % 3, sticky="w", padx=(0, 14), pady=2)
        m_row = ttk.Frame(f2, style="Panel.TFrame")
        m_row.pack(fill="x", pady=(6, 0))
        ttk.Label(m_row, text="自訂氛圍:", style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ttk.Entry(m_row, textvariable=self.mood_extra_var).pack(side="left", fill="x", expand=True)
        self.mood_extra_var.trace_add("write", lambda *_: self._emit_change())

        # 03 樂器配置
        f3 = ttk.Labelframe(self.inner, text="03 樂器配置（Instrumentation）", style="Card.TLabelframe")
        f3.pack(fill="x", pady=(0, 8))
        inst_grid = ttk.Frame(f3, style="Panel.TFrame")
        inst_grid.pack(fill="x")
        for idx, inst in enumerate(self.options.get("instruments", [])):
            var = tk.BooleanVar(value=False)
            self.inst_vars[inst] = var
            cb = ttk.Checkbutton(
                inst_grid,
                text=self.inst_labels.get(inst, inst),
                variable=var,
                command=self._emit_change,
            )
            cb.grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 14), pady=2)
        i_row = ttk.Frame(f3, style="Panel.TFrame")
        i_row.pack(fill="x", pady=(6, 0))
        ttk.Label(i_row, text="自訂樂器/質感:", style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ttk.Entry(i_row, textvariable=self.inst_extra_var).pack(side="left", fill="x", expand=True)
        self.inst_extra_var.trace_add("write", lambda *_: self._emit_change())

        # 04 速度 BPM 與節奏
        f4 = ttk.Labelframe(self.inner, text="04 速度 BPM 與節奏（Tempo & Rhythm）", style="Card.TLabelframe")
        f4.pack(fill="x", pady=(0, 8))
        bpm_row = ttk.Frame(f4, style="Panel.TFrame")
        bpm_row.pack(fill="x", pady=(0, 4))
        ttk.Label(bpm_row, text="BPM:", style="Panel.TLabel").pack(side="left")
        bpm_scale = ttk.Scale(
            bpm_row, from_=40, to=200, orient="horizontal", command=self._on_bpm_scale
        )
        self.bpm_scale = bpm_scale
        bpm_scale.set(115)
        bpm_scale.pack(side="left", fill="x", expand=True, padx=10)
        ttk.Label(bpm_row, textvariable=self.bpm_label_var, style="Mono.TLabel", width=8, anchor="e").pack(side="left")

        preset_row = ttk.Frame(f4, style="Panel.TFrame")
        preset_row.pack(fill="x", pady=(2, 6))
        for bp in self.options.get("bpm_presets", []):
            val = int(bp["bpm"])
            ttk.Button(
                preset_row,
                text=bp["label"],
                style="Small.TButton",
                command=lambda v=val: self._set_bpm(v),
            ).pack(side="left", padx=(0, 4))

        r_row = ttk.Frame(f4, style="Panel.TFrame")
        r_row.pack(fill="x")
        ttk.Label(r_row, text="節奏特色:", style="Panel.TLabel").pack(side="left", padx=(0, 8))
        r_display_values = [self.rhythm_labels.get(r, r) for r in self.options.get("rhythms", [])]
        r_cb = ttk.Combobox(r_row, textvariable=self.rhythm_var, values=r_display_values)
        r_cb.pack(side="left", fill="x", expand=True)
        r_cb.bind("<<ComboboxSelected>>", lambda _e: self._emit_change())
        self.rhythm_var.trace_add("write", lambda *_: self._emit_change())

        # 05 人聲設定 / 純演奏
        f5 = ttk.Labelframe(self.inner, text="05 人聲設定 / 純演奏（Vocals）", style="Card.TLabelframe")
        f5.pack(fill="x", pady=(0, 8))
        mode_row = ttk.Frame(f5, style="Panel.TFrame")
        mode_row.pack(fill="x", pady=(0, 6))
        ttk.Radiobutton(
            mode_row,
            text="純背景音樂（Instrumental only, no vocals）",
            value=True,
            variable=self.is_instrumental_var,
            command=self._toggle_vocal_fields,
        ).pack(side="left", padx=(0, 12))
        ttk.Radiobutton(
            mode_row,
            text="含人聲歌曲（Vocal Track）",
            value=False,
            variable=self.is_instrumental_var,
            command=self._toggle_vocal_fields,
        ).pack(side="left")

        self.vocal_frame = ttk.Frame(f5, style="Panel.TFrame")
        self.vocal_frame.pack(fill="x")
        self.vocal_frame.columnconfigure(1, weight=1)
        ttk.Label(self.vocal_frame, text="人聲風格:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=2)
        v_display_values = [self.vocal_style_labels.get(v, v) for v in self.options.get("vocal_styles", [])]
        self.vocal_style_cb = ttk.Combobox(
            self.vocal_frame, textvariable=self.vocal_style_var, values=v_display_values
        )
        self.vocal_style_cb.grid(row=0, column=1, sticky="ew", pady=2)
        self.vocal_style_var.trace_add("write", lambda *_: self._emit_change())

        ttk.Label(self.vocal_frame, text="演唱語言:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=2)
        self.vocal_lang_cb = ttk.Combobox(
            self.vocal_frame,
            textvariable=self.vocal_lang_var,
            values=self.options.get("vocal_languages", []),
        )
        self.vocal_lang_cb.grid(row=1, column=1, sticky="ew", pady=2)
        self.vocal_lang_var.trace_add("write", lambda *_: self._emit_change())

        self.harmonies_cb = ttk.Checkbutton(
            self.vocal_frame,
            text="副歌加入柔和和聲",
            variable=self.vocal_harmonies_var,
            command=self._emit_change,
        )
        self.harmonies_cb.grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # 06 結構與混音空間
        f6 = ttk.Labelframe(self.inner, text="06 結構與混音空間（Structure & Mix）", style="Card.TLabelframe")
        f6.pack(fill="x", pady=(0, 4))
        for opt in self.options.get("mix_options", []):
            var = tk.BooleanVar(value=False)
            self.mix_vars[opt] = var
            ttk.Checkbutton(
                f6,
                text=self.mix_labels.get(opt, opt),
                variable=var,
                command=self._emit_change,
            ).pack(anchor="w", pady=1)
        s_row = ttk.Frame(f6, style="Panel.TFrame")
        s_row.pack(fill="x", pady=(6, 0))
        ttk.Label(s_row, text="結構/能量補充:", style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ttk.Entry(s_row, textvariable=self.structure_extra_var).pack(side="left", fill="x", expand=True)
        self.structure_extra_var.trace_add("write", lambda *_: self._emit_change())

        self._toggle_vocal_fields(emit=False)

    def _on_mousewheel(self, event) -> None:
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_bpm_scale(self, value) -> None:
        bpm = int(round(float(value)))
        self.bpm_var.set(bpm)
        self.bpm_label_var.set(f"{bpm} BPM")
        self._emit_change()

    def _set_bpm(self, bpm: int) -> None:
        self.bpm_scale.set(bpm)
        self.bpm_var.set(bpm)
        self.bpm_label_var.set(f"{bpm} BPM")
        self._emit_change()

    def _toggle_vocal_fields(self, emit: bool = True) -> None:
        state = "disabled" if self.is_instrumental_var.get() else "normal"
        self.vocal_style_cb.configure(state=state)
        self.vocal_lang_cb.configure(state=state)
        self.harmonies_cb.configure(state=state)
        if emit:
            self._emit_change()

    def _emit_change(self) -> None:
        if not self._suppress_events:
            self.on_change()

    def get_config(self) -> PromptConfig:
        genre_raw = self.genre_var.get().strip()
        rhythm_raw = self.rhythm_var.get().strip()
        vocal_raw = self.vocal_style_var.get().strip()
        return PromptConfig(
            format_mode=self.format_var.get(),
            genre=self.genre_zh_to_en.get(genre_raw, genre_raw),
            genre_extra=self.genre_extra_var.get().strip(),
            moods=[k for k, v in self.mood_vars.items() if v.get()],
            mood_extra=self.mood_extra_var.get().strip(),
            instruments=[k for k, v in self.inst_vars.items() if v.get()],
            instrument_extra=self.inst_extra_var.get().strip(),
            bpm=int(self.bpm_var.get()),
            rhythm=self.rhythm_zh_to_en.get(rhythm_raw, rhythm_raw),
            is_instrumental=bool(self.is_instrumental_var.get()),
            vocal_style=self.vocal_zh_to_en.get(vocal_raw, vocal_raw),
            vocal_language=self.vocal_lang_var.get().strip(),
            vocal_harmonies=bool(self.vocal_harmonies_var.get()),
            mix_options=[k for k, v in self.mix_vars.items() if v.get()],
            structure_extra=self.structure_extra_var.get().strip(),
        )

    def apply_config(self, cfg: PromptConfig) -> None:
        self._suppress_events = True
        try:
            self.format_var.set(cfg.format_mode or "structured")
            self.genre_var.set(self.genre_labels.get(cfg.genre, cfg.genre))
            self.genre_extra_var.set(cfg.genre_extra)
            for k, v in self.mood_vars.items():
                v.set(k in cfg.moods)
            self.mood_extra_var.set(cfg.mood_extra)
            for k, v in self.inst_vars.items():
                v.set(k in cfg.instruments)
            self.inst_extra_var.set(cfg.instrument_extra)
            self.bpm_var.set(cfg.bpm)
            self.bpm_label_var.set(f"{cfg.bpm} BPM")
            self.bpm_scale.set(max(40, min(200, cfg.bpm)))
            self.rhythm_var.set(self.rhythm_labels.get(cfg.rhythm, cfg.rhythm))
            self.is_instrumental_var.set(cfg.is_instrumental)
            self.vocal_style_var.set(self.vocal_style_labels.get(cfg.vocal_style, cfg.vocal_style))
            self.vocal_lang_var.set(cfg.vocal_language or "繁體中文 (Traditional Chinese)")
            self.vocal_harmonies_var.set(cfg.vocal_harmonies)
            for k, v in self.mix_vars.items():
                v.set(k in cfg.mix_options)
            self.structure_extra_var.set(cfg.structure_extra)
            self._toggle_vocal_fields(emit=False)
        finally:
            self._suppress_events = False
        self.on_change()

    def refresh_style_db(self) -> None:
        paths = storage.list_db_entries("Style")
        self._style_paths = {p.stem: p for p in paths}
        names = list(self._style_paths.keys())
        self.style_combo["values"] = names
        if names and self.style_db_var.get() not in self._style_paths:
            self.style_db_var.set(names[0])

    def _load_selected_style(self) -> None:
        name = self.style_db_var.get()
        path = self._style_paths.get(name)
        if not path:
            return
        try:
            data = storage.load_json_file(path)
            cfg = PromptConfig.from_dict(data)
            self.apply_config(cfg)
            self.on_status(f"已載入 Style 範本：{name}", "ok")
        except Exception as exc:
            messagebox.showerror("載入失敗", f"無法讀取 Style 檔案：\n{exc}")

    def _save_current_style(self) -> None:
        name = simpledialog.askstring("儲存至 Style 資料庫", "請輸入範本名稱：", initialvalue=self.style_db_var.get())
        if not name or not name.strip():
            return
        try:
            data = self.get_config().to_dict()
            data["name"] = name.strip()
            data["category"] = "Style"
            path = storage.save_db_entry("Style", name.strip(), data)
            self.refresh_style_db()
            self.style_db_var.set(path.stem)
            self.on_status(f"已儲存至 Style/{path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("儲存失敗", f"無法儲存 Style 檔案：\n{exc}")
