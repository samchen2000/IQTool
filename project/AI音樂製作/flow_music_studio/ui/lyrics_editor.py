"""Tab 2：結構化歌詞編輯器（含 Lyrics/ 資料庫與 Lyria 4 跨輪指令）。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

from models import LyricSection
import prompt_engine
import storage
from theme import COLORS, FONTS


class LyricsEditorTab(ttk.Frame):
    """提供歌曲段落增刪排序、歌詞編輯、字數統計與保留旋律翻譯指令產生。"""

    def __init__(
        self,
        parent,
        options: dict,
        on_change: Callable[[], None],
        on_copy_text: Callable[[str, str], None],
        on_status: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, style="Panel.TFrame")
        self.options = options
        self.on_change = on_change
        self.on_copy_text = on_copy_text
        self.on_status = on_status

        self.sections: list[LyricSection] = []
        self._selected_index: int | None = None
        self._suppress_editor = False

        self.section_labels: dict[str, str] = self.options.get("lyric_section_labels", {})
        self.section_zh_to_en: dict[str, str] = {v: k for k, v in self.section_labels.items()}
        self.target_lang_map: dict[str, str] = {
            "英文 (English)": "English",
            "繁體中文 (Traditional Chinese)": "Traditional Chinese",
            "日文 (Japanese)": "Japanese",
            "韓文 (Korean)": "Korean",
        }

        self.lyrics_db_var = tk.StringVar(value="")
        self._lyrics_paths = {}
        self.tag_var = tk.StringVar(value="[Verse 1]")
        self.note_var = tk.StringVar(value="")
        self.stats_var = tk.StringVar(value="0 段 · 0 行 · 0 字")
        self.target_lang_var = tk.StringVar(value="英文 (English)")
        self.rewrite_mood_var = tk.StringVar(value="更柔和內斂的情感")

        self._build_ui()
        self.refresh_lyrics_db()

    def _build_ui(self) -> None:
        # 頂部 Lyrics/ 資料庫工具列
        top_bar = ttk.Frame(self, style="Panel.TFrame", padding=(10, 8, 10, 6))
        top_bar.pack(fill="x")
        ttk.Label(top_bar, text="Lyrics 資料庫:", style="Panel.TLabel").pack(side="left")
        self.db_combo = ttk.Combobox(top_bar, textvariable=self.lyrics_db_var, state="readonly", width=26)
        self.db_combo.pack(side="left", padx=(6, 4))
        ttk.Button(top_bar, text="載入", style="Small.TButton", command=self._load_selected_lyrics).pack(side="left", padx=2)
        ttk.Button(top_bar, text="儲存至 Lyrics/", style="Small.TButton", command=self._save_current_lyrics).pack(side="left", padx=2)
        ttk.Button(top_bar, text="重整", style="Small.TButton", command=self.refresh_lyrics_db).pack(side="left", padx=2)
        ttk.Label(top_bar, textvariable=self.stats_var, style="Mono.TLabel").pack(side="right")

        # 主體左右兩欄
        body = ttk.Frame(self, style="Panel.TFrame", padding=(10, 2, 10, 8))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # 左側：段落列表
        left = ttk.Labelframe(body, text="歌曲段落", style="Card.TLabelframe")
        left.grid(row=0, column=0, sticky="ns", padx=(0, 8))

        self.listbox = tk.Listbox(
            left,
            width=22,
            bg=COLORS["BG_INPUT"],
            fg=COLORS["TEXT_PRIMARY"],
            selectbackground=COLORS["BORDER_STRONG"],
            selectforeground=COLORS["TEXT_PRIMARY"],
            highlightthickness=1,
            highlightbackground=COLORS["BORDER_SUBTLE"],
            highlightcolor=COLORS["BORDER_STRONG"],
            bd=0,
            font=FONTS["BODY"],
            activestyle="none",
            exportselection=False,
        )
        self.listbox.pack(fill="both", expand=True, pady=(0, 6))
        self.listbox.bind("<<ListboxSelect>>", self._on_select_section)

        btn_grid = ttk.Frame(left, style="Panel.TFrame")
        btn_grid.pack(fill="x")
        ttk.Button(btn_grid, text="+ 新增", style="Small.TButton", command=self._add_section).grid(row=0, column=0, sticky="ew", padx=1, pady=2)
        ttk.Button(btn_grid, text="複製", style="Small.TButton", command=self._duplicate_section).grid(row=0, column=1, sticky="ew", padx=1, pady=2)
        ttk.Button(btn_grid, text="上移 ↑", style="Small.TButton", command=lambda: self._move_section(-1)).grid(row=1, column=0, sticky="ew", padx=1, pady=2)
        ttk.Button(btn_grid, text="下移 ↓", style="Small.TButton", command=lambda: self._move_section(1)).grid(row=1, column=1, sticky="ew", padx=1, pady=2)
        ttk.Button(btn_grid, text="刪除段落", style="Small.TButton", command=self._delete_section).grid(row=2, column=0, columnspan=2, sticky="ew", padx=1, pady=2)
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        # 右側：當前段落編輯
        right = ttk.Labelframe(body, text="編輯當前段落歌詞", style="Card.TLabelframe")
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(1, weight=1)
        right.rowconfigure(2, weight=1)

        ttk.Label(right, text="段落標籤:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=2)
        tag_display_values = [self.section_labels.get(s, s) for s in self.options.get("lyric_sections", [])]
        self.tag_cb = ttk.Combobox(right, textvariable=self.tag_var, values=tag_display_values)
        self.tag_cb.grid(row=0, column=1, sticky="ew", pady=2)
        self.tag_var.trace_add("write", lambda *_: self._sync_current_meta())

        ttk.Label(right, text="編曲/情緒備註:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=2)
        ttk.Entry(right, textvariable=self.note_var).grid(row=1, column=1, sticky="ew", pady=2)
        self.note_var.trace_add("write", lambda *_: self._sync_current_meta())

        self.text_editor = tk.Text(
            right,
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
            font=FONTS["LYRICS"],
            spacing2=4,
        )
        self.text_editor.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(6, 6))
        self.text_editor.bind("<KeyRelease>", lambda _e: self._sync_current_text())

        # Lyria 4 跨輪改詞 / 翻譯指令工具列
        lyria_bar = ttk.Labelframe(right, text="Lyria 4 跨輪歌詞指令產生器", style="Card.TLabelframe")
        lyria_bar.grid(row=3, column=0, columnspan=2, sticky="ew")
        lyria_bar.columnconfigure(1, weight=1)

        ttk.Label(lyria_bar, text="翻譯目標語:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Combobox(
            lyria_bar,
            textvariable=self.target_lang_var,
            values=list(self.target_lang_map.keys()),
            width=24,
        ).grid(row=0, column=1, sticky="w", pady=2)
        ttk.Button(
            lyria_bar,
            text="複製「保留旋律翻譯」指令",
            style="Small.TButton",
            command=lambda: self._copy_followup("translate"),
        ).grid(row=0, column=2, padx=(6, 0), pady=2)

        ttk.Label(lyria_bar, text="改寫情緒:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        ttk.Entry(lyria_bar, textvariable=self.rewrite_mood_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Button(
            lyria_bar,
            text="複製「重寫此段歌詞」指令",
            style="Small.TButton",
            command=lambda: self._copy_followup("rewrite"),
        ).grid(row=1, column=2, padx=(6, 0), pady=2)

    def set_sections(self, sections: list[LyricSection]) -> None:
        self.sections = [LyricSection(s.tag, s.note, s.text) for s in sections]
        self._selected_index = 0 if self.sections else None
        self._refresh_listbox()
        self._load_editor_from_selected()
        self._update_stats()
        self.on_change()

    def get_sections(self) -> list[LyricSection]:
        return [LyricSection(s.tag, s.note, s.text) for s in self.sections]

    def _refresh_listbox(self) -> None:
        self.listbox.delete(0, tk.END)
        for sec in self.sections:
            line_cnt = len([ln for ln in sec.text.splitlines() if ln.strip()])
            display_tag = self.section_labels.get(sec.tag, sec.tag)
            self.listbox.insert(tk.END, f"{display_tag}  ({line_cnt} 行)")
        if self._selected_index is not None and 0 <= self._selected_index < len(self.sections):
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(self._selected_index)
            self.listbox.see(self._selected_index)

    def _load_editor_from_selected(self) -> None:
        self._suppress_editor = True
        try:
            if self._selected_index is None or not (0 <= self._selected_index < len(self.sections)):
                self.tag_var.set("")
                self.note_var.set("")
                self.text_editor.delete("1.0", tk.END)
                return
            sec = self.sections[self._selected_index]
            self.tag_var.set(self.section_labels.get(sec.tag, sec.tag))
            self.note_var.set(sec.note)
            self.text_editor.delete("1.0", tk.END)
            self.text_editor.insert("1.0", sec.text)
        finally:
            self._suppress_editor = False

    def _on_select_section(self, _event=None) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        self._selected_index = sel[0]
        self._load_editor_from_selected()

    def _sync_current_meta(self) -> None:
        if self._suppress_editor or self._selected_index is None:
            return
        if 0 <= self._selected_index < len(self.sections):
            sec = self.sections[self._selected_index]
            raw_tag = self.tag_var.get().strip() or "[Section]"
            sec.tag = self.section_zh_to_en.get(raw_tag, raw_tag)
            sec.note = self.note_var.get().strip()
            self._refresh_listbox()
            self._update_stats()
            self.on_change()

    def _sync_current_text(self) -> None:
        if self._suppress_editor or self._selected_index is None:
            return
        if 0 <= self._selected_index < len(self.sections):
            self.sections[self._selected_index].text = self.text_editor.get("1.0", "end-1c")
            self._refresh_listbox()
            self._update_stats()
            self.on_change()

    def _update_stats(self) -> None:
        s_cnt, l_cnt, c_cnt = prompt_engine.compute_lyric_stats(self.sections)
        self.stats_var.set(f"{s_cnt} 段 · {l_cnt} 行 · {c_cnt} 字")

    def _add_section(self) -> None:
        new_tag = f"[Verse {len(self.sections) + 1}]"
        self.sections.append(LyricSection(tag=new_tag, note="", text=""))
        self._selected_index = len(self.sections) - 1
        self._refresh_listbox()
        self._load_editor_from_selected()
        self._update_stats()
        self.on_change()

    def _duplicate_section(self) -> None:
        if self._selected_index is None or not self.sections:
            return
        src = self.sections[self._selected_index]
        copy = LyricSection(tag=src.tag, note=src.note, text=src.text)
        self.sections.insert(self._selected_index + 1, copy)
        self._selected_index += 1
        self._refresh_listbox()
        self._load_editor_from_selected()
        self._update_stats()
        self.on_change()

    def _delete_section(self) -> None:
        if self._selected_index is None or not self.sections:
            return
        self.sections.pop(self._selected_index)
        if not self.sections:
            self._selected_index = None
        else:
            self._selected_index = min(self._selected_index, len(self.sections) - 1)
        self._refresh_listbox()
        self._load_editor_from_selected()
        self._update_stats()
        self.on_change()

    def _move_section(self, delta: int) -> None:
        if self._selected_index is None:
            return
        new_idx = self._selected_index + delta
        if not (0 <= new_idx < len(self.sections)):
            return
        self.sections[self._selected_index], self.sections[new_idx] = (
            self.sections[new_idx],
            self.sections[self._selected_index],
        )
        self._selected_index = new_idx
        self._refresh_listbox()
        self.on_change()

    def _copy_followup(self, action: str) -> None:
        raw_tag = self.tag_var.get().strip() or "[Verse 2]"
        tag = self.section_zh_to_en.get(raw_tag, raw_tag)
        raw_lang = self.target_lang_var.get().strip()
        target_lang = self.target_lang_map.get(raw_lang, raw_lang)
        en, zh = prompt_engine.build_lyric_followup_command(
            action=action,
            section_tag=tag,
            target_language=target_lang,
            mood_note=self.rewrite_mood_var.get().strip(),
        )
        self.on_copy_text(en, f"已複製指令（{zh}）")

    def refresh_lyrics_db(self) -> None:
        paths = storage.list_db_entries("Lyrics")
        self._lyrics_paths = {p.stem: p for p in paths}
        names = list(self._lyrics_paths.keys())
        self.db_combo["values"] = names
        if names and self.lyrics_db_var.get() not in self._lyrics_paths:
            self.lyrics_db_var.set(names[0])

    def _load_selected_lyrics(self) -> None:
        name = self.lyrics_db_var.get()
        path = self._lyrics_paths.get(name)
        if not path:
            return
        try:
            data = storage.load_json_file(path)
            raw_sections = data.get("sections", [])
            secs = [LyricSection.from_dict(s) for s in raw_sections if isinstance(s, dict)]
            self.set_sections(secs)
            self.on_status(f"已載入 Lyrics 範本：{name}", "ok")
        except Exception as exc:
            messagebox.showerror("載入失敗", f"無法讀取 Lyrics 檔案：\n{exc}")

    def _save_current_lyrics(self) -> None:
        name = simpledialog.askstring("儲存至 Lyrics 資料庫", "請輸入歌詞檔名：", initialvalue=self.lyrics_db_var.get())
        if not name or not name.strip():
            return
        try:
            payload = {
                "name": name.strip(),
                "category": "Lyrics",
                "sections": [s.to_dict() for s in self.sections],
            }
            path = storage.save_db_entry("Lyrics", name.strip(), payload)
            self.refresh_lyrics_db()
            self.lyrics_db_var.set(path.stem)
            self.on_status(f"已儲存至 Lyrics/{path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("儲存失敗", f"無法儲存 Lyrics 檔案：\n{exc}")
