"""
main.py
ChromaLab CCM — 24 ColorChecker Color Correction Matrix Desktop Application (PyQt6)
Run: python main.py
"""
from __future__ import annotations

import os
import sys
from typing import List, Optional, Tuple
import cv2
import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from batch_worker import BatchAnalysisWorker
from ccm_engine import AnalysisResult, CCMParams, analyze_colorchecker, apply_ccm_to_image
from excel_exporter import export_report_to_excel
from roi_canvas import ROICanvasWidget


class ChromaLabMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChromaLab CCM — 24 ColorChecker 色彩校正分析系統 (Python Desktop AP)")
        self.resize(1380, 860)

        self.params = CCMParams()
        self.current_image_rgb: Optional[np.ndarray] = None
        self.current_image_path: str = ""
        self.current_result: Optional[AnalysisResult] = None
        self.batch_files: List[str] = []
        self.batch_results: List[Tuple[str, AnalysisResult]] = []
        self._worker: Optional[BatchAnalysisWorker] = None

        self._init_ui()
        self._apply_dark_theme()

    def _init_ui(self) -> None:
        tabs = QTabWidget()
        self.setCentralWidget(tabs)

        # Tab 1: Single Image Analysis & Real-Time Preview
        single_tab = QWidget()
        single_layout = QHBoxLayout(single_tab)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left Parameter Panel
        param_panel = self._build_param_panel()
        splitter.addWidget(param_panel)

        # Center ROI Canvas + Right Summary / Table
        center_right = QWidget()
        cr_layout = QVBoxLayout(center_right)

        top_bar = QHBoxLayout()
        btn_open = QPushButton("上傳圖片")
        btn_open.clicked.connect(self.open_single_image)
        btn_roi = QPushButton("ROI 框選 (原圖)")
        btn_roi.clicked.connect(lambda: self.canvas.set_preview_mode("roi"))
        btn_split = QPushButton("即時分割預覽")
        btn_split.clicked.connect(lambda: self.canvas.set_preview_mode("split"))
        btn_corr = QPushButton("校正後預覽")
        btn_corr.clicked.connect(lambda: self.canvas.set_preview_mode("corrected"))
        btn_reset = QPushButton("重設圖框")
        btn_reset.clicked.connect(lambda: self.canvas.reset_roi())
        btn_export = QPushButton("匯出 Excel 報告 (.xlsx)")
        btn_export.clicked.connect(self.export_excel)

        for b in [btn_open, btn_roi, btn_split, btn_corr, btn_reset, btn_export]:
            top_bar.addWidget(b)
        cr_layout.addLayout(top_bar)

        self.canvas = ROICanvasWidget()
        self.canvas.roiChanged.connect(lambda _: self.recompute_analysis())
        cr_layout.addWidget(self.canvas, stretch=3)

        # Summary & 3x3 CCM Bar
        info_row = QHBoxLayout()
        self.lbl_summary = QLabel("請上傳 24 ColorChecker 圖片，拖曳四角對齊色卡即可即時計算 CCM 與色差。")
        self.lbl_ccm = QLabel("3×3 CCM: —")
        self.lbl_ccm.setStyleSheet("font-family: Consolas, monospace;")
        info_row.addWidget(self.lbl_summary, stretch=1)
        info_row.addWidget(self.lbl_ccm, stretch=1)
        cr_layout.addLayout(info_row)

        # 24-Patch Report Table
        self.patch_table = QTableWidget(24, 9)
        self.patch_table.setHorizontalHeaderLabels([
            "#", "名稱", "參考色", "校正後", "標準 RGB", "校正後 RGB",
            "ΔE_2000 (前)", "ΔE_2000 (後)", "ΔC_ab (後)"
        ])
        cr_layout.addWidget(self.patch_table, stretch=2)

        splitter.addWidget(center_right)
        splitter.setSizes([310, 1050])
        single_layout.addWidget(splitter)
        tabs.addTab(single_tab, "單張校正與即時預覽")

        # Tab 2: Batch Processing
        batch_tab = self._build_batch_tab()
        tabs.addTab(batch_tab, "批次處理佇列")

    def _build_param_panel(self) -> QWidget:
        box = QGroupBox("CCM 演算法與校正參數")
        form = QFormLayout(box)

        self.cmb_standard = QComboBox()
        self.cmb_standard.addItems(["xrite_2014", "babelcolor_2005"])
        self.cmb_standard.currentTextChanged.connect(self._on_param_changed)
        form.addRow("參考色卡標準:", self.cmb_standard)

        self.cmb_solver = QComboBox()
        self.cmb_solver.addItems(["row_sum_1", "ols", "ciede2000_opt", "ridge"])
        self.cmb_solver.currentTextChanged.connect(self._on_param_changed)
        form.addRow("CCM 求解演算法:", self.cmb_solver)

        self.cmb_weight = QComboBox()
        self.cmb_weight.addItems(["uniform", "chromatic_heavy", "skin_priority"])
        self.cmb_weight.currentTextChanged.connect(self._on_param_changed)
        form.addRow("色塊權重配置:", self.cmb_weight)

        self.chk_wb = QCheckBox("啟用前置白平衡 (Neutral 8)")
        self.chk_wb.setChecked(True)
        self.chk_wb.stateChanged.connect(self._on_param_changed)
        form.addRow(self.chk_wb)

        self.sld_roi = QSlider(Qt.Orientation.Horizontal)
        self.sld_roi.setRange(20, 75)
        self.sld_roi.setValue(45)
        self.sld_roi.valueChanged.connect(self._on_param_changed)
        form.addRow("ROI 取樣比例 (%):", self.sld_roi)

        self.spn_exposure = QDoubleSpinBox()
        self.spn_exposure.setRange(0.5, 2.0)
        self.spn_exposure.setSingleStep(0.05)
        self.spn_exposure.setValue(1.0)
        self.spn_exposure.valueChanged.connect(self._on_param_changed)
        form.addRow("曝光補償增益:", self.spn_exposure)

        self.chk_srgb = QCheckBox("標準 sRGB 線性化")
        self.chk_srgb.setChecked(True)
        self.chk_srgb.stateChanged.connect(self._on_param_changed)
        form.addRow(self.chk_srgb)

        self.spn_gamma = QDoubleSpinBox()
        self.spn_gamma.setRange(1.0, 2.8)
        self.spn_gamma.setSingleStep(0.05)
        self.spn_gamma.setValue(2.2)
        self.spn_gamma.valueChanged.connect(self._on_param_changed)
        form.addRow("自訂 Gamma:", self.spn_gamma)

        return box

    def _build_batch_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        bar = QHBoxLayout()
        btn_add = QPushButton("選擇多張圖片")
        btn_add.clicked.connect(self.add_batch_images)
        btn_run = QPushButton("開始批次分析")
        btn_run.clicked.connect(self.run_batch_analysis)
        btn_export = QPushButton("匯出批次 Excel 報告")
        btn_export.clicked.connect(self.export_excel)
        bar.addWidget(btn_add)
        bar.addWidget(btn_run)
        bar.addWidget(btn_export)
        bar.addStretch()
        layout.addLayout(bar)

        self.batch_progress = QProgressBar()
        self.batch_progress.setValue(0)
        layout.addWidget(self.batch_progress)

        self.batch_table = QTableWidget(0, 7)
        self.batch_table.setHorizontalHeaderLabels([
            "檔案名稱", "Mean ΔE_2000 (前)", "Mean ΔE_2000 (後)", "Max ΔE_2000 (後)",
            "Mean ΔC_ab (後)", "Max ΔC_ab (後)", "CCM (M00, M11, M22)"
        ])
        layout.addWidget(self.batch_table)
        return w

    def _on_param_changed(self) -> None:
        self.params.reference_standard = self.cmb_standard.currentText()
        self.params.solver_method = self.cmb_solver.currentText()
        self.params.weighting_mode = self.cmb_weight.currentText()
        self.params.white_balance_pre_gain = self.chk_wb.isChecked()
        self.params.roi_sample_ratio = self.sld_roi.value() / 100.0
        self.params.exposure_gain = self.spn_exposure.value()
        self.params.use_srgb_companding = self.chk_srgb.isChecked()
        self.params.gamma = self.spn_gamma.value()
        self.canvas.set_sample_ratio(self.params.roi_sample_ratio)
        self.recompute_analysis()

    def open_single_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "選擇 ColorChecker 圖片", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)"
        )
        if not path:
            return
        data = np.fromfile(path, dtype=np.uint8)
        bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if bgr is None:
            QMessageBox.warning(self, "錯誤", "無法讀取所選影像檔案。")
            return
        self.current_image_path = path
        self.current_image_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        self.recompute_analysis()

    def recompute_analysis(self) -> None:
        if self.current_image_rgb is None:
            return
        res = analyze_colorchecker(self.current_image_rgb, self.canvas.roi, self.params)
        self.current_result = res
        corr_img = apply_ccm_to_image(self.current_image_rgb, res.ccm, res.wb_gains, self.params)
        self.canvas.set_images(self.current_image_rgb, corr_img)

        s = res.summary
        self.lbl_summary.setText(
            f"Mean ΔE₂₀₀₀: {s['mean_de_after']:.2f} (前 {s['mean_de_before']:.2f}) | "
            f"Max ΔE₂₀₀₀: {s['max_de_after']:.2f} | "
            f"Mean ΔC_ab: {s['mean_dc_after']:.2f} | Max ΔC_ab: {s['max_dc_after']:.2f}"
        )
        m = res.ccm
        self.lbl_ccm.setText(
            f"CCM = [{m[0,0]:+.4f}, {m[0,1]:+.4f}, {m[0,2]:+.4f} ; "
            f"{m[1,0]:+.4f}, {m[1,1]:+.4f}, {m[1,2]:+.4f} ; "
            f"{m[2,0]:+.4f}, {m[2,1]:+.4f}, {m[2,2]:+.4f}]"
        )

        for i, p in enumerate(res.patches):
            self.patch_table.setItem(i, 0, QTableWidgetItem(str(p.index)))
            self.patch_table.setItem(i, 1, QTableWidgetItem(f"{p.name_zh} ({p.name})"))

            ref_cell = QTableWidgetItem("")
            ref_cell.setBackground(QColor(*[int(v) for v in p.ref_rgb]))
            self.patch_table.setItem(i, 2, ref_cell)

            corr_cell = QTableWidgetItem("")
            corr_cell.setBackground(QColor(*[int(round(v)) for v in p.corrected_rgb]))
            self.patch_table.setItem(i, 3, corr_cell)

            self.patch_table.setItem(i, 4, QTableWidgetItem(f"{p.ref_rgb[0]:.0f}, {p.ref_rgb[1]:.0f}, {p.ref_rgb[2]:.0f}"))
            self.patch_table.setItem(i, 5, QTableWidgetItem(f"{p.corrected_rgb[0]:.0f}, {p.corrected_rgb[1]:.0f}, {p.corrected_rgb[2]:.0f}"))
            self.patch_table.setItem(i, 6, QTableWidgetItem(f"{p.delta_e2000_before:.2f}"))
            self.patch_table.setItem(i, 7, QTableWidgetItem(f"{p.delta_e2000_after:.2f}"))
            self.patch_table.setItem(i, 8, QTableWidgetItem(f"{p.delta_cab_after:.2f}"))

    def add_batch_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "選擇多張 ColorChecker 圖片", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)"
        )
        if files:
            self.batch_files = files
            self.batch_table.setRowCount(len(files))
            for i, f in enumerate(files):
                self.batch_table.setItem(i, 0, QTableWidgetItem(os.path.basename(f)))

    def run_batch_analysis(self) -> None:
        if not self.batch_files:
            QMessageBox.information(self, "提示", "請先選擇至少一張批次圖片。")
            return
        self.batch_progress.setValue(0)
        self._worker = BatchAnalysisWorker(self.batch_files, self.canvas.roi, self.params)
        self._worker.progress.connect(lambda pct, _: self.batch_progress.setValue(pct))
        self._worker.finishedBatch.connect(self._on_batch_done)
        self._worker.errorOccurred.connect(lambda err: QMessageBox.critical(self, "批次錯誤", err))
        self._worker.start()

    def _on_batch_done(self, results: List[Tuple[str, AnalysisResult]]) -> None:
        self.batch_results = results
        self.batch_table.setRowCount(len(results))
        for i, (fname, res) in enumerate(results):
            s = res.summary
            self.batch_table.setItem(i, 0, QTableWidgetItem(fname))
            self.batch_table.setItem(i, 1, QTableWidgetItem(f"{s['mean_de_before']:.2f}"))
            self.batch_table.setItem(i, 2, QTableWidgetItem(f"{s['mean_de_after']:.2f}"))
            self.batch_table.setItem(i, 3, QTableWidgetItem(f"{s['max_de_after']:.2f}"))
            self.batch_table.setItem(i, 4, QTableWidgetItem(f"{s['mean_dc_after']:.2f}"))
            self.batch_table.setItem(i, 5, QTableWidgetItem(f"{s['max_dc_after']:.2f}"))
            self.batch_table.setItem(i, 6, QTableWidgetItem(f"{res.ccm[0,0]:.3f}, {res.ccm[1,1]:.3f}, {res.ccm[2,2]:.3f}"))
        QMessageBox.information(self, "完成", f"已完成 {len(results)} 張影像之批次 CCM 分析。")

    def export_excel(self) -> None:
        if self.current_result is None and not self.batch_results:
            QMessageBox.information(self, "提示", "尚無分析結果可匯出。")
            return
        out_path, _ = QFileDialog.getSaveFileName(self, "匯出 Excel 分析報告", "CCM_Report.xlsx", "Excel (*.xlsx)")
        if not out_path:
            return
        target_name = os.path.basename(self.current_image_path) if self.current_image_path else self.batch_results[0][0]
        target_res = self.current_result if self.current_result is not None else self.batch_results[0][1]
        export_report_to_excel(out_path, target_name, target_res, self.params, self.batch_results or None)
        QMessageBox.information(self, "匯出成功", f"Excel 報告已儲存至：\n{out_path}")

    def _apply_dark_theme(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #111215; color: #F3F4F6; font-size: 13px; }
            QGroupBox { border: 1px solid #262A33; border-radius: 6px; margin-top: 8px; padding-top: 12px; }
            QPushButton { background-color: #1E222A; border: 1px solid #323846; border-radius: 4px; padding: 6px 12px; }
            QPushButton:hover { background-color: #2A303C; border-color: #38BDF8; }
            QTableWidget { background-color: #15171B; gridline-color: #262A33; border: 1px solid #262A33; }
            QHeaderView::section { background-color: #191C22; color: #9CA3AF; padding: 5px; border: 1px solid #262A33; }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ChromaLabMainWindow()
    window.show()
    sys.exit(app.exec())
