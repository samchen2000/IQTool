"""Main PySide6 desktop window assembling ImageViewer, PipelinePanel, ParamPanel, and MetricsPanel."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QColor
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QComboBox,
    QDockWidget,
    QFileDialog,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from iq_ap import __version__
from iq_ap.app.controller import AppController
from iq_ap.app.state import ROIMode
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.pipeline import PipelineConfig
from iq_ap.core.roi import SNRROI, ColorCheckerROI, RectROI
from iq_ap.io.camera_service import (
    DEFAULT_UVC_RESOLUTION,
    UVC_RESOLUTIONS,
    CameraDeviceInfo,
    probe_cameras_opencv,
)
from iq_ap.ui.help_dialog import HelpDialog
from iq_ap.ui.image_viewer import ImageViewer
from iq_ap.ui.metrics_panel import MetricsPanel
from iq_ap.ui.param_panel import ParamPanel
from iq_ap.ui.pipeline_panel import PipelinePanel


def detect_uvc_cameras() -> list[CameraDeviceInfo]:
    """List available UVC cameras using QtMultimedia friendly names with OpenCV fallback."""
    qt_inputs = QMediaDevices.videoInputs()
    if qt_inputs:
        return [
            CameraDeviceInfo(index=i, name=dev.description() or f"UVC Camera {i}")
            for i, dev in enumerate(qt_inputs)
        ]
    return probe_cameras_opencv(max_index=4)


class MainWindow(QMainWindow):
    """Primary desktop window for IQ_AP."""

    def __init__(
        self,
        controller: AppController | None = None,
        *,
        auto_scan_cameras: bool = True,
    ) -> None:
        super().__init__()
        self.controller = controller or AppController(parent=self)
        self.setWindowTitle(f"IQ_AP v{__version__} — 影像調整與品質測試工具")
        self.resize(1480, 900)

        self.viewer = ImageViewer(self)
        self.setCentralWidget(self.viewer)
        self._help_dialog: HelpDialog | None = None

        self._build_left_dock()
        self._build_right_dock()
        self._build_toolbar_and_menus()
        self._build_statusbar()
        self._wire_signals()

        self.pipeline_panel.sync_config(self.controller.state.pipeline_config, select_row=0)
        if auto_scan_cameras:
            self.refresh_cameras()

    def _build_left_dock(self) -> None:
        dock = QDockWidget("調整管線與參數", self)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.pipeline_panel = PipelinePanel(self.controller.operator_registry)
        self.param_panel = ParamPanel()

        folder_container = QWidget()
        f_layout = QVBoxLayout(folder_container)
        f_layout.setContentsMargins(6, 4, 6, 4)
        f_layout.addWidget(QLabel("資料夾影像清單"))
        self.folder_list = QListWidget()
        self.folder_list.setMaximumHeight(130)
        f_layout.addWidget(self.folder_list)

        splitter.addWidget(self.pipeline_panel)
        splitter.addWidget(self.param_panel)
        splitter.addWidget(folder_container)
        splitter.setSizes([280, 360, 120])

        dock.setWidget(splitter)
        dock.setMinimumWidth(330)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

    def _build_right_dock(self) -> None:
        dock = QDockWidget("量化分析與直方圖", self)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.metrics_panel = MetricsPanel()
        dock.setWidget(self.metrics_panel)
        dock.setMinimumWidth(420)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

    def _build_toolbar_and_menus(self) -> None:
        tb = QToolBar("主工具列", self)
        tb.setMovable(False)
        self.addToolBar(tb)

        act_open = QAction("開啟影像", self)
        act_open.triggered.connect(self._on_open_image)
        tb.addAction(act_open)

        act_folder = QAction("開啟資料夾", self)
        act_folder.triggered.connect(self._on_open_folder)
        tb.addAction(act_folder)

        act_ref = QAction("設定 Reference", self)
        act_ref.triggered.connect(self._on_set_reference)
        tb.addAction(act_ref)

        act_export = QAction("匯出影像", self)
        act_export.triggered.connect(self._on_export_image)
        tb.addAction(act_export)

        tb.addSeparator()

        act_fit = QAction("符合視窗", self)
        act_fit.triggered.connect(self.viewer.fit_in_view)
        tb.addAction(act_fit)

        act_100 = QAction("100%", self)
        act_100.triggered.connect(self.viewer.zoom_actual_pixels)
        tb.addAction(act_100)

        tb.addSeparator()
        tb.addWidget(QLabel(" 對比模式："))
        self.combo_compare = QComboBox()
        self.combo_compare.addItems(["調整後 (After)", "原圖 (Before)", "分割對比 (Split)"])
        self.combo_compare.currentIndexChanged.connect(self._on_compare_changed)
        tb.addWidget(self.combo_compare)

        self.split_slider = QSlider(Qt.Orientation.Horizontal)
        self.split_slider.setRange(0, 100)
        self.split_slider.setValue(50)
        self.split_slider.setFixedWidth(110)
        self.split_slider.setEnabled(False)
        self.split_slider.valueChanged.connect(lambda v: self.viewer.set_split_ratio(v / 100.0))
        tb.addWidget(self.split_slider)

        tb.addSeparator()
        tb.addWidget(QLabel(" ROI 疊圖："))
        self.combo_roi = QComboBox()
        self.combo_roi.addItems(
            [
                "無 (None)",
                "通用框 (PSNR/SSIM/Lap)",
                "MTF (SFR) 斜邊框",
                "ColorChecker 24色卡",
                "Uniformity 5區",
                "SNR (ColorChecker #19~#24)",
                "Distortion(%)",
            ]
        )
        self.combo_roi.currentIndexChanged.connect(self._on_roi_combo_changed)
        tb.addWidget(self.combo_roi)

        self.lbl_toolbar_sfr_count = QLabel(" 框數：")
        self._act_sfr_count_lbl = tb.addWidget(self.lbl_toolbar_sfr_count)
        self.spin_toolbar_sfr_count = QSpinBox()
        self.spin_toolbar_sfr_count.setRange(1, 10)
        self.spin_toolbar_sfr_count.setValue(1)
        self.spin_toolbar_sfr_count.setToolTip("設定 MTF (SFR) 斜邊四角框數量 (1~10)")
        self.spin_toolbar_sfr_count.valueChanged.connect(self._on_sfr_count_changed)
        self._act_sfr_count_spin = tb.addWidget(self.spin_toolbar_sfr_count)
        self._act_sfr_count_lbl.setVisible(False)
        self._act_sfr_count_spin.setVisible(False)

        # Second Toolbar: UVC Camera & Capture
        self.addToolBarBreak()
        cam_tb = QToolBar("UVC Camera 工具列", self)
        cam_tb.setMovable(False)
        self.addToolBar(cam_tb)

        cam_tb.addWidget(QLabel(" UVC Camera："))
        self.combo_camera = QComboBox()
        self.combo_camera.setMinimumWidth(200)
        cam_tb.addWidget(self.combo_camera)

        self.btn_scan_camera = QPushButton("重新掃描")
        self.btn_scan_camera.clicked.connect(self.refresh_cameras)
        cam_tb.addWidget(self.btn_scan_camera)

        cam_tb.addWidget(QLabel(" 解析度："))
        self.combo_cam_res = QComboBox()
        for label, res in UVC_RESOLUTIONS:
            self.combo_cam_res.addItem(label, userData=res)
        default_res_idx = self.combo_cam_res.findData(DEFAULT_UVC_RESOLUTION)
        if default_res_idx >= 0:
            self.combo_cam_res.setCurrentIndex(default_res_idx)
        cam_tb.addWidget(self.combo_cam_res)

        self.btn_toggle_camera = QPushButton("開啟相機")
        self.btn_toggle_camera.setMinimumWidth(84)
        self.btn_toggle_camera.clicked.connect(self._on_toggle_camera)
        cam_tb.addWidget(self.btn_toggle_camera)

        cam_tb.addSeparator()

        self.btn_capture_image = QPushButton("擷取圖片")
        self.btn_capture_image.clicked.connect(self._on_capture_image)
        cam_tb.addWidget(self.btn_capture_image)

        # File Menu
        file_menu = self.menuBar().addMenu("檔案(&F)")
        file_menu.addAction(act_open)
        file_menu.addAction(act_folder)
        file_menu.addAction(act_ref)
        file_menu.addSeparator()
        file_menu.addAction(act_export)

        # Help Menu
        help_menu = self.menuBar().addMenu("說明(&H)")
        act_manual = QAction("使用手冊 (User Manual)", self)
        act_manual.setShortcut("F1")
        act_manual.triggered.connect(self._on_open_help)
        help_menu.addAction(act_manual)
        self.act_manual = act_manual

    def _build_statusbar(self) -> None:
        self.lbl_pixel_info = QLabel("像素：(—, —) RGB=(—, —, —)")
        self.statusBar().addPermanentWidget(self.lbl_pixel_info)
        self.statusBar().showMessage("就緒 — 請開啟一張影像開始調參與測試")

    def _wire_signals(self) -> None:
        ctrl = self.controller

        # Controller -> UI
        ctrl.image_loaded.connect(self._on_image_loaded)
        ctrl.preview_ready.connect(self._on_preview_ready)
        ctrl.histogram_ready.connect(self.metrics_panel.update_histogram)
        ctrl.metrics_ready.connect(self.metrics_panel.update_metrics)
        ctrl.pipeline_changed.connect(self._on_pipeline_changed)
        ctrl.roi_changed.connect(self._refresh_roi_overlay)
        ctrl.folder_loaded.connect(self._on_folder_loaded)
        ctrl.camera_state_changed.connect(self._on_camera_state_changed)
        ctrl.status_message.connect(self.statusBar().showMessage)
        ctrl.error_occurred.connect(lambda msg: QMessageBox.warning(self, "IQ_AP 提示", msg))

        # PipelinePanel -> Controller / ParamPanel
        self.pipeline_panel.step_selected.connect(self._on_step_selected)
        self.pipeline_panel.step_toggled.connect(ctrl.set_step_enabled)
        self.pipeline_panel.move_requested.connect(self._on_move_step)
        self.pipeline_panel.reset_step_requested.connect(ctrl.reset_step)
        self.pipeline_panel.reset_all_requested.connect(ctrl.reset_all_steps)
        self.pipeline_panel.linear_toggled.connect(ctrl.set_linear_color_ops)
        self.pipeline_panel.undo_requested.connect(ctrl.undo)
        self.pipeline_panel.redo_requested.connect(ctrl.redo)
        self.pipeline_panel.load_preset_requested.connect(self._on_load_preset)
        self.pipeline_panel.save_preset_requested.connect(self._on_save_preset)

        # ParamPanel -> Controller
        self.param_panel.params_changed.connect(
            lambda idx, params, inter, undo: ctrl.update_step_params(
                idx, params, interactive=inter, record_undo=undo
            )
        )

        # Viewer -> Controller / Status / MetricsPanel
        self.viewer.pixel_hovered.connect(
            lambda x, y, r, g, b: self.lbl_pixel_info.setText(
                f"像素：({x}, {y}) RGB=({r}, {g}, {b})"
            )
        )
        self.viewer.rect_roi_changed.connect(self._on_viewer_rect_changed)
        self.viewer.sfr_roi_changed.connect(ctrl.update_sfr_roi)
        self.viewer.colorchecker_roi_changed.connect(self._on_viewer_cc_changed)
        self.viewer.colorchecker_patch_selected.connect(
            lambda pid: self.metrics_panel.sync_colorchecker_roi(
                ctrl.state.colorchecker_roi, selected_patch_id=pid
            )
        )
        self.viewer.uniformity_roi_changed.connect(
            lambda u: ctrl.update_uniformity_roi(u, refresh_overlay=False)
        )
        self.viewer.snr_roi_changed.connect(self._on_viewer_snr_changed)
        self.viewer.snr_patch_selected.connect(
            lambda pid: self.metrics_panel.sync_snr_roi(
                ctrl.state.snr_roi, selected_patch_id=pid
            )
        )
        self.viewer.distortion_roi_changed.connect(ctrl.update_distortion_roi)

        # MetricsPanel -> Controller / Viewer
        self.metrics_panel.compute_requested.connect(ctrl.compute_metrics_async)
        self.metrics_panel.export_report_requested.connect(self._on_export_report)
        self.metrics_panel.cc_patch_edited.connect(self._on_cc_patch_edited)
        self.metrics_panel.cc_patch_selected.connect(
            lambda pid: self.viewer.roi_manager.refresh_colorchecker_patches(selected_patch_id=pid)
        )
        self.metrics_panel.cc_reset_overrides_requested.connect(self._on_cc_reset_overrides)
        self.metrics_panel.uniformity_roi_edited.connect(ctrl.update_uniformity_roi)
        self.metrics_panel.snr_patch_edited.connect(self._on_snr_patch_edited)
        self.metrics_panel.snr_patch_selected.connect(
            lambda pid: self.viewer.roi_manager.refresh_snr_patches(selected_patch_id=pid)
        )
        self.metrics_panel.snr_reset_overrides_requested.connect(self._on_snr_reset_overrides)
        self.metrics_panel.distortion_chart_type_changed.connect(ctrl.set_distortion_chart_type)
        self.metrics_panel.sfr_count_changed.connect(self._on_sfr_count_changed)

        # Folder list click
        self.folder_list.currentRowChanged.connect(self._on_folder_item_selected)

    # ---- Slots ----
    def _on_open_image(self) -> None:
        flt = self.controller.loader_registry.file_dialog_filter()
        path, _ = QFileDialog.getOpenFileName(self, "開啟影像", "", flt)
        if path:
            self.controller.load_image(path)

    def _on_open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "選擇影像資料夾", "")
        if folder:
            self.controller.load_folder(folder)

    def _on_set_reference(self) -> None:
        flt = self.controller.loader_registry.file_dialog_filter()
        path, _ = QFileDialog.getOpenFileName(self, "選擇 Reference 基準圖", "", flt)
        if path:
            self.controller.set_reference_image(path)

    def _on_export_image(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "匯出處理後影像",
            "output.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp);;TIFF (*.tif *.tiff)",
        )
        if path:
            self.controller.export_processed_image(path)

    def refresh_cameras(self) -> None:
        prev = self.combo_camera.currentData()
        self.combo_camera.clear()
        devices = detect_uvc_cameras()
        if not devices:
            self.combo_camera.addItem("（未偵測到 UVC Camera）", userData=None)
            return
        for dev in devices:
            self.combo_camera.addItem(dev.display_name, userData=dev.index)
        if prev is not None:
            idx = self.combo_camera.findData(prev)
            if idx >= 0:
                self.combo_camera.setCurrentIndex(idx)

    def _on_toggle_camera(self) -> None:
        if self.controller.is_camera_running:
            self.controller.stop_camera()
            return
        cam_idx = self.combo_camera.currentData()
        if cam_idx is None:
            QMessageBox.information(self, "UVC Camera 提示", "目前未偵測到可用的 UVC Camera。")
            return
        res = self.combo_cam_res.currentData() or DEFAULT_UVC_RESOLUTION
        self.controller.start_camera(int(cam_idx), tuple(res))

    def _on_camera_state_changed(self, running: bool, _info: str) -> None:
        self.combo_camera.setEnabled(not running)
        self.combo_cam_res.setEnabled(not running)
        self.btn_scan_camera.setEnabled(not running)
        self.btn_toggle_camera.setText("關閉相機" if running else "開啟相機")

    def _on_capture_image(self) -> None:
        default_name = f"capture_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "擷取並儲存圖片",
            default_name,
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp);;TIFF (*.tif *.tiff)",
        )
        if path:
            self.controller.capture_image_file(path)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.controller.stop_camera()
        super().closeEvent(event)

    def _on_load_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "載入 Preset", "", "Preset Files (*.json *.yaml *.yml);;All Files (*)"
        )
        if path:
            self.controller.load_preset_file(path)

    def _on_save_preset(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "儲存 Preset", "iq_preset.json", "JSON (*.json);;YAML (*.yaml)"
        )
        if path:
            self.controller.save_preset_file(path)

    def _on_export_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "匯出量化報告", "iq_report.csv", "CSV (*.csv);;JSON (*.json)"
        )
        if path:
            self.controller.export_metrics_report(path)

    def _on_open_help(self) -> None:
        if self._help_dialog is None:
            self._help_dialog = HelpDialog(parent=self)
        else:
            self._help_dialog.reload_manual()
        self._help_dialog.show()
        self._help_dialog.raise_()
        self._help_dialog.activateWindow()

    def _on_image_loaded(self, img: ImageBuffer) -> None:
        self.viewer.set_images(img, img, reset_view=True)
        self.metrics_panel.sync_colorchecker_roi(self.controller.state.colorchecker_roi)
        self.metrics_panel.sync_snr_roi(self.controller.state.snr_roi)

    def _on_preview_ready(self, src: ImageBuffer, processed: ImageBuffer) -> None:
        self.viewer.set_images(src, processed, reset_view=False)

    def _on_pipeline_changed(self, cfg: PipelineConfig) -> None:
        self.pipeline_panel.sync_config(cfg)

    def _on_step_selected(self, row: int) -> None:
        steps = self.controller.state.pipeline_config.steps
        if 0 <= row < len(steps):
            step = steps[row]
            op = self.controller.operator_registry.get(step.op_id)
            self.param_panel.set_operator(row, op, step.params)

    def _on_move_step(self, index: int, delta: int) -> None:
        new_idx = self.controller.move_step(index, delta)
        self.pipeline_panel.sync_config(self.controller.state.pipeline_config, select_row=new_idx)

    def _on_compare_changed(self, idx: int) -> None:
        modes = ("after", "before", "split")
        mode = modes[idx] if 0 <= idx < len(modes) else "after"
        self.split_slider.setEnabled(mode == "split")
        self.viewer.set_compare_mode(mode)

    def _on_roi_combo_changed(self, idx: int) -> None:
        modes: tuple[ROIMode, ...] = (
            "none",
            "rect",
            "sfr",
            "colorchecker",
            "uniformity",
            "snr",
            "distortion",
        )
        mode = modes[idx] if 0 <= idx < len(modes) else "none"
        self.controller.set_roi_mode(mode)

    def _on_sfr_count_changed(self, count: int) -> None:
        n = max(1, min(10, int(count)))
        if self.spin_toolbar_sfr_count.value() != n:
            self.spin_toolbar_sfr_count.blockSignals(True)
            self.spin_toolbar_sfr_count.setValue(n)
            self.spin_toolbar_sfr_count.blockSignals(False)
        self.metrics_panel.sync_sfr_count(n)
        self.controller.set_sfr_roi_count(n)

    def _refresh_roi_overlay(self, mode: str) -> None:
        is_sfr = mode == "sfr"
        self._act_sfr_count_lbl.setVisible(is_sfr)
        self._act_sfr_count_spin.setVisible(is_sfr)

        st = self.controller.state
        if st.source_image is None or mode == "none":
            self.viewer.clear_rois()
            return
        if mode == "rect" and st.rect_roi is not None:
            self.viewer.show_rect_roi(st.rect_roi, label="General ROI", color=QColor(0, 220, 255))
        elif mode == "sfr" and st.sfr_roi is not None:
            self.viewer.show_multi_sfr_roi(st.sfr_roi)
        elif mode == "colorchecker" and st.colorchecker_roi is not None:
            self.viewer.show_colorchecker_roi(st.colorchecker_roi)
            self.metrics_panel.sync_colorchecker_roi(st.colorchecker_roi)
        elif mode == "uniformity":
            self.viewer.show_uniformity_roi(
                st.uniformity_roi, st.source_image.width, st.source_image.height
            )
        elif mode == "snr" and st.snr_roi is not None:
            self.viewer.show_snr_roi(st.snr_roi)
            self.metrics_panel.sync_snr_roi(st.snr_roi)
        elif mode == "distortion" and st.distortion_roi is not None:
            self.viewer.show_distortion_roi(st.distortion_roi)

    def _on_viewer_rect_changed(self, roi: RectROI) -> None:
        self.controller.update_rect_roi(roi)

    def _on_viewer_cc_changed(self, cc_roi: ColorCheckerROI) -> None:
        self.controller.update_colorchecker_roi(cc_roi)
        self.metrics_panel.sync_colorchecker_roi(cc_roi)

    def _on_cc_patch_edited(
        self, patch_id: int, cx: float, cy: float, width: float, height: float
    ) -> None:
        cc = self.controller.state.colorchecker_roi
        if cc is None:
            return
        cc.set_patch(patch_id, cx=cx, cy=cy, width=width, height=height)
        self.viewer.roi_manager.refresh_colorchecker_patches(selected_patch_id=patch_id)
        self.statusBar().showMessage(
            f"已更新 ColorChecker 色塊 #{patch_id}：中心=({cx:.1f}, {cy:.1f}), 大小={width:.1f}x{height:.1f}"
        )

    def _on_cc_reset_overrides(self) -> None:
        cc = self.controller.state.colorchecker_roi
        if cc is None:
            return
        cc.reset_patch_overrides()
        self.viewer.roi_manager.refresh_colorchecker_patches()
        self.metrics_panel.sync_colorchecker_roi(cc)
        self.statusBar().showMessage("已重置全部 24 色塊回四角點對齊網格")

    def _on_viewer_snr_changed(self, snr_roi: SNRROI) -> None:
        self.controller.update_snr_roi(snr_roi)
        self.metrics_panel.sync_snr_roi(snr_roi)

    def _on_snr_patch_edited(
        self, patch_id: int, cx: float, cy: float, width: float, height: float
    ) -> None:
        snr = self.controller.state.snr_roi
        if snr is None:
            return
        snr.set_patch(patch_id, cx=cx, cy=cy, width=width, height=height)
        self.viewer.roi_manager.refresh_snr_patches(selected_patch_id=patch_id)
        self.statusBar().showMessage(
            f"已更新 SNR 灰階色塊 #{patch_id}：中心=({cx:.1f}, {cy:.1f}), 大小={width:.1f}x{height:.1f}"
        )

    def _on_snr_reset_overrides(self) -> None:
        snr = self.controller.state.snr_roi
        if snr is None:
            return
        snr.reset_patch_overrides()
        self.viewer.roi_manager.refresh_snr_patches()
        self.metrics_panel.sync_snr_roi(snr)
        self.statusBar().showMessage("已重置 SNR 6 個灰階色塊回四角點對齊網格")

    def _on_folder_loaded(self, files: list[Path]) -> None:
        self.folder_list.blockSignals(True)
        self.folder_list.clear()
        for p in files:
            self.folder_list.addItem(p.name)
        if files:
            self.folder_list.setCurrentRow(0)
        self.folder_list.blockSignals(False)

    def _on_folder_item_selected(self, row: int) -> None:
        files = self.controller.state.folder_images
        if 0 <= row < len(files):
            self.controller.load_image(files[row])
