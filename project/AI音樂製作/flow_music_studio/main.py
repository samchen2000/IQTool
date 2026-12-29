"""FlowMusic Prompt & Lyrics Studio — Python Tkinter 主程式進入點。"""

from __future__ import annotations

import ctypes
from datetime import datetime
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

# 確保無論從哪個工作目錄啟動，都能正確匯入同層模組
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from models import MusicProject, PromptConfig
import prompt_engine
import storage
from theme import COLORS, apply_darkroom_theme
from ui.editing_assistant import EditingAssistantTab
from ui.input_modes import InputModesTab
from ui.lyrics_editor import LyricsEditorTab
from ui.preview_panel import PreviewPanel
from ui.prompt_builder import PromptBuilderTab

GOOGLE_FLOW_MUSIC_URL = "https://labs.google/fx/tools/music-fx"


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class FlowMusicStudioApp:
    """Google Flow Music 提示詞與歌詞編輯桌面工作台。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FlowMusic Prompt & Lyrics Studio — Google Flow Music 工作台")
        self.root.geometry("1320x840")
        self.root.minsize(1040, 680)

        storage.ensure_db_folders()
        self.options = storage.load_default_options()
        apply_darkroom_theme(self.root)

        self.is_dirty = False
        self._status_timer_id: str | None = None
        self._record_paths: dict[str, Path] = {}

        self.project_name_var = tk.StringVar(value="未命名音樂專案")
        self.record_db_var = tk.StringVar(value="")
        self.status_msg_var = tk.StringVar(value="● 就緒")
        self.meta_var = tk.StringVar(value="模式: 純配樂 | 115 BPM | 歌詞: 0 段 / 0 字 | 未儲存: 否")

        self._build_layout()
        self._bind_shortcuts()
        self._refresh_record_db()
        self._load_initial_preset()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        # 頂部工具列
        header = ttk.Frame(self.root, style="Elevated.TFrame", padding=(14, 10))
        header.pack(fill="x", side="top")

        title_box = ttk.Frame(header, style="Elevated.TFrame")
        title_box.pack(side="left")
        ttk.Label(title_box, text="FlowMusic Prompt & Lyrics Studio", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title_box, text="GOOGLE FLOW MUSIC · LYRIA WORKBENCH  |  DB: Record / Lyrics / Style / Remix", style="Sub.TLabel").pack(anchor="w")

        ctrl_box = ttk.Frame(header, style="Elevated.TFrame")
        ctrl_box.pack(side="right")

        ttk.Label(ctrl_box, text="專案名稱:", background=COLORS["BG_ELEVATED"], foreground=COLORS["TEXT_SECONDARY"]).pack(side="left", padx=(0, 4))
        name_entry = ttk.Entry(ctrl_box, textvariable=self.project_name_var, width=20)
        name_entry.pack(side="left", padx=(0, 10))
        name_entry.bind("<KeyRelease>", lambda _e: self._mark_dirty(True))

        ttk.Label(ctrl_box, text="Record 資料庫:", background=COLORS["BG_ELEVATED"], foreground=COLORS["TEXT_SECONDARY"]).pack(side="left", padx=(0, 4))
        self.record_combo = ttk.Combobox(ctrl_box, textvariable=self.record_db_var, state="readonly", width=22)
        self.record_combo.pack(side="left", padx=(0, 4))
        ttk.Button(ctrl_box, text="載入", style="Small.TButton", command=self._load_selected_record).pack(side="left", padx=2)
        ttk.Button(ctrl_box, text="儲存至 Record/", style="Small.TButton", command=self._save_project).pack(side="left", padx=2)
        ttk.Button(ctrl_box, text="開啟檔案…", style="Small.TButton", command=self._open_project_dialog).pack(side="left", padx=2)
        ttk.Button(
            ctrl_box,
            text="開啟 Flow Music ↗",
            style="Primary.TButton",
            command=lambda: webbrowser.open(GOOGLE_FLOW_MUSIC_URL),
        ).pack(side="left", padx=(8, 0))

        # 底部狀態列
        status_bar = ttk.Frame(self.root, style="Elevated.TFrame", padding=(12, 5))
        status_bar.pack(fill="x", side="bottom")
        self.status_label = tk.Label(
            status_bar,
            textvariable=self.status_msg_var,
            bg=COLORS["BG_ELEVATED"],
            fg=COLORS["STATUS_OK"],
            anchor="w",
        )
        self.status_label.pack(side="left")
        ttk.Label(status_bar, textvariable=self.meta_var, style="Status.TLabel").pack(side="right")

        # 主工作區（左右分割）
        main_pane = ttk.PanedWindow(self.root, orient="horizontal")
        main_pane.pack(fill="both", expand=True, padx=8, pady=8)

        # 左側分頁
        self.notebook = ttk.Notebook(main_pane)
        main_pane.add(self.notebook, weight=3)

        self.prompt_tab = PromptBuilderTab(
            self.notebook,
            options=self.options,
            on_change=self._on_form_change,
            on_status=self.set_status,
        )
        self.lyrics_tab = LyricsEditorTab(
            self.notebook,
            options=self.options,
            on_change=self._on_form_change,
            on_copy_text=self.copy_to_clipboard,
            on_status=self.set_status,
        )
        self.remix_tab = EditingAssistantTab(
            self.notebook,
            on_copy_text=self.copy_to_clipboard,
            on_status=self.set_status,
        )
        self.input_tab = InputModesTab(
            self.notebook,
            on_change=self._on_form_change,
        )

        self.notebook.add(self.prompt_tab, text=" 01 提示詞建構 ")
        self.notebook.add(self.lyrics_tab, text=" 02 歌詞編輯 ")
        self.notebook.add(self.remix_tab, text=" 03 對話精修 ")
        self.notebook.add(self.input_tab, text=" 04 輸入模式 ")

        # 右側即時預覽
        self.preview_panel = PreviewPanel(
            main_pane,
            on_manual_edit=self._on_manual_prompt_edit,
            on_rebuild=self._rebuild_preview,
            on_autofix=self._autofix_prompt,
            on_copy_prompt=self._copy_prompt,
            on_copy_lyrics=self._copy_lyrics,
            on_copy_all=self._copy_all,
            on_export=self._export_dialog,
        )
        main_pane.add(self.preview_panel, weight=2)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-s>", lambda _e: self._save_project())
        self.root.bind("<Control-o>", lambda _e: self._open_project_dialog())
        self.root.bind("<Control-Shift-C>", lambda _e: self._copy_prompt())
        self.root.bind("<Control-Shift-L>", lambda _e: self._copy_lyrics())

    def _load_initial_preset(self) -> None:
        styles = storage.list_db_entries("Style")
        if styles:
            try:
                data = storage.load_json_file(styles[0])
                self.project_name_var.set("光學產品展示_初稿")
                self.prompt_tab.apply_config(PromptConfig.from_dict(data))
                self.preview_panel.lock_var.set(False)
                self._rebuild_preview()
                self._mark_dirty(False)
                return
            except Exception:
                pass
        self._rebuild_preview()
        self._mark_dirty(False)

    def _on_form_change(self) -> None:
        self._mark_dirty(True)
        self._update_preview_and_validation(force_rebuild=False)

    def _on_manual_prompt_edit(self) -> None:
        self._mark_dirty(True)
        cfg = self.prompt_tab.get_config()
        val_items = prompt_engine.validate_prompt(
            self.preview_panel.get_prompt_text(), cfg.is_instrumental
        )
        self.preview_panel.render_validation(val_items)
        self._update_meta_bar()

    def _rebuild_preview(self) -> None:
        self.preview_panel.lock_var.set(False)
        self._update_preview_and_validation(force_rebuild=True)

    def _update_preview_and_validation(self, force_rebuild: bool = False) -> None:
        cfg = self.prompt_tab.get_config()
        mode, _audio, _img, ref_note = self.input_tab.get_values()

        if force_rebuild or not self.preview_panel.lock_var.get():
            prompt_text = prompt_engine.build_prompt(cfg, input_mode=mode, reference_note=ref_note)
            self.preview_panel.set_prompt_text(prompt_text)
        else:
            prompt_text = self.preview_panel.get_prompt_text()

        val_items = prompt_engine.validate_prompt(prompt_text, cfg.is_instrumental)
        self.preview_panel.render_validation(val_items)

        lyrics_text = prompt_engine.format_lyrics(
            self.lyrics_tab.get_sections(),
            include_tags=self.preview_panel.include_tags_var.get(),
            include_notes=self.preview_panel.include_notes_var.get(),
        )
        self.preview_panel.set_lyrics_preview(lyrics_text)
        self._update_meta_bar()

    def _autofix_prompt(self) -> None:
        cfg = self.prompt_tab.get_config()
        fixed = prompt_engine.auto_fix_prompt(
            self.preview_panel.get_prompt_text(),
            is_instrumental=cfg.is_instrumental,
            fallback_bpm=cfg.bpm,
        )
        self.preview_panel.set_prompt_text(fixed)
        self.preview_panel.lock_var.set(True)
        self._on_manual_prompt_edit()
        self.set_status("已自動修正提示詞提醒項目", "ok")

    def _update_meta_bar(self) -> None:
        cfg = self.prompt_tab.get_config()
        mode_str = "純配樂" if cfg.is_instrumental else "含人聲"
        s_cnt, _l_cnt, c_cnt = prompt_engine.compute_lyric_stats(self.lyrics_tab.get_sections())
        dirty_str = "是" if self.is_dirty else "否"
        self.meta_var.set(
            f"模式: {mode_str} | {cfg.bpm} BPM | 歌詞: {s_cnt} 段 / {c_cnt} 字 | 未儲存: {dirty_str}"
        )

    def _mark_dirty(self, dirty: bool) -> None:
        self.is_dirty = dirty
        self._update_meta_bar()

    def set_status(self, message: str, level: str = "ok") -> None:
        color_map = {
            "ok": COLORS["STATUS_OK"],
            "warn": COLORS["STATUS_WARN"],
            "error": COLORS["STATUS_ERROR"],
            "info": COLORS["STATUS_INFO"],
        }
        stamp = datetime.now().strftime("%H:%M:%S")
        self.status_label.configure(fg=color_map.get(level, COLORS["TEXT_SECONDARY"]))
        self.status_msg_var.set(f"● {message}（{stamp}）")
        if self._status_timer_id is not None:
            self.root.after_cancel(self._status_timer_id)
        self._status_timer_id = self.root.after(
            3500, lambda: (self.status_msg_var.set("● 就緒"), self.status_label.configure(fg=COLORS["STATUS_OK"]))
        )

    def copy_to_clipboard(self, text: str, label: str = "已複製至剪貼簿") -> None:
        if not text.strip():
            self.set_status("內容為空，無可複製文字", "warn")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        self.set_status(label, "ok")

    def _copy_prompt(self) -> None:
        self.copy_to_clipboard(self.preview_panel.get_prompt_text(), "已複製提示詞至剪貼簿")

    def _copy_lyrics(self) -> None:
        lyrics_text = prompt_engine.format_lyrics(
            self.lyrics_tab.get_sections(),
            include_tags=self.preview_panel.include_tags_var.get(),
            include_notes=self.preview_panel.include_notes_var.get(),
        )
        self.copy_to_clipboard(lyrics_text, "已複製結構化歌詞至剪貼簿")

    def _copy_all(self) -> None:
        mode, _a, _i, ref_note = self.input_tab.get_values()
        lyrics_text = prompt_engine.format_lyrics(
            self.lyrics_tab.get_sections(),
            include_tags=self.preview_panel.include_tags_var.get(),
            include_notes=self.preview_panel.include_notes_var.get(),
        )
        combined = prompt_engine.build_combined_export_text(
            project_name=self.project_name_var.get().strip() or "未命名音樂專案",
            prompt_text=self.preview_panel.get_prompt_text(),
            lyrics_text=lyrics_text,
            input_mode=mode,
            reference_note=ref_note,
        )
        self.copy_to_clipboard(combined, "已複製完整創作包（Prompt + Lyrics）")

    def _build_project_object(self) -> MusicProject:
        mode, audio_path, img_path, ref_note = self.input_tab.get_values()
        return MusicProject(
            project_name=self.project_name_var.get().strip() or "未命名音樂專案",
            input_mode=mode,
            reference_audio_path=audio_path,
            reference_image_path=img_path,
            reference_note=ref_note,
            prompt_config=self.prompt_tab.get_config(),
            manual_prompt_locked=bool(self.preview_panel.lock_var.get()),
            manual_prompt_text=self.preview_panel.get_prompt_text(),
            lyric_sections=self.lyrics_tab.get_sections(),
        )

    def _apply_project_object(self, proj: MusicProject) -> None:
        self.project_name_var.set(proj.project_name)
        self.input_tab.set_values(
            proj.input_mode, proj.reference_audio_path, proj.reference_image_path, proj.reference_note
        )
        self.prompt_tab.apply_config(proj.prompt_config)
        self.lyrics_tab.set_sections(proj.lyric_sections)
        if proj.manual_prompt_locked and proj.manual_prompt_text.strip():
            self.preview_panel.lock_var.set(True)
            self.preview_panel.set_prompt_text(proj.manual_prompt_text)
        else:
            self.preview_panel.lock_var.set(False)
            self._update_preview_and_validation(force_rebuild=True)
        self._mark_dirty(False)

    def _refresh_record_db(self) -> None:
        paths = storage.list_db_entries("Record")
        self._record_paths = {p.stem: p for p in paths}
        names = list(self._record_paths.keys())
        self.record_combo["values"] = names
        if names and self.record_db_var.get() not in self._record_paths:
            self.record_db_var.set(names[0])

    def _load_selected_record(self) -> None:
        if self.is_dirty and not messagebox.askyesno("未儲存變更", "目前專案有未儲存變更，確定要載入其他紀錄？"):
            return
        name = self.record_db_var.get()
        path = self._record_paths.get(name)
        if not path:
            return
        try:
            proj = storage.load_project_record(path)
            self._apply_project_object(proj)
            self.set_status(f"已載入 Record/{path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("載入失敗", f"無法讀取 Record 檔案：\n{exc}")

    def _save_project(self) -> None:
        try:
            proj = self._build_project_object()
            path = storage.save_project_record(proj)
            self._refresh_record_db()
            self.record_db_var.set(path.stem)
            self._mark_dirty(False)
            self.set_status(f"已儲存至 Record/{path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("儲存失敗", f"無法儲存專案紀錄：\n{exc}")

    def _open_project_dialog(self) -> None:
        path_str = filedialog.askopenfilename(
            title="開啟專案 JSON 檔",
            initialdir=str(storage.DB_FOLDERS["Record"]),
            filetypes=[("JSON 專案檔", "*.json"), ("所有檔案", "*.*")],
        )
        if not path_str:
            return
        try:
            proj = storage.load_project_record(Path(path_str))
            self._apply_project_object(proj)
            self.set_status(f"已載入：{Path(path_str).name}", "ok")
        except Exception as exc:
            messagebox.showerror("載入失敗", f"無法讀取專案檔：\n{exc}")

    def _export_dialog(self) -> None:
        default_name = storage.sanitize_filename(self.project_name_var.get(), "flow_music_export")
        path_str = filedialog.asksaveasfilename(
            title="匯出創作包",
            initialdir=str(storage.DB_FOLDERS["Record"]),
            initialfile=f"{default_name}.md",
            defaultextension=".md",
            filetypes=[("Markdown 創作單", "*.md"), ("純文字檔", "*.txt"), ("所有檔案", "*.*")],
        )
        if not path_str:
            return
        try:
            mode, _a, _i, ref_note = self.input_tab.get_values()
            lyrics_text = prompt_engine.format_lyrics(
                self.lyrics_tab.get_sections(),
                include_tags=self.preview_panel.include_tags_var.get(),
                include_notes=self.preview_panel.include_notes_var.get(),
            )
            content = prompt_engine.build_combined_export_text(
                project_name=self.project_name_var.get().strip() or "未命名音樂專案",
                prompt_text=self.preview_panel.get_prompt_text(),
                lyrics_text=lyrics_text,
                input_mode=mode,
                reference_note=ref_note,
            )
            out_path = storage.export_text_file(Path(path_str), content)
            self.set_status(f"已匯出至 {out_path.name}", "ok")
        except Exception as exc:
            messagebox.showerror("匯出失敗", f"無法匯出檔案：\n{exc}")

    def _on_close(self) -> None:
        if self.is_dirty:
            res = messagebox.askyesnocancel("未儲存變更", "目前有未儲存的變更，是否先儲存至 Record/ 再離開？")
            if res is None:
                return
            if res:
                self._save_project()
        self.root.destroy()


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    FlowMusicStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
