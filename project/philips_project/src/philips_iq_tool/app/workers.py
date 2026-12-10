"""Background QThread workers for UVC camera capture and serial port reading."""

from __future__ import annotations

import time

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from philips_iq_tool.core.camera_service import CameraService
from philips_iq_tool.core.serial_service import SerialService


class CameraWorker(QThread):
    """Continuously captures frames from a UVC camera without blocking the UI thread."""

    frame_ready = Signal(QImage, float)
    opened = Signal(int, int)
    error_occurred = Signal(str)

    def __init__(
        self,
        camera_service: CameraService,
        camera_index: int,
        resolution: tuple[int, int] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._camera = camera_service
        self._camera_index = camera_index
        self._resolution = resolution
        self._running = False

    def stop(self) -> None:
        """Signal the capture loop to stop cleanly."""
        self._running = False

    def run(self) -> None:
        self._running = True
        try:
            width, height = self._camera.open(self._camera_index, self._resolution)
            self.opened.emit(width, height)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
            self._running = False
            return

        frame_count = 0
        fps = 0.0
        window_start = time.perf_counter()
        consecutive_failures = 0

        try:
            while self._running:
                rgb = self._camera.read_rgb_frame()
                if rgb is None:
                    consecutive_failures += 1
                    if consecutive_failures >= 30:
                        self.error_occurred.emit("相機影格讀取中斷，請確認 UVC 裝置連線狀態。")
                        break
                    self.msleep(10)
                    continue

                consecutive_failures = 0
                h, w, ch = rgb.shape
                bytes_per_line = ch * w
                # Copy into an owned QImage so the numpy buffer can be safely reused.
                qimage = QImage(
                    rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888
                ).copy()

                frame_count += 1
                now = time.perf_counter()
                elapsed = now - window_start
                if elapsed >= 0.5:
                    fps = frame_count / elapsed
                    frame_count = 0
                    window_start = now

                self.frame_ready.emit(qimage, fps)
        finally:
            self._camera.close()
            self._running = False


class SerialReaderWorker(QThread):
    """Continuously polls an open SerialService and emits received text chunks."""

    data_received = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, serial_service: SerialService, parent=None) -> None:
        super().__init__(parent)
        self._serial = serial_service
        self._running = False

    def stop(self) -> None:
        """Signal the read loop to terminate."""
        self._running = False

    def run(self) -> None:
        self._running = True
        while self._running and self._serial.is_connected:
            try:
                chunk = self._serial.read_available()
                if chunk:
                    self.data_received.emit(chunk)
            except Exception as exc:
                if self._running:
                    self.error_occurred.emit(f"序列埠讀取錯誤：{exc}")
                break
        self._running = False
