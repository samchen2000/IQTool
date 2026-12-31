"""Metrics & Analysis panel (Histogram, PSNR/SSIM/Laplacian, ColorChecker per-patch editor, MTF/SFR + unit switch, 5-zone Uniformity)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from iq_ap.core.metrics.base import MetricResult
from iq_ap.core.metrics.distortion import CHART_TYPE_LABELS
from iq_ap.core.metrics.mtf_sfr import FrequencyUnit, convert_sfr_frequency
from iq_ap.core.roi import SFR_ROI_COLORS, SNRROI, ColorCheckerROI, PatchROI, UniformityROI

pg.setConfigOptions(antialias=True)


class MetricsPanel(QWidget):
    """Tabbed IQ analysis panel backed by pyqtgraph and QTableWidget."""

    compute_requested = Signal()
    export_report_requested = Signal()
    cc_patch_edited = Signal(int, float, float, float, float)  # patch_id, cx, cy, w, h
    cc_patch_selected = Signal(int)  # patch_id 1..24
    cc_reset_overrides_requested = Signal()
    uniformity_roi_edited = Signal(object)  # UniformityROI
    snr_patch_edited = Signal(int, float, float, float, float)  # patch_id 19..24, cx, cy, w, h
    snr_patch_selected = Signal(int)  # patch_id 19..24
    snr_reset_overrides_requested = Signal()
    distortion_chart_type_changed = Signal(str)  # "checkerboard" | "dot_grid" | "grid"
    sfr_count_changed = Signal(int)  # 1..10

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_sfr_result: MetricResult | None = None
        self._sfr_active_ids: set[int] = set()
        self._cc_roi: ColorCheckerROI | None = None
        self._snr_roi: SNRROI | None = None
        self._suppress_cc = False
        self._suppress_uni = False
        self._suppress_snr = False
        self._suppress_sfr_count = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        title = QLabel("影像品質量化分析 (IQ Metrics)")
        title.setStyleSheet("font-weight: bold; font-size: 13px;")
        layout.addWidget(title)

        action_row = QHBoxLayout()
        self.btn_compute = QPushButton("計算量化指標")
        self.btn_export = QPushButton("匯出報告 (CSV / JSON)")
        action_row.addWidget(self.btn_compute)
        action_row.addWidget(self.btn_export)
        layout.addLayout(action_row)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, stretch=1)

        self._build_general_tab()
        self._build_colorchecker_tab()
        self._build_mtf_tab()
        self._build_uniformity_tab()
        self._build_snr_tab()
        self._build_distortion_tab()

        self.btn_compute.clicked.connect(self.compute_requested.emit)
        self.btn_export.clicked.connect(self.export_report_requested.emit)

    # ---- Tab 1: Histogram & General Metrics ----
    def _build_general_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        self.hist_plot = pg.PlotWidget(title="RGB / Luminance 直方圖")
        self.hist_plot.setBackground("#1e2024")
        self.hist_plot.setMinimumHeight(180)
        self.hist_plot.showGrid(x=True, y=True, alpha=0.25)
        self.hist_plot.setXRange(0, 255)
        self._curve_r = self.hist_plot.plot(pen=pg.mkPen("#ff5555", width=1.4))
        self._curve_g = self.hist_plot.plot(pen=pg.mkPen("#50fa7b", width=1.4))
        self._curve_b = self.hist_plot.plot(pen=pg.mkPen("#66aaff", width=1.4))
        self._curve_y = self.hist_plot.plot(pen=pg.mkPen("#f8f8f2", width=1.8))
        v.addWidget(self.hist_plot)

        self.hist_stats_label = QLabel("亮度均值：— | 標準差：— | 暗部裁切：— | 亮部裁切：—")
        v.addWidget(self.hist_stats_label)

        box = QGroupBox("基礎指標 (PSNR / SSIM / Laplacian)")
        form = QFormLayout(box)
        self.lbl_psnr = QLabel("—")
        self.lbl_ssim = QLabel("—")
        self.lbl_lap = QLabel("—")
        form.addRow("PSNR (dB)：", self.lbl_psnr)
        form.addRow("SSIM：", self.lbl_ssim)
        form.addRow("Laplacian 銳利度 (Var)：", self.lbl_lap)
        v.addWidget(box)
        v.addStretch(1)

        self.tabs.addTab(tab, "基礎 & 直方圖")

    # ---- Tab 2: ColorChecker (Per-patch ROI Editor + 24-Patch Table) ----
    def _build_colorchecker_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        self.lbl_cc_summary = QLabel("尚未計算 ColorChecker 指標")
        self.lbl_cc_summary.setWordWrap(True)
        v.addWidget(self.lbl_cc_summary)

        editor_box = QGroupBox("單一色塊 ROI 位置與大小微調 (Patch 1~24)")
        grid = QFormLayout(editor_box)

        self.spin_patch_id = QSpinBox()
        self.spin_patch_id.setRange(1, 24)
        self.spin_patch_id.valueChanged.connect(self._on_patch_id_changed)

        pos_row = QHBoxLayout()
        self.spin_patch_cx = QDoubleSpinBox()
        self.spin_patch_cx.setRange(0.0, 20000.0)
        self.spin_patch_cx.setDecimals(1)
        self.spin_patch_cy = QDoubleSpinBox()
        self.spin_patch_cy.setRange(0.0, 20000.0)
        self.spin_patch_cy.setDecimals(1)
        pos_row.addWidget(QLabel("X:"))
        pos_row.addWidget(self.spin_patch_cx)
        pos_row.addWidget(QLabel("Y:"))
        pos_row.addWidget(self.spin_patch_cy)

        size_row = QHBoxLayout()
        self.spin_patch_w = QDoubleSpinBox()
        self.spin_patch_w.setRange(2.0, 5000.0)
        self.spin_patch_w.setDecimals(1)
        self.spin_patch_h = QDoubleSpinBox()
        self.spin_patch_h.setRange(2.0, 5000.0)
        self.spin_patch_h.setDecimals(1)
        size_row.addWidget(QLabel("寬 W:"))
        size_row.addWidget(self.spin_patch_w)
        size_row.addWidget(QLabel("高 H:"))
        size_row.addWidget(self.spin_patch_h)

        btn_row = QHBoxLayout()
        self.btn_apply_patch = QPushButton("套用至此色塊")
        self.btn_reset_patches = QPushButton("重置全部依四角點對齊")
        btn_row.addWidget(self.btn_apply_patch)
        btn_row.addWidget(self.btn_reset_patches)

        grid.addRow("色塊編號：", self.spin_patch_id)
        grid.addRow("中心位置：", pos_row)
        grid.addRow("框選大小：", size_row)
        grid.addRow(btn_row)
        v.addWidget(editor_box)

        self.btn_apply_patch.clicked.connect(self._emit_patch_edit)
        self.btn_reset_patches.clicked.connect(self.cc_reset_overrides_requested.emit)

        self.cc_table = QTableWidget(0, 6)
        self.cc_table.setHorizontalHeaderLabels(
            ["#", "名稱", "量測 RGB", "標準 RGB", "ΔE00", "ΔCab"]
        )
        self.cc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.cc_table, stretch=1)

        self.tabs.addTab(tab, "ColorChecker")

    # ---- Tab 3: MTF (SFR) Curve + MTF50/30/20 + Unit Switch ----
    def _build_mtf_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        count_row = QHBoxLayout()
        count_row.addWidget(QLabel("斜邊框數量 (1~10)："))
        self.spin_sfr_count = QSpinBox()
        self.spin_sfr_count.setRange(1, 10)
        self.spin_sfr_count.setValue(1)
        self.spin_sfr_count.valueChanged.connect(self._on_sfr_count_spin_changed)
        count_row.addWidget(self.spin_sfr_count)
        count_row.addStretch(1)
        v.addLayout(count_row)

        unit_row = QHBoxLayout()
        unit_row.addWidget(QLabel("頻率單位："))
        self.combo_sfr_unit = QComboBox()
        self.combo_sfr_unit.addItems(["cy/px", "LW/PH", "lp/mm"])
        self.combo_sfr_unit.currentTextChanged.connect(self._refresh_sfr_display)
        unit_row.addWidget(self.combo_sfr_unit)

        unit_row.addWidget(QLabel("Pixel Pitch (μm)："))
        self.spin_pixel_pitch = QDoubleSpinBox()
        self.spin_pixel_pitch.setRange(0.1, 100.0)
        self.spin_pixel_pitch.setSingleStep(0.1)
        self.spin_pixel_pitch.setDecimals(2)
        self.spin_pixel_pitch.setValue(2.0)
        self.spin_pixel_pitch.valueChanged.connect(self._refresh_sfr_display)
        unit_row.addWidget(self.spin_pixel_pitch)
        v.addLayout(unit_row)

        self.sfr_plot = pg.PlotWidget(title="MTF (SFR) 曲線")
        self.sfr_plot.setBackground("#1e2024")
        self.sfr_plot.setMinimumHeight(200)
        self.sfr_plot.showGrid(x=True, y=True, alpha=0.3)
        self.sfr_plot.setLabel("left", "MTF (Normalized)")
        self.sfr_plot.setLabel("bottom", "Spatial Frequency (cy/px)")
        self.sfr_plot.setYRange(0.0, 1.1)
        self._sfr_legend = self.sfr_plot.addLegend(offset=(10, 10))
        self._sfr_curves: dict[int, pg.PlotDataItem] = {}
        for rid in range(1, 11):
            color = SFR_ROI_COLORS[(rid - 1) % len(SFR_ROI_COLORS)]
            curve = self.sfr_plot.plot(
                pen=pg.mkPen(color, width=2.0),
            )
            curve.setVisible(False)
            self._sfr_curves[rid] = curve
        self._sfr_curve = self._sfr_curves[1]
        v.addWidget(self.sfr_plot)

        cb_box = QGroupBox("曲線顯示勾選")
        cb_grid = QGridLayout(cb_box)
        cb_grid.setContentsMargins(6, 4, 6, 4)
        cb_grid.setHorizontalSpacing(8)
        cb_grid.setVerticalSpacing(4)
        self.sfr_curve_checkboxes: dict[int, QCheckBox] = {}
        for rid in range(1, 11):
            color = SFR_ROI_COLORS[(rid - 1) % len(SFR_ROI_COLORS)]
            cb = QCheckBox(f"#{rid}")
            cb.setChecked(True)
            cb.setStyleSheet(f"color: {color}; font-weight: bold;")
            cb.toggled.connect(self._apply_sfr_curve_visibility)
            cb.setVisible(rid <= 1)
            row = (rid - 1) // 5
            col = (rid - 1) % 5
            cb_grid.addWidget(cb, row, col)
            self.sfr_curve_checkboxes[rid] = cb
        v.addWidget(cb_box)

        sfr_box = QGroupBox("MTF 摘要（首個有效框）")
        form = QFormLayout(sfr_box)
        self.lbl_mtf50 = QLabel("—")
        self.lbl_mtf30 = QLabel("—")
        self.lbl_mtf20 = QLabel("—")
        self.lbl_mtf_nyq = QLabel("—")
        self.lbl_edge_angle = QLabel("—")
        form.addRow("MTF50：", self.lbl_mtf50)
        form.addRow("MTF30：", self.lbl_mtf30)
        form.addRow("MTF20：", self.lbl_mtf20)
        form.addRow("MTF @ Nyquist：", self.lbl_mtf_nyq)
        form.addRow("斜邊角度 (deg)：", self.lbl_edge_angle)
        v.addWidget(sfr_box)

        self.sfr_table = QTableWidget(0, 6)
        self.sfr_table.setHorizontalHeaderLabels(
            ["編號", "MTF50", "MTF30", "MTF20", "Nyquist", "角度"]
        )
        self.sfr_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.sfr_table, stretch=1)

        self.tabs.addTab(tab, "MTF (SFR)")

    # ---- Tab 4: 5-Zone Uniformity (Corner/Center & Min/Center) ----
    def _build_uniformity_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        cfg_row = QHBoxLayout()
        cfg_row.addWidget(QLabel("取樣框比例："))
        self.spin_uni_box = QDoubleSpinBox()
        self.spin_uni_box.setRange(0.02, 0.35)
        self.spin_uni_box.setDecimals(4)
        self.spin_uni_box.setSingleStep(0.01)
        self.spin_uni_box.setValue(round(1.0 / 6.0, 4))
        cfg_row.addWidget(self.spin_uni_box)

        cfg_row.addWidget(QLabel("邊距比例："))
        self.spin_uni_margin = QDoubleSpinBox()
        self.spin_uni_margin.setRange(0.00, 0.25)
        self.spin_uni_margin.setSingleStep(0.01)
        self.spin_uni_margin.setValue(0.05)
        cfg_row.addWidget(self.spin_uni_margin)
        v.addLayout(cfg_row)

        self.spin_uni_box.valueChanged.connect(self._emit_uniformity_roi)
        self.spin_uni_margin.valueChanged.connect(self._emit_uniformity_roi)

        summary_box = QGroupBox("均勻性摘要 (中心 + 四角 5 區)")
        form = QFormLayout(summary_box)
        self.lbl_uni_corner_avg = QLabel("—")
        self.lbl_uni_min_center = QLabel("—")
        self.lbl_uni_corners_detail = QLabel("—")
        self.lbl_uni_corners_detail.setWordWrap(True)
        form.addRow("Corner / Center (四角平均)：", self.lbl_uni_corner_avg)
        form.addRow("Min / Center (最低比中心)：", self.lbl_uni_min_center)
        form.addRow("各角 Corner / Center：", self.lbl_uni_corners_detail)
        v.addWidget(summary_box)

        self.uni_table = QTableWidget(0, 6)
        self.uni_table.setHorizontalHeaderLabels(
            ["區域", "亮度 Y", "對中心 %", "R/G", "B/G", "色偏 Max%"]
        )
        self.uni_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.uni_table, stretch=1)

        self.tabs.addTab(tab, "Uniformity 5區")

    # ---- Tab 5: SNR (ColorChecker #19-#24: R-SNR, G-SNR, B-SNR, Y-SNR) ----
    def _build_snr_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        self.lbl_snr_summary = QLabel("尚未計算 SNR 指標（#19~#24 灰階色塊）")
        self.lbl_snr_summary.setWordWrap(True)
        v.addWidget(self.lbl_snr_summary)

        self.snr_plot = pg.PlotWidget(title="Pixel SNR (dB): R, G, B, Y (Luminance; gray)")
        self.snr_plot.setBackground("#1e2024")
        self.snr_plot.setMinimumHeight(210)
        self.snr_plot.showGrid(x=True, y=True, alpha=0.3)
        self.snr_plot.setLabel("left", "SNR (dB) (20*log10(S/N))")
        self.snr_plot.setLabel("bottom", "Zone (Row 4; Z4 is middle gray)")
        self.snr_plot.setXRange(0.7, 6.3)
        self.snr_plot.getAxis("bottom").setTicks(
            [[(i, str(i)) for i in range(1, 7)]]
        )
        self.snr_plot.addLegend(offset=(10, 10))
        self._snr_curve_r = self.snr_plot.plot(
            name="R-SNR",
            pen=pg.mkPen("#ff3333", width=2.2, style=Qt.PenStyle.DotLine),
            symbol="d",
            symbolSize=9,
            symbolPen=pg.mkPen("#ff3333", width=1.5),
            symbolBrush=pg.mkBrush("#ff3333"),
        )
        self._snr_curve_g = self.snr_plot.plot(
            name="G-SNR",
            pen=pg.mkPen("#00dd33", width=2.2, style=Qt.PenStyle.DotLine),
            symbol="d",
            symbolSize=9,
            symbolPen=pg.mkPen("#00dd33", width=1.5),
            symbolBrush=pg.mkBrush("#00dd33"),
        )
        self._snr_curve_b = self.snr_plot.plot(
            name="B-SNR",
            pen=pg.mkPen("#3388ff", width=2.2, style=Qt.PenStyle.DotLine),
            symbol="d",
            symbolSize=9,
            symbolPen=pg.mkPen("#3388ff", width=1.5),
            symbolBrush=pg.mkBrush("#3388ff"),
        )
        self._snr_curve_y = self.snr_plot.plot(
            name="Y-SNR",
            pen=pg.mkPen("#b8bec8", width=2.2, style=Qt.PenStyle.DotLine),
            symbol="d",
            symbolSize=9,
            symbolPen=pg.mkPen("#b8bec8", width=1.5),
            symbolBrush=pg.mkBrush("#808690"),
        )
        v.addWidget(self.snr_plot)

        editor_box = QGroupBox("單一灰階色塊 ROI 位置與大小微調 (Patch #19~#24)")
        grid = QFormLayout(editor_box)

        self.spin_snr_patch_id = QSpinBox()
        self.spin_snr_patch_id.setRange(19, 24)
        self.spin_snr_patch_id.valueChanged.connect(self._on_snr_patch_id_changed)

        pos_row = QHBoxLayout()
        self.spin_snr_cx = QDoubleSpinBox()
        self.spin_snr_cx.setRange(0.0, 20000.0)
        self.spin_snr_cx.setDecimals(1)
        self.spin_snr_cy = QDoubleSpinBox()
        self.spin_snr_cy.setRange(0.0, 20000.0)
        self.spin_snr_cy.setDecimals(1)
        pos_row.addWidget(QLabel("X:"))
        pos_row.addWidget(self.spin_snr_cx)
        pos_row.addWidget(QLabel("Y:"))
        pos_row.addWidget(self.spin_snr_cy)

        size_row = QHBoxLayout()
        self.spin_snr_w = QDoubleSpinBox()
        self.spin_snr_w.setRange(2.0, 5000.0)
        self.spin_snr_w.setDecimals(1)
        self.spin_snr_h = QDoubleSpinBox()
        self.spin_snr_h.setRange(2.0, 5000.0)
        self.spin_snr_h.setDecimals(1)
        size_row.addWidget(QLabel("寬 W:"))
        size_row.addWidget(self.spin_snr_w)
        size_row.addWidget(QLabel("高 H:"))
        size_row.addWidget(self.spin_snr_h)

        btn_row = QHBoxLayout()
        self.btn_apply_snr_patch = QPushButton("套用至此色塊")
        self.btn_reset_snr_patches = QPushButton("重置 6 區依四角點對齊")
        btn_row.addWidget(self.btn_apply_snr_patch)
        btn_row.addWidget(self.btn_reset_snr_patches)

        grid.addRow("色塊編號：", self.spin_snr_patch_id)
        grid.addRow("中心位置：", pos_row)
        grid.addRow("框選大小：", size_row)
        grid.addRow(btn_row)
        v.addWidget(editor_box)

        self.btn_apply_snr_patch.clicked.connect(self._emit_snr_patch_edit)
        self.btn_reset_snr_patches.clicked.connect(self.snr_reset_overrides_requested.emit)

        self.snr_table = QTableWidget(0, 7)
        self.snr_table.setHorizontalHeaderLabels(
            ["Zone", "#", "名稱", "R-SNR", "G-SNR", "B-SNR", "Y-SNR"]
        )
        self.snr_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.snr_table, stretch=1)

        self.tabs.addTab(tab, "SNR")

    # ---- Tab 6: Distortion (%) (Optical & SMIA TV Distortion) ----
    def _build_distortion_tab(self) -> None:
        tab = QWidget()
        v = QVBoxLayout(tab)

        chart_row = QHBoxLayout()
        chart_row.addWidget(QLabel("測試圖類型："))
        self.combo_dist_chart = QComboBox()
        for key, label in CHART_TYPE_LABELS.items():
            self.combo_dist_chart.addItem(label, userData=key)
        self.combo_dist_chart.currentIndexChanged.connect(self._on_dist_chart_changed)
        chart_row.addWidget(self.combo_dist_chart, stretch=1)
        v.addLayout(chart_row)

        self.dist_plot = pg.PlotWidget(title="畸變比例圖表 (Optical Distortion % vs Field Height)")
        self.dist_plot.setBackground("#1e2024")
        self.dist_plot.setMinimumHeight(210)
        self.dist_plot.showGrid(x=True, y=True, alpha=0.3)
        self.dist_plot.setLabel("left", "Optical Distortion (%)")
        self.dist_plot.setLabel("bottom", "Normalized Field Height (%)")
        self.dist_plot.setXRange(0.0, 102.0)
        self.dist_plot.addLegend(offset=(10, 10))
        zero_line = pg.InfiniteLine(
            pos=0.0,
            angle=0,
            pen=pg.mkPen("#888888", width=1.2, style=Qt.PenStyle.DashLine),
        )
        self.dist_plot.addItem(zero_line)
        self._dist_scatter = self.dist_plot.plot(
            name="量測格點",
            pen=None,
            symbol="o",
            symbolSize=5,
            symbolPen=pg.mkPen("#b478ff", width=1.0),
            symbolBrush=pg.mkBrush("#b478ff88"),
        )
        self._dist_curve = self.dist_plot.plot(
            name="擬合畸變曲線",
            pen=pg.mkPen("#00e5ff", width=2.2),
        )
        v.addWidget(self.dist_plot)

        summary_box = QGroupBox("畸變率量測數據 (Optical & SMIA TV Distortion)")
        form = QFormLayout(summary_box)
        self.lbl_dist_max = QLabel("—")
        self.lbl_dist_min = QLabel("—")
        self.lbl_dist_smia = QLabel("—")
        self.lbl_dist_info = QLabel("請選擇測試圖類型並點擊「計算量化指標」")
        self.lbl_dist_info.setWordWrap(True)
        form.addRow("Maximum Optical Distortion (%)：", self.lbl_dist_max)
        form.addRow("Minimum Optical Distortion (%)：", self.lbl_dist_min)
        form.addRow("SMIA TV Distortion (%)：", self.lbl_dist_smia)
        form.addRow("偵測狀態：", self.lbl_dist_info)
        v.addWidget(summary_box)

        self.dist_table = QTableWidget(0, 4)
        self.dist_table.setHorizontalHeaderLabels(
            ["視場區間", "格點數", "量測均值 (%)", "擬合畸變 (%)"]
        )
        self.dist_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.dist_table, stretch=1)

        self.tabs.addTab(tab, "Distortion (%)")

    def _on_dist_chart_changed(self, index: int) -> None:
        chart_type = self.combo_dist_chart.itemData(index)
        if isinstance(chart_type, str):
            self.distortion_chart_type_changed.emit(chart_type)

    def _on_sfr_count_spin_changed(self, value: int) -> None:
        self._update_sfr_checkbox_visibility(value)
        if not self._suppress_sfr_count:
            self.sfr_count_changed.emit(int(value))

    def sync_sfr_count(self, count: int) -> None:
        """Update MTF (SFR) ROI count spinbox and checkboxes without emitting a signal."""
        n = max(1, min(10, int(count)))
        self._suppress_sfr_count = True
        self.spin_sfr_count.setValue(n)
        self._suppress_sfr_count = False
        self._update_sfr_checkbox_visibility(n)

    def _update_sfr_checkbox_visibility(self, count: int) -> None:
        n = max(1, min(10, int(count)))
        for rid, cb in self.sfr_curve_checkboxes.items():
            cb.setVisible(rid <= n)
        self._apply_sfr_curve_visibility()

    def _apply_sfr_curve_visibility(self) -> None:
        n = self.spin_sfr_count.value()
        self._sfr_legend.clear()
        for rid, curve in self._sfr_curves.items():
            cb = self.sfr_curve_checkboxes[rid]
            show = rid <= n and rid in self._sfr_active_ids and cb.isChecked()
            curve.setVisible(show)
            if show:
                self._sfr_legend.addItem(curve, f"#{rid}")

    # ---- Public Update Methods ----
    def update_histogram(self, hist: dict[str, Any]) -> None:
        xs = np.arange(len(hist["Y"]), dtype=np.float32)
        self._curve_r.setData(xs, hist["R"])
        self._curve_g.setData(xs, hist["G"])
        self._curve_b.setData(xs, hist["B"])
        self._curve_y.setData(xs, hist["Y"])
        self.hist_stats_label.setText(
            f"亮度均值：{hist['mean_luma']:.3f} | 標準差：{hist['std_luma']:.3f} | "
            f"暗部裁切：{hist['clipped_black_pct']:.2f}% | 亮部裁切：{hist['clipped_white_pct']:.2f}%"
        )

    def sync_colorchecker_roi(
        self, cc_roi: ColorCheckerROI | None, selected_patch_id: int | None = None
    ) -> None:
        self._cc_roi = cc_roi
        if cc_roi is None:
            return
        pid = selected_patch_id if selected_patch_id is not None else self.spin_patch_id.value()
        pid = max(1, min(24, pid))
        self._populate_patch_spinboxes(cc_roi.patches[pid - 1])

    def _populate_patch_spinboxes(self, patch: PatchROI) -> None:
        self._suppress_cc = True
        self.spin_patch_id.setValue(patch.patch_id)
        self.spin_patch_cx.setValue(patch.cx)
        self.spin_patch_cy.setValue(patch.cy)
        self.spin_patch_w.setValue(patch.width)
        self.spin_patch_h.setValue(patch.height)
        self._suppress_cc = False

    def _on_patch_id_changed(self, pid: int) -> None:
        if self._suppress_cc or self._cc_roi is None:
            return
        self._populate_patch_spinboxes(self._cc_roi.patches[pid - 1])
        self.cc_patch_selected.emit(pid)

    def _emit_patch_edit(self) -> None:
        self.cc_patch_edited.emit(
            self.spin_patch_id.value(),
            self.spin_patch_cx.value(),
            self.spin_patch_cy.value(),
            self.spin_patch_w.value(),
            self.spin_patch_h.value(),
        )

    def _emit_uniformity_roi(self) -> None:
        if self._suppress_uni:
            return
        self.uniformity_roi_edited.emit(
            UniformityROI(
                box_ratio=self.spin_uni_box.value(),
                margin_ratio=self.spin_uni_margin.value(),
            )
        )

    def sync_snr_roi(
        self, snr_roi: SNRROI | None, selected_patch_id: int | None = None
    ) -> None:
        self._snr_roi = snr_roi
        if snr_roi is None:
            return
        pid = selected_patch_id if selected_patch_id is not None else self.spin_snr_patch_id.value()
        pid = max(19, min(24, pid))
        self._populate_snr_spinboxes(snr_roi.patches[pid - 19])

    def _populate_snr_spinboxes(self, patch: PatchROI) -> None:
        self._suppress_snr = True
        self.spin_snr_patch_id.setValue(patch.patch_id)
        self.spin_snr_cx.setValue(patch.cx)
        self.spin_snr_cy.setValue(patch.cy)
        self.spin_snr_w.setValue(patch.width)
        self.spin_snr_h.setValue(patch.height)
        self._suppress_snr = False

    def _on_snr_patch_id_changed(self, pid: int) -> None:
        if self._suppress_snr or self._snr_roi is None:
            return
        self._populate_snr_spinboxes(self._snr_roi.patches[pid - 19])
        self.snr_patch_selected.emit(pid)

    def _emit_snr_patch_edit(self) -> None:
        self.snr_patch_edited.emit(
            self.spin_snr_patch_id.value(),
            self.spin_snr_cx.value(),
            self.spin_snr_cy.value(),
            self.spin_snr_w.value(),
            self.spin_snr_h.value(),
        )

    def update_metrics(self, results: dict[str, MetricResult]) -> None:
        if "psnr" in results:
            v = results["psnr"].summary.get("psnr_db", float("nan"))
            self.lbl_psnr.setText("∞ (完全相同)" if math.isinf(v) else f"{v:.3f} dB")
        if "ssim" in results:
            v = results["ssim"].summary.get("ssim", float("nan"))
            self.lbl_ssim.setText(f"{v:.5f}")
        if "laplacian" in results:
            v = results["laplacian"].summary.get("laplacian_var", float("nan"))
            self.lbl_lap.setText(f"{v:.2f}")

        if "colorchecker" in results:
            cc = results["colorchecker"]
            s = cc.summary
            self.lbl_cc_summary.setText(
                f"平均 ΔE00：{s['mean_delta_e_00']:.2f} | 最大 ΔE00：{s['max_delta_e_00']:.2f} | "
                f"平均 ΔCab：{s['mean_delta_c_ab']:.2f} | 灰階白平衡誤差：{s['wb_neutral_chroma_err']:.2f} | "
                f"飽和度：{s['saturation_pct']:.1f}%"
            )
            rows = cc.tables.get("patches", [])
            self.cc_table.setRowCount(len(rows))
            for r_idx, row in enumerate(rows):
                pid_str = f"{row['patch_id']}*" if row.get("overridden") else str(row["patch_id"])
                vals = [
                    pid_str,
                    str(row["name"]),
                    f"{row['meas_r']:.0f},{row['meas_g']:.0f},{row['meas_b']:.0f}",
                    f"{row['ref_r']},{row['ref_g']},{row['ref_b']}",
                    f"{row['delta_e_00']:.2f}",
                    f"{row['delta_c_ab']:.2f}",
                ]
                for c_idx, text in enumerate(vals):
                    self.cc_table.setItem(r_idx, c_idx, QTableWidgetItem(text))

        if "mtf_sfr" in results:
            self._last_sfr_result = results["mtf_sfr"]
            self._refresh_sfr_display()

        if "uniformity" in results:
            u = results["uniformity"]
            s = u.summary
            self.lbl_uni_corner_avg.setText(f"{s['corner_to_center_avg_pct']:.2f}%")
            self.lbl_uni_min_center.setText(f"{s['min_to_center_pct']:.2f}%")
            self.lbl_uni_corners_detail.setText(
                f"TL: {s['corner_tl_to_center_pct']:.2f}% | TR: {s['corner_tr_to_center_pct']:.2f}% | "
                f"BL: {s['corner_bl_to_center_pct']:.2f}% | BR: {s['corner_br_to_center_pct']:.2f}%"
            )
            rows = u.tables.get("zones", [])
            self.uni_table.setRowCount(len(rows))
            for r_idx, row in enumerate(rows):
                max_shift = max(abs(float(row["rg_shift_pct"])), abs(float(row["bg_shift_pct"])))
                vals = [
                    str(row["zone"]),
                    f"{row['luma']:.4f}",
                    f"{row['ratio_to_center_pct']:.2f}%",
                    f"{row['rg_ratio']:.3f}",
                    f"{row['bg_ratio']:.3f}",
                    f"{max_shift:.2f}%",
                ]
                for c_idx, text in enumerate(vals):
                    self.uni_table.setItem(r_idx, c_idx, QTableWidgetItem(text))

        if "snr" in results:
            snr = results["snr"]
            s = snr.summary
            total_px = int(snr.metadata.get("total_pixels", s.get("total_pixels", 0)))
            self.lbl_snr_summary.setText(
                f"(20*log10(pixel Si/Ni); patch i) | "
                f"SNR_BW (dB; RGBY) = {s['snr_bw_r_db']:.1f}  {s['snr_bw_g_db']:.1f}  "
                f"{s['snr_bw_b_db']:.1f}  {s['snr_bw_y_db']:.1f}"
            )
            self.snr_plot.setLabel(
                "bottom", f"Zone (Row 4; Z4 is middle gray; {total_px} pixels total)"
            )
            zr, vr = snr.curves.get("r_snr", ([], []))
            zg, vg = snr.curves.get("g_snr", ([], []))
            zb, vb = snr.curves.get("b_snr", ([], []))
            zy, vy = snr.curves.get("y_snr", ([], []))
            self._snr_curve_r.setData(zr, vr)
            self._snr_curve_g.setData(zg, vg)
            self._snr_curve_b.setData(zb, vb)
            self._snr_curve_y.setData(zy, vy)

            rows = snr.tables.get("patches", [])
            self.snr_table.setRowCount(len(rows))
            for r_idx, row in enumerate(rows):
                pid_str = f"#{row['patch_id']}*" if row.get("overridden") else f"#{row['patch_id']}"
                vals = [
                    str(row["zone"]),
                    pid_str,
                    str(row["name"]),
                    f"{row['r_snr_db']:.2f}",
                    f"{row['g_snr_db']:.2f}",
                    f"{row['b_snr_db']:.2f}",
                    f"{row['y_snr_db']:.2f}",
                ]
                for c_idx, text in enumerate(vals):
                    self.snr_table.setItem(r_idx, c_idx, QTableWidgetItem(text))

        if "distortion" in results:
            self._update_distortion_display(results["distortion"])

    def _update_distortion_display(self, res: MetricResult) -> None:
        if "error" in res.metadata:
            err = str(res.metadata["error"])
            self.lbl_dist_max.setText("—")
            self.lbl_dist_min.setText("—")
            self.lbl_dist_smia.setText("—")
            self.lbl_dist_info.setText(f"無法計算：{err}")
            self._dist_scatter.setData([], [])
            self._dist_curve.setData([], [])
            self.dist_table.setRowCount(0)
            return

        s = res.summary
        self.lbl_dist_max.setText(f"{s['max_optical_distortion_pct']:+.3f} %")
        self.lbl_dist_min.setText(f"{s['min_optical_distortion_pct']:+.3f} %")
        self.lbl_dist_smia.setText(f"{s['smia_tv_distortion_pct']:+.3f} %")
        chart_label = str(res.metadata.get("chart_label", ""))
        cols = int(res.metadata.get("grid_cols", 0))
        rows = int(res.metadata.get("grid_rows", 0))
        pts = int(s.get("detected_points", 0))
        self.lbl_dist_info.setText(f"{chart_label} | 偵測 {pts} 格點 ({cols}×{rows})")

        mx, my = res.curves.get("distortion_measured", ([], []))
        fx, fy = res.curves.get("distortion_fit", ([], []))
        self._dist_scatter.setData(mx, my)
        self._dist_curve.setData(fx, fy)

        table_rows = res.tables.get("radial_profile", [])
        self.dist_table.setRowCount(len(table_rows))
        for r_idx, row in enumerate(table_rows):
            vals = [
                str(row["zone"]),
                str(row["count"]),
                f"{row['mean_distortion_pct']:+.3f}%",
                f"{row['fit_distortion_pct']:+.3f}%",
            ]
            for c_idx, text in enumerate(vals):
                self.dist_table.setItem(r_idx, c_idx, QTableWidgetItem(text))

    def _refresh_sfr_display(self) -> None:
        res = self._last_sfr_result
        if res is None:
            return
        if "error" in res.metadata:
            err = str(res.metadata["error"])
            self.lbl_mtf50.setText(f"無法計算 ({err})")
            self.lbl_mtf30.setText("—")
            self.lbl_mtf20.setText("—")
            self.lbl_mtf_nyq.setText("—")
            self.lbl_edge_angle.setText("—")
            self._sfr_active_ids.clear()
            for curve in self._sfr_curves.values():
                curve.setData([], [])
                curve.setVisible(False)
            self.sfr_table.setRowCount(0)
            return

        unit: FrequencyUnit = self.combo_sfr_unit.currentText()  # type: ignore[assignment]
        img_h = int(res.metadata.get("image_height", 1080))
        pitch_um = float(self.spin_pixel_pitch.value())
        self.sfr_plot.setLabel("bottom", f"Spatial Frequency ({unit})")

        # Populate curves for all computed ROIs (#1..#10)
        self._sfr_active_ids.clear()
        found_numbered = False
        for rid in range(1, 11):
            key = f"sfr_{rid}"
            if key in res.curves:
                found_numbered = True
                freqs_raw, mtf_vals = res.curves[key]
                freqs_conv = convert_sfr_frequency(
                    np.asarray(freqs_raw, dtype=np.float64),
                    unit,
                    image_height=img_h,
                    pixel_pitch_um=pitch_um,
                )
                self._sfr_curves[rid].setData(freqs_conv, mtf_vals)
                self._sfr_active_ids.add(rid)
            else:
                self._sfr_curves[rid].setData([], [])

        if not found_numbered and "sfr" in res.curves:
            freqs_raw, mtf_vals = res.curves["sfr"]
            freqs_conv = convert_sfr_frequency(
                np.asarray(freqs_raw, dtype=np.float64),
                unit,
                image_height=img_h,
                pixel_pitch_um=pitch_um,
            )
            self._sfr_curves[1].setData(freqs_conv, mtf_vals)
            self._sfr_active_ids.add(1)

        self._apply_sfr_curve_visibility()

        s = res.summary
        m50 = convert_sfr_frequency(
            s["mtf50_cy_px"], unit, image_height=img_h, pixel_pitch_um=pitch_um
        )
        m30 = convert_sfr_frequency(
            s["mtf30_cy_px"], unit, image_height=img_h, pixel_pitch_um=pitch_um
        )
        m20 = convert_sfr_frequency(
            s["mtf20_cy_px"], unit, image_height=img_h, pixel_pitch_um=pitch_um
        )
        m50_lwph = float(
            s.get(
                "mtf50_lw_ph",
                convert_sfr_frequency(s["mtf50_cy_px"], "LW/PH", image_height=img_h),
            )
        )
        m30_lwph = float(
            s.get(
                "mtf30_lw_ph",
                convert_sfr_frequency(s["mtf30_cy_px"], "LW/PH", image_height=img_h),
            )
        )
        m20_lwph = float(
            s.get(
                "mtf20_lw_ph",
                convert_sfr_frequency(s["mtf20_cy_px"], "LW/PH", image_height=img_h),
            )
        )
        fmt = ".4f" if unit == "cy/px" else ".1f"
        if unit == "LW/PH":
            self.lbl_mtf50.setText(f"{m50_lwph:.1f} LW/PH  ({s['mtf50_cy_px']:.4f} cy/px)")
            self.lbl_mtf30.setText(f"{m30_lwph:.1f} LW/PH  ({s['mtf30_cy_px']:.4f} cy/px)")
            self.lbl_mtf20.setText(f"{m20_lwph:.1f} LW/PH  ({s['mtf20_cy_px']:.4f} cy/px)")
        else:
            self.lbl_mtf50.setText(f"{m50:{fmt}} {unit}  ({m50_lwph:.1f} LW/PH)")
            self.lbl_mtf30.setText(f"{m30:{fmt}} {unit}  ({m30_lwph:.1f} LW/PH)")
            self.lbl_mtf20.setText(f"{m20:{fmt}} {unit}  ({m20_lwph:.1f} LW/PH)")
        self.lbl_mtf_nyq.setText(f"{s['mtf_nyquist']:.4f}")
        self.lbl_edge_angle.setText(f"{s['edge_angle_deg']:.2f}°")

        # Populate per-ROI MTF table
        rows = res.tables.get("rois", [])
        self.sfr_table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            rid = int(row["roi_id"])
            err = str(row.get("error", ""))
            if err:
                vals = [f"#{rid}", "無法計算", "—", "—", "—", "—"]
            else:
                r50 = convert_sfr_frequency(
                    float(row["mtf50_cy_px"]), unit, image_height=img_h, pixel_pitch_um=pitch_um
                )
                r30 = convert_sfr_frequency(
                    float(row["mtf30_cy_px"]), unit, image_height=img_h, pixel_pitch_um=pitch_um
                )
                r20 = convert_sfr_frequency(
                    float(row["mtf20_cy_px"]), unit, image_height=img_h, pixel_pitch_um=pitch_um
                )
                vals = [
                    f"#{rid}",
                    f"{r50:{fmt}}",
                    f"{r30:{fmt}}",
                    f"{r20:{fmt}}",
                    f"{float(row['mtf_nyquist']):.4f}",
                    f"{float(row['edge_angle_deg']):.2f}°",
                ]
            for c_idx, text in enumerate(vals):
                self.sfr_table.setItem(r_idx, c_idx, QTableWidgetItem(text))
