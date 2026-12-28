"""Main PySide6 desktop window for QCS6490 Chromatix 7 Automated IQ Tuning.

All write/build/deploy/eval/optimize/rollback actions delegate through `iq_cli.py`
to strictly enforce AGENTS.md CLI-first and guardrail policies.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.adb_bridge import ADBBridgeError, YoctoADBBridge
from core.config_loader import AppConfig, LimitsConfig, load_config, load_limits
from core.xml_editor import ChromatixXMLEditor
from gui.cli_runner import CLIRunnerThread

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: "Microsoft JhengHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #313244;
    border-radius: 6px;
    margin-top: 10px;
    padding: 8px;
    font-weight: bold;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}
QTabWidget::pane {
    border: 1px solid #313244;
    border-radius: 4px;
}
QTabBar::tab {
    background-color: #181825;
    color: #a6adc8;
    padding: 7px 14px;
    border: 1px solid #313244;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}
QTabBar::tab:selected {
    background-color: #313244;
    color: #89b4fa;
    font-weight: bold;
}
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
    color: #cdd6f4;
}
QPushButton {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 6px 12px;
    color: #cdd6f4;
}
QPushButton:hover { background-color: #45475a; }
QPushButton:disabled { color: #6c7086; background-color: #181825; }
QPushButton#dangerBtn {
    background-color: #7f1d1d;
    border: 1px solid #f38ba8;
    color: #ffffff;
    font-weight: bold;
}
QPushButton#dangerBtn:hover { background-color: #991b1b; }
QPlainTextEdit, QTableWidget {
    background-color: #11111b;
    border: 1px solid #313244;
    border-radius: 4px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
    color: #cdd6f4;
}
QHeaderView::section {
    background-color: #181825;
    color: #89b4fa;
    border: 1px solid #313244;
    padding: 4px;
}
"""


class ChromatixMainWindow(QMainWindow):
    """PySide6 GUI front-end for `iq_cli.py` and `core/` modules."""

    def __init__(self, config_path: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project_root = Path(__file__).resolve().parent.parent
        self.cli_script = self.project_root / "iq_cli.py"
        self.config_path = (config_path or (self.project_root / "config.yaml")).resolve()

        self.config: AppConfig = load_config(self.config_path)
        self.limits: LimitsConfig = load_limits(self.config.host.limits_file)
        self._active_worker: CLIRunnerThread | None = None

        self.setWindowTitle("QCS6490 Chromatix 7 IQ 自動化調校工具 (iq-cli GUI)")
        self.resize(1180, 780)
        self.setStyleSheet(DARK_STYLE)

        self._setup_ui()
        self._populate_modules()
        self._sync_config_fields()
        self._refresh_backups()
        self._log(
            "SYS",
            f"已載入設定：{self.config_path.name}（共 {len(self.limits.modules)} 個 ISP 模組）",
        )

    def _setup_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.tabs = QTabWidget()
        self._build_tune_tab()
        self._build_optimize_tab()
        self._build_eval_rollback_tab()
        self._build_config_tab()
        splitter.addWidget(self.tabs)

        # Bottom concise log console
        log_box = QGroupBox("CLI 執行摘要日誌（詳細 Debug Log 寫入 ./logs/iq_cli.log）")
        log_layout = QVBoxLayout(log_box)
        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        log_layout.addWidget(self.log_output)
        splitter.addWidget(log_box)
        splitter.setSizes([540, 200])

        root.addWidget(splitter)
        self.setCentralWidget(central)
        self.statusBar().showMessage(
            "就緒 — 所有操作將透過 iq_cli.py 執行並受 limits.yaml 邊界保護"
        )

    # ---- Tab 1: Inspect & Set ----
    def _build_tune_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form_box = QGroupBox("單變量參數查詢與修改 (inspect / set)")
        form = QFormLayout(form_box)

        self.combo_module = QComboBox()
        self.combo_module.currentIndexChanged.connect(self._on_tune_module_changed)
        form.addRow("ISP 模組：", self.combo_module)

        self.combo_param = QComboBox()
        self.combo_param.currentIndexChanged.connect(self._on_tune_param_changed)
        form.addRow("目標參數：", self.combo_param)

        self.lbl_param_info = QLabel("—")
        self.lbl_param_info.setWordWrap(True)
        form.addRow("安全邊界 / 說明：", self.lbl_param_info)

        self.edit_trigger = QLineEdit("800-1600")
        self.edit_trigger.setPlaceholderText("例如 Gain: 800-1600 或 Lux: 100-300")
        form.addRow("Trigger 區間：", self.edit_trigger)

        self.spin_value = QDoubleSpinBox()
        self.spin_value.setDecimals(4)
        form.addRow("設定數值：", self.spin_value)

        btn_row = QHBoxLayout()
        self.btn_inspect = QPushButton("查詢目前值 (inspect)")
        self.btn_set_only = QPushButton("修改 XML (set)")
        self.btn_set_apply = QPushButton("修改並編譯部署 (set --apply)")
        self.btn_build = QPushButton("僅編譯 (build)")
        self.btn_deploy = QPushButton("僅部署 (deploy)")

        self.btn_inspect.clicked.connect(self._on_inspect_clicked)
        self.btn_set_only.clicked.connect(lambda: self._on_set_clicked(apply_now=False))
        self.btn_set_apply.clicked.connect(lambda: self._on_set_clicked(apply_now=True))
        self.btn_build.clicked.connect(self._on_build_clicked)
        self.btn_deploy.clicked.connect(self._on_deploy_clicked)

        for b in (
            self.btn_inspect,
            self.btn_set_only,
            self.btn_set_apply,
            self.btn_build,
            self.btn_deploy,
        ):
            btn_row.addWidget(b)
        form.addRow(btn_row)
        layout.addWidget(form_box)

        self.inspect_table = QTableWidget(0, 3)
        self.inspect_table.setHorizontalHeaderLabels(["Trigger 區間", "參數名稱", "目前數值"])
        self.inspect_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.inspect_table, stretch=1)

        self.tabs.addTab(tab, "參數檢視與修改")

    # ---- Tab 2: Optimize ----
    def _build_optimize_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        box = QGroupBox("自動化網格搜尋尋優 (optimize — 單變量迭代 + MTF 防護自動回滾)")
        form = QFormLayout(box)

        self.opt_module = QComboBox()
        self.opt_module.currentIndexChanged.connect(self._on_opt_module_changed)
        form.addRow("ISP 模組：", self.opt_module)

        self.opt_param = QComboBox()
        self.opt_param.currentIndexChanged.connect(self._on_opt_param_changed)
        form.addRow("尋優參數：", self.opt_param)

        self.opt_trigger = QLineEdit("800-1600")
        form.addRow("Trigger 區間：", self.opt_trigger)

        range_row = QHBoxLayout()
        self.opt_start = QDoubleSpinBox()
        self.opt_stop = QDoubleSpinBox()
        self.opt_step = QDoubleSpinBox()
        for sp in (self.opt_start, self.opt_stop, self.opt_step):
            sp.setDecimals(3)
            sp.setRange(-1000.0, 1000.0)
        self.opt_step.setMinimum(0.001)
        range_row.addWidget(QLabel("起點："))
        range_row.addWidget(self.opt_start)
        range_row.addWidget(QLabel("終點："))
        range_row.addWidget(self.opt_stop)
        range_row.addWidget(QLabel("步進："))
        range_row.addWidget(self.opt_step)
        form.addRow("搜尋區間：", range_row)

        goal_row = QHBoxLayout()
        self.opt_target_snr = QDoubleSpinBox()
        self.opt_target_snr.setRange(0.0, 80.0)
        self.opt_target_snr.setValue(31.0)
        self.opt_min_mtf = QDoubleSpinBox()
        self.opt_min_mtf.setDecimals(3)
        self.opt_min_mtf.setRange(0.0, 0.5)
        self.opt_min_mtf.setValue(0.42)
        goal_row.addWidget(QLabel("目標 SNR (dB)："))
        goal_row.addWidget(self.opt_target_snr)
        goal_row.addWidget(QLabel("最低 MTF50 (cy/px)："))
        goal_row.addWidget(self.opt_min_mtf)
        form.addRow("停止 / 回滾門檻：", goal_row)

        self.btn_run_opt = QPushButton("開始自動網格尋優 (optimize)")
        self.btn_run_opt.clicked.connect(self._on_optimize_clicked)
        form.addRow(self.btn_run_opt)
        layout.addWidget(box)

        self.opt_table = QTableWidget(0, 5)
        self.opt_table.setHorizontalHeaderLabels(
            ["迭代 #", "參數數值", "SNR (dB)", "MTF50 (cy/px)", "狀態"]
        )
        self.opt_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.opt_table, stretch=1)

        self.tabs.addTab(tab, "自動尋優 (Optimize)")

    # ---- Tab 3: Eval & Rollback ----
    def _build_eval_rollback_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        eval_box = QGroupBox("畫質評估與 Baseline 比對 (eval)")
        form = QFormLayout(eval_box)

        self.edit_eval_tag = QLineEdit("iter1")
        form.addRow("評估標籤 (--tag)：", self.edit_eval_tag)

        self.chk_compare_base = QCheckBox("與 Baseline 進行差異比對 (--compare-baseline)")
        self.chk_compare_base.setChecked(True)
        form.addRow(self.chk_compare_base)

        img_row = QHBoxLayout()
        self.edit_offline_img = QLineEdit()
        self.edit_offline_img.setPlaceholderText(
            "留空則透過 ADB / qtiqmmfsrc 在開發板拍圖；或選擇本機圖檔離線評估"
        )
        btn_browse_img = QPushButton("選擇本機影像")
        btn_browse_img.clicked.connect(self._on_browse_eval_image)
        img_row.addWidget(self.edit_offline_img, stretch=1)
        img_row.addWidget(btn_browse_img)
        form.addRow("離線影像（可選）：", img_row)

        eval_btns = QHBoxLayout()
        self.btn_eval_baseline = QPushButton("建立 Baseline (eval --tag baseline)")
        self.btn_eval_run = QPushButton("執行畫質評估 (eval)")
        self.btn_eval_baseline.clicked.connect(self._on_eval_baseline_clicked)
        self.btn_eval_run.clicked.connect(self._on_eval_clicked)
        eval_btns.addWidget(self.btn_eval_baseline)
        eval_btns.addWidget(self.btn_eval_run)
        form.addRow(eval_btns)

        self.lbl_eval_result = QLabel("SNR：— | MTF50：— | Baseline 比對：—")
        self.lbl_eval_result.setWordWrap(True)
        form.addRow("最新評估結果：", self.lbl_eval_result)
        layout.addWidget(eval_box)

        rb_box = QGroupBox("備份管理與緊急還原 (rollback)")
        rb_layout = QHBoxLayout(rb_box)
        rb_layout.addWidget(QLabel("備份版本："))
        self.combo_backups = QComboBox()
        rb_layout.addWidget(self.combo_backups, stretch=1)

        btn_refresh_bak = QPushButton("重新整理")
        btn_refresh_bak.clicked.connect(self._refresh_backups)
        rb_layout.addWidget(btn_refresh_bak)

        self.btn_rollback_sel = QPushButton("還原選定備份")
        self.btn_rollback_sel.clicked.connect(self._on_rollback_selected)
        rb_layout.addWidget(self.btn_rollback_sel)

        self.btn_rollback_base = QPushButton("緊急還原至 Baseline")
        self.btn_rollback_base.setObjectName("dangerBtn")
        self.btn_rollback_base.clicked.connect(self._on_rollback_baseline)
        rb_layout.addWidget(self.btn_rollback_base)

        layout.addWidget(rb_box)
        layout.addStretch(1)

        self.tabs.addTab(tab, "評估與備份還原")

    # ---- Tab 4: Config & Device ----
    def _build_config_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        cfg_box = QGroupBox("全域設定 (config.yaml)")
        form = QFormLayout(cfg_box)

        self.cfg_parser_bin = QLineEdit()
        self.cfg_proj_dir = QLineEdit()
        self.cfg_sensor_bin = QLineEdit()
        self.cfg_cam_lib = QLineEdit()
        self.cfg_service = QLineEdit()
        self.cfg_warmup = QSpinBox()
        self.cfg_warmup.setRange(1, 120)

        form.addRow("ParameterParser 路徑：", self.cfg_parser_bin)
        form.addRow("Chromatix 專案目錄：", self.cfg_proj_dir)
        form.addRow("Sensor .bin 檔名：", self.cfg_sensor_bin)
        form.addRow("目標板 Camera 路徑：", self.cfg_cam_lib)
        form.addRow("Yocto 服務名稱：", self.cfg_service)
        form.addRow("拍圖跳過幀數 (Warmup)：", self.cfg_warmup)

        btn_row = QHBoxLayout()
        btn_save_cfg = QPushButton("儲存 config.yaml")
        btn_save_cfg.clicked.connect(self._on_save_config)
        btn_check_adb = QPushButton("檢查 ADB 與 qmmf-server 狀態")
        btn_check_adb.clicked.connect(self._on_check_device_status)
        btn_row.addWidget(btn_save_cfg)
        btn_row.addWidget(btn_check_adb)
        form.addRow(btn_row)

        self.lbl_device_status = QLabel("裝置狀態：尚未檢查")
        self.lbl_device_status.setWordWrap(True)
        form.addRow("QCS6490 狀態：", self.lbl_device_status)

        layout.addWidget(cfg_box)
        layout.addStretch(1)
        self.tabs.addTab(tab, "環境設定與裝置")

    # ---- Data Population ----
    def _populate_modules(self) -> None:
        for combo in (self.combo_module, self.opt_module):
            combo.blockSignals(True)
            combo.clear()
            for mod_id, profile in self.limits.modules.items():
                combo.addItem(f"{mod_id} — {profile.display_name}", userData=mod_id)
            combo.blockSignals(False)
        if self.limits.modules:
            self._on_tune_module_changed(0)
            self._on_opt_module_changed(0)

    def _on_tune_module_changed(self, _index: int) -> None:
        mod_id = str(self.combo_module.currentData() or "")
        profile = self.limits.modules.get(mod_id)
        self.combo_param.blockSignals(True)
        self.combo_param.clear()
        if profile is not None:
            for p_name in profile.params:
                self.combo_param.addItem(p_name, userData=p_name)
        self.combo_param.blockSignals(False)
        self._on_tune_param_changed(0)

    def _on_tune_param_changed(self, _index: int) -> None:
        mod_id = str(self.combo_module.currentData() or "")
        p_name = str(self.combo_param.currentData() or "")
        profile = self.limits.modules.get(mod_id)
        if profile is None or p_name not in profile.params:
            return
        lim = profile.params[p_name]
        self.lbl_param_info.setText(
            f"範圍 [{lim.min_val:g}, {lim.max_val:g}] | 步進 {lim.step:g} | "
            f"預設 {lim.default:g} | Trigger={profile.trigger_type}\n{lim.description}"
        )
        self.spin_value.setRange(lim.min_val, lim.max_val)
        self.spin_value.setSingleStep(lim.step)
        self.spin_value.setValue(lim.default)

    def _on_opt_module_changed(self, _index: int) -> None:
        mod_id = str(self.opt_module.currentData() or "")
        profile = self.limits.modules.get(mod_id)
        self.opt_param.blockSignals(True)
        self.opt_param.clear()
        if profile is not None:
            for p_name in profile.params:
                self.opt_param.addItem(p_name, userData=p_name)
        self.opt_param.blockSignals(False)
        self._on_opt_param_changed(0)

    def _on_opt_param_changed(self, _index: int) -> None:
        mod_id = str(self.opt_module.currentData() or "")
        p_name = str(self.opt_param.currentData() or "")
        profile = self.limits.modules.get(mod_id)
        if profile is None or p_name not in profile.params:
            return
        lim = profile.params[p_name]
        self.opt_start.setRange(lim.min_val, lim.max_val)
        self.opt_stop.setRange(lim.min_val, lim.max_val)
        self.opt_start.setValue(lim.min_val)
        self.opt_stop.setValue(lim.max_val)
        self.opt_step.setValue(lim.step)

    def _sync_config_fields(self) -> None:
        self.cfg_parser_bin.setText(str(self.config.host.parameter_parser_bin))
        self.cfg_proj_dir.setText(str(self.config.host.chromatix_project_dir))
        self.cfg_sensor_bin.setText(self.config.target.sensor_bin_name)
        self.cfg_cam_lib.setText(self.config.target.camera_lib_path)
        self.cfg_service.setText(self.config.target.service_name)
        self.cfg_warmup.setValue(self.config.target.warmup_frames)

    def _refresh_backups(self) -> None:
        editor = ChromatixXMLEditor(
            self.config.host.chromatix_project_dir,
            self.config.host.backup_dir,
            self.limits,
        )
        self.combo_backups.clear()
        snaps = editor.list_backups()
        if not snaps:
            self.combo_backups.addItem("（尚無備份）", userData="")
        else:
            for snap in snaps:
                self.combo_backups.addItem(snap, userData=snap)

    # ---- Background CLI Dispatch ----
    def _run_cli(self, args: list[str], on_done: Any) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            QMessageBox.information(self, "提示", "已有任務正在執行中，請稍候完成。")
            return
        self._log("CMD", f"iq_cli.py {' '.join(args)}")
        self.statusBar().showMessage(f"執行中：iq_cli.py {' '.join(args[:3])} ...")
        self._set_actions_enabled(False)

        worker = CLIRunnerThread(self.cli_script, self.config_path, args, parent=self)

        def _finished(rc: int, parsed: Any, raw: str) -> None:
            self._set_actions_enabled(True)
            self._active_worker = None
            if rc != 0:
                self._log("ERR", raw or f"指令失敗 (exit={rc})")
                self.statusBar().showMessage(f"執行失敗 (exit={rc})")
            else:
                self._log("OK", raw if len(raw) < 300 else f"執行成功（{len(raw)} chars）")
                self.statusBar().showMessage("執行完成")
            on_done(rc, parsed, raw)

        worker.completed.connect(_finished)
        self._active_worker = worker
        worker.start()

    def _set_actions_enabled(self, enabled: bool) -> None:
        for btn in (
            self.btn_inspect,
            self.btn_set_only,
            self.btn_set_apply,
            self.btn_build,
            self.btn_deploy,
            self.btn_run_opt,
            self.btn_eval_baseline,
            self.btn_eval_run,
            self.btn_rollback_sel,
            self.btn_rollback_base,
        ):
            btn.setEnabled(enabled)

    def _log(self, tag: str, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_output.appendPlainText(f"[{ts}] [{tag}] {msg}")

    # ---- Action Handlers ----
    def _trigger_flag(self, mod_id: str) -> str:
        profile = self.limits.modules.get(mod_id)
        return "--lux" if (profile and profile.trigger_type == "lux") else "--gain"

    def _on_inspect_clicked(self) -> None:
        mod_id = str(self.combo_module.currentData() or "")
        trig = self.edit_trigger.text().strip()
        args = ["inspect", "--module", mod_id, "--json"]
        if trig:
            args.extend([self._trigger_flag(mod_id), trig])

        def _done(rc: int, parsed: Any, _raw: str) -> None:
            if rc != 0 or not isinstance(parsed, dict):
                return
            rows: list[tuple[str, str, str]] = []
            for entry in parsed.get("entries", []):
                rng = str(entry.get("range", ""))
                for k, v in (entry.get("values") or {}).items():
                    rows.append((rng, str(k), str(v)))
            self.inspect_table.setRowCount(len(rows))
            for r, (rng, k, v) in enumerate(rows):
                self.inspect_table.setItem(r, 0, QTableWidgetItem(rng))
                self.inspect_table.setItem(r, 1, QTableWidgetItem(k))
                self.inspect_table.setItem(r, 2, QTableWidgetItem(v))

        self._run_cli(args, _done)

    def _on_set_clicked(self, *, apply_now: bool) -> None:
        mod_id = str(self.combo_module.currentData() or "")
        p_name = str(self.combo_param.currentData() or "")
        trig = self.edit_trigger.text().strip()
        val = self.spin_value.value()
        args = [
            "set",
            "--module",
            mod_id,
            self._trigger_flag(mod_id),
            trig,
            "--param",
            f"{p_name}={val:g}",
            "--json",
        ]
        if apply_now:
            args.append("--apply")

        def _done(rc: int, _parsed: Any, _raw: str) -> None:
            if rc == 0:
                self._refresh_backups()

        self._run_cli(args, _done)

    def _on_build_clicked(self) -> None:
        mod_id = str(self.combo_module.currentData() or "")
        args = ["build", "--json"]
        if mod_id:
            args.extend(["--module", mod_id])
        self._run_cli(args, lambda *_a: None)

    def _on_deploy_clicked(self) -> None:
        self._run_cli(["deploy", "--json"], lambda *_a: None)

    def _on_optimize_clicked(self) -> None:
        mod_id = str(self.opt_module.currentData() or "")
        p_name = str(self.opt_param.currentData() or "")
        trig = self.opt_trigger.text().strip()
        rng = f"{self.opt_start.value():g}:{self.opt_stop.value():g}:{self.opt_step.value():g}"
        args = [
            "optimize",
            "--module",
            mod_id,
            self._trigger_flag(mod_id),
            trig,
            "--param",
            p_name,
            "--range",
            rng,
            "--target-snr",
            f"{self.opt_target_snr.value():g}",
            "--min-mtf",
            f"{self.opt_min_mtf.value():g}",
            "--json",
        ]

        def _done(rc: int, parsed: Any, _raw: str) -> None:
            self._refresh_backups()
            if rc != 0 or not isinstance(parsed, dict):
                return
            iters = parsed.get("iterations", [])
            self.opt_table.setRowCount(len(iters))
            for r, it in enumerate(iters):
                vals = [
                    str(it.get("iter", "")),
                    f"{it.get('value', 0):g}",
                    f"{it.get('snr_db', 0):.2f}",
                    f"{it.get('mtf50_cy_px', 0):.4f}",
                    str(it.get("status", "")),
                ]
                for c, txt in enumerate(vals):
                    self.opt_table.setItem(r, c, QTableWidgetItem(txt))

        self._run_cli(args, _done)

    def _on_browse_eval_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "選擇測試影像",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.yuv);;All Files (*)",
        )
        if path:
            self.edit_offline_img.setText(path)

    def _run_eval(self, tag: str, compare: bool) -> None:
        args = ["eval", "--tag", tag, "--json"]
        if compare:
            args.append("--compare-baseline")
        img = self.edit_offline_img.text().strip()
        if img:
            args.extend(["--image", img])

        def _done(rc: int, parsed: Any, _raw: str) -> None:
            if rc != 0 or not isinstance(parsed, dict):
                return
            txt = (
                f"Tag={parsed.get('tag')} | SNR={parsed.get('snr_db'):.2f} dB | "
                f"MTF50={parsed.get('mtf50_cy_px'):.4f} cy/px"
            )
            if parsed.get("snr_delta_db") is not None:
                txt += (
                    f" | ΔSNR={parsed.get('snr_delta_db'):+.2f} dB"
                    f" | ΔMTF50={parsed.get('mtf_delta_pct'):+.1f}%"
                )
            if parsed.get("over_smoothed"):
                txt += "  ⚠️ [過度塗抹：MTF50 下降超過 15%]"
            self.lbl_eval_result.setText(txt)

        self._run_cli(args, _done)

    def _on_eval_baseline_clicked(self) -> None:
        self._run_eval("baseline", compare=False)

    def _on_eval_clicked(self) -> None:
        tag = self.edit_eval_tag.text().strip() or "eval_iter"
        self._run_eval(tag, compare=self.chk_compare_base.isChecked())

    def _on_rollback_selected(self) -> None:
        snap = str(self.combo_backups.currentData() or "")
        if not snap:
            QMessageBox.information(self, "提示", "目前沒有可還原的備份版本。")
            return
        self._run_cli(["rollback", "--snapshot", snap, "--json"], lambda *_a: None)

    def _on_rollback_baseline(self) -> None:
        ans = QMessageBox.warning(
            self,
            "確認還原 Baseline",
            "確定要還原所有 XML 至初始 Baseline 備份嗎？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._run_cli(["rollback", "--to-baseline", "--json"], lambda *_a: None)

    def _on_save_config(self) -> None:
        raw: dict[str, Any] = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
        raw.setdefault("host", {})["parameter_parser_bin"] = self.cfg_parser_bin.text().strip()
        raw["host"]["chromatix_project_dir"] = self.cfg_proj_dir.text().strip()
        raw.setdefault("target", {})["sensor_bin_name"] = self.cfg_sensor_bin.text().strip()
        raw["target"]["camera_lib_path"] = self.cfg_cam_lib.text().strip()
        raw["target"]["service_name"] = self.cfg_service.text().strip()
        raw["target"]["warmup_frames"] = int(self.cfg_warmup.value())
        self.config_path.write_text(
            yaml.safe_dump(raw, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        self.config = load_config(self.config_path)
        self._log("SYS", f"已儲存設定檔：{self.config_path}")

    def _on_check_device_status(self) -> None:
        adb = YoctoADBBridge(self.config)
        try:
            devices = adb.list_devices()
            if not devices:
                self.lbl_device_status.setText("未偵測到 ADB 裝置（請確認 USB Type-C 連線）")
                return
            active, status_txt = adb.check_service_status()
            self.lbl_device_status.setText(
                f"ADB 裝置：{', '.join(devices)} | {self.config.target.service_name}：{status_txt} "
                f"({'正常' if active else '異常'})"
            )
        except ADBBridgeError as exc:
            self.lbl_device_status.setText(f"檢查失敗：{exc}")
