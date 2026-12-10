"""Main application window combining UVC Camera Viewer, Serial Console, and Command Menu."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QImage
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from philips_iq_tool.app.workers import CameraWorker
from philips_iq_tool.core.camera_service import (
    COMMON_RESOLUTIONS,
    CameraDeviceInfo,
    CameraService,
    probe_cameras_opencv,
)
from philips_iq_tool.core.commands import parse_iq_ccm_matrix
from philips_iq_tool.core.serial_service import SerialService
from philips_iq_tool.ui.command_panel import CommandPanelWidget
from philips_iq_tool.ui.image_viewer import ImageViewerWidget
from philips_iq_tool.ui.serial_console import SerialConsoleWidget

DARK_STYLESHEET = """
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
QToolBar {
    background-color: #181825;
    border-bottom: 1px solid #313244;
    spacing: 8px;
    padding: 4px 8px;
}
QComboBox, QLineEdit {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
    color: #cdd6f4;
}
QComboBox:focus, QLineEdit:focus {
    border: 1px solid #89b4fa;
}
QPushButton {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 5px 12px;
    color: #cdd6f4;
}
QPushButton:hover {
    background-color: #45475a;
}
QPushButton:pressed {
    background-color: #585b70;
}
QPushButton:disabled {
    color: #6c7086;
    background-color: #181825;
}
QPlainTextEdit, QListWidget {
    background-color: #11111b;
    border: 1px solid #313244;
    border-radius: 4px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
    color: #cdd6f4;
}
QListWidget::item:selected {
    background-color: #313244;
    color: #89b4fa;
}
QStatusBar {
    background-color: #181825;
    border-top: 1px solid #313244;
    color: #a6adc8;
}
"""


def detect_cameras() -> list[CameraDeviceInfo]:
    """List available UVC cameras using QtMultimedia names, falling back to OpenCV probing."""
    qt_inputs = QMediaDevices.videoInputs()
    if qt_inputs:
        return [
            CameraDeviceInfo(index=i, name=dev.description() or f"UVC Camera {i}")
            for i, dev in enumerate(qt_inputs)
        ]
    return probe_cameras_opencv(max_index=4)


class MainWindow(QMainWindow):
    """Main desktop window for Philips Project UVC Camera & Serial IQ Tool."""

    def __init__(
        self,
        camera_service: CameraService | None = None,
        serial_service: SerialService | None = None,
        auto_scan_cameras: bool = True,
        show_connect_popup: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._camera_service = camera_service or CameraService()
        self._serial_service = serial_service or SerialService()
        self._camera_worker: CameraWorker | None = None
        self._frame_resolution = (0, 0)
        self._current_fps = 0.0

        self.setWindowTitle("Philips IQ Tool — UVC Camera & Serial Debug Console")
        self.resize(1380, 840)
        self.setStyleSheet(DARK_STYLESHEET)

        self._setup_toolbar()
        self._setup_central_area(show_connect_popup=show_connect_popup)
        self._setup_statusbar()

        if auto_scan_cameras:
            self.refresh_cameras()

    def _setup_toolbar(self) -> None:
        toolbar = QToolBar("Camera Controls", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        toolbar.addWidget(QLabel("UVC Camera："))
        self.camera_combo = QComboBox()
        self.camera_combo.setMinimumWidth(220)
        toolbar.addWidget(self.camera_combo)

        self.scan_cam_btn = QPushButton("重新掃描")
        self.scan_cam_btn.clicked.connect(self.refresh_cameras)
        toolbar.addWidget(self.scan_cam_btn)

        toolbar.addWidget(QLabel("解析度："))
        self.resolution_combo = QComboBox()
        for label, res in COMMON_RESOLUTIONS:
            self.resolution_combo.addItem(label, userData=res)
        toolbar.addWidget(self.resolution_combo)

        self.camera_toggle_btn = QPushButton("開啟相機")
        self.camera_toggle_btn.setMinimumWidth(84)
        self.camera_toggle_btn.clicked.connect(self.toggle_camera)
        toolbar.addWidget(self.camera_toggle_btn)

        toolbar.addSeparator()

        self.fit_btn = QPushButton("適應視窗")
        self.fit_btn.clicked.connect(lambda: self.image_viewer.fit_to_view())
        toolbar.addWidget(self.fit_btn)

        self.zoom_100_btn = QPushButton("1:1")
        self.zoom_100_btn.clicked.connect(lambda: self.image_viewer.reset_zoom())
        toolbar.addWidget(self.zoom_100_btn)

        self.snapshot_btn = QPushButton("截圖保存")
        self.snapshot_btn.clicked.connect(self.save_snapshot)
        toolbar.addWidget(self.snapshot_btn)

    def _setup_central_area(self, show_connect_popup: bool) -> None:
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: High-efficiency UVC Camera Viewer
        viewer_container = QWidget()
        viewer_layout = QVBoxLayout(viewer_container)
        viewer_layout.setContentsMargins(0, 0, 0, 0)
        self.image_viewer = ImageViewerWidget()
        self.image_viewer.zoom_changed.connect(self._update_status_text)
        viewer_layout.addWidget(self.image_viewer)
        main_splitter.addWidget(viewer_container)

        # Right: Vertical splitter (Serial Console + Command Menu/Help)
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.serial_console = SerialConsoleWidget(
            serial_service=self._serial_service,
            show_connect_popup=show_connect_popup,
        )
        self.command_panel = CommandPanelWidget()

        # Connect command examples & CCM interactive flow to the serial console
        self.command_panel.example_selected.connect(self.serial_console.set_input_text)
        self.command_panel.example_send_requested.connect(self.serial_console.send_command_text)
        self.command_panel.command_selected.connect(self._on_command_selected)
        self.command_panel.ccm_query_requested.connect(self._query_iq_ccm)
        self.serial_console.connection_changed.connect(self._on_serial_connection_changed)
        self.serial_console.line_received.connect(self._on_serial_line_received)

        right_splitter.addWidget(self.serial_console)
        right_splitter.addWidget(self.command_panel)
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)

        main_splitter.addWidget(right_splitter)
        main_splitter.setSizes([780, 560])

        layout.addWidget(main_splitter)
        self.setCentralWidget(central)

    def _setup_statusbar(self) -> None:
        bar = QStatusBar(self)
        self.setStatusBar(bar)
        self._cam_status_lbl = QLabel("相機：未開啟")
        self._serial_status_lbl = QLabel("序列埠：未連線")
        bar.addWidget(self._cam_status_lbl, stretch=1)
        bar.addPermanentWidget(self._serial_status_lbl)

    def refresh_cameras(self) -> None:
        """Scan connected UVC cameras and populate the camera selector."""
        prev = self.camera_combo.currentData()
        self.camera_combo.clear()
        devices = detect_cameras()
        if not devices:
            self.camera_combo.addItem("（未偵測到 UVC Camera）", userData=None)
            return
        for dev in devices:
            self.camera_combo.addItem(dev.display_name, userData=dev.index)
        if prev is not None:
            idx = self.camera_combo.findData(prev)
            if idx >= 0:
                self.camera_combo.setCurrentIndex(idx)

    def toggle_camera(self) -> None:
        if self._camera_worker is not None and self._camera_worker.isRunning():
            self.stop_camera()
        else:
            self.start_camera()

    def start_camera(self) -> None:
        cam_idx = self.camera_combo.currentData()
        if cam_idx is None:
            QMessageBox.information(self, "提示", "目前未偵測到可用的 UVC Camera。")
            return

        resolution = self.resolution_combo.currentData()
        self.stop_camera()

        self._camera_worker = CameraWorker(
            camera_service=self._camera_service,
            camera_index=int(cam_idx),
            resolution=resolution,
            parent=self,
        )
        self._camera_worker.opened.connect(self._on_camera_opened)
        self._camera_worker.frame_ready.connect(self._on_frame_ready)
        self._camera_worker.error_occurred.connect(self._on_camera_error)
        self._camera_worker.finished.connect(self._on_camera_finished)

        self.camera_combo.setEnabled(False)
        self.resolution_combo.setEnabled(False)
        self.scan_cam_btn.setEnabled(False)
        self.camera_toggle_btn.setText("關閉相機")
        self._cam_status_lbl.setText(f"相機：正在開啟 #{cam_idx}...")
        self._camera_worker.start()

    def stop_camera(self) -> None:
        if self._camera_worker is not None:
            self._camera_worker.stop()
            self._camera_worker.wait(1500)
            self._camera_worker = None
        self._reset_camera_ui()

    def _reset_camera_ui(self) -> None:
        self.camera_combo.setEnabled(True)
        self.resolution_combo.setEnabled(True)
        self.scan_cam_btn.setEnabled(True)
        self.camera_toggle_btn.setText("開啟相機")
        self._frame_resolution = (0, 0)
        self._current_fps = 0.0
        self.image_viewer.clear_image()
        self._cam_status_lbl.setText("相機：未開啟")

    def _on_camera_opened(self, width: int, height: int) -> None:
        self._frame_resolution = (width, height)
        self._update_status_text()

    def _on_frame_ready(self, image: QImage, fps: float) -> None:
        self._current_fps = fps
        self._frame_resolution = (image.width(), image.height())
        self.image_viewer.set_image(image)
        self._update_status_text()

    def _on_camera_error(self, message: str) -> None:
        QMessageBox.warning(self, "UVC Camera 錯誤", message)
        self._reset_camera_ui()

    def _on_camera_finished(self) -> None:
        if self._camera_worker is not None and not self._camera_worker.isRunning():
            self._camera_worker = None
            self._reset_camera_ui()

    def _update_status_text(self, *_args) -> None:
        w, h = self._frame_resolution
        if w > 0 and h > 0:
            zoom_pct = self.image_viewer.zoom_factor * 100.0
            self._cam_status_lbl.setText(
                f"相機：{w}×{h} | {self._current_fps:.1f} FPS | 縮放 {zoom_pct:.0f}%"
            )

    def _on_serial_connection_changed(self, connected: bool, message: str) -> None:
        if connected:
            self._serial_status_lbl.setText(f"序列埠：{message}")
        else:
            self._serial_status_lbl.setText("序列埠：未連線")

    def _on_command_selected(self, cmd_key: str) -> None:
        if cmd_key == "iq_ccm":
            self._query_iq_ccm()

    def _query_iq_ccm(self) -> None:
        if self.serial_console.is_connected:
            self.serial_console.send_command_text("iq_ccm")
        else:
            self.command_panel.ccm_status_label.setText(
                "序列埠尚未連線（連線後可點「重新查詢 iq_ccm」自動載入，或直接手動編輯）："
            )
            self.command_panel.ccm_status_label.setStyleSheet(
                "color: #fab387; font-weight: normal;"
            )

    def _on_serial_line_received(self, line: str) -> None:
        values = parse_iq_ccm_matrix(line)
        if values is not None:
            self.command_panel.set_ccm_matrix(values)

    def save_snapshot(self) -> None:
        pixmap = self.image_viewer.current_pixmap()
        if pixmap is None or pixmap.isNull():
            QMessageBox.information(self, "截圖提示", "目前沒有可保存的相機畫面。")
            return
        default_name = f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存相機截圖",
            str(Path.cwd() / default_name),
            "PNG Image (*.png);;JPEG Image (*.jpg)",
        )
        if path:
            pixmap.save(path)
            self.statusBar().showMessage(f"已保存截圖：{path}", 4000)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.stop_camera()
        self.serial_console.shutdown()
        super().closeEvent(event)
