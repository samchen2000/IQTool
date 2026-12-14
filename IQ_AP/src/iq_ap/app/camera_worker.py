"""Background QThread worker for non-blocking UVC camera streaming."""

from __future__ import annotations

import ctypes
import platform
import threading
import time

from PySide6.QtCore import QThread, Signal

from iq_ap.io.camera_service import DEFAULT_UVC_RESOLUTION, CameraService


class CameraWorker(QThread):
    """Captures UVC frames in a background thread and emits ImageBuffer objects safely."""

    frame_ready = Signal(object, float)  # (ImageBuffer, fps)
    opened = Signal(int, int)  # (actual_width, actual_height)
    error_occurred = Signal(str)

    def __init__(
        self,
        camera_service: CameraService,
        camera_index: int,
        resolution: tuple[int, int] = DEFAULT_UVC_RESOLUTION,
        parent: object = None,
    ) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._camera = camera_service
        self._camera_index = camera_index
        self._resolution = resolution
        self._running = False
        self._busy = threading.Event()

    def set_pipeline_busy(self, busy: bool) -> None:
        """Throttle frame emission while the pipeline is busy processing the previous frame."""
        if busy:
            self._busy.set()
        else:
            self._busy.clear()

    def stop(self) -> None:
        self._running = False
        self._busy.clear()

    def run(self) -> None:
        self._running = True
        com_initialized = False
        if platform.system() == "Windows":
            try:
                hr = ctypes.windll.ole32.CoInitialize(None)
                com_initialized = hr in (0, 1)  # S_OK or S_FALSE
            except Exception:  # noqa: BLE001
                com_initialized = False

        try:
            try:
                width, height = self._camera.open(self._camera_index, self._resolution)
                self.opened.emit(width, height)
            except Exception as exc:  # noqa: BLE001
                self.error_occurred.emit(str(exc))
                self._running = False
                return

            frame_count = 0
            fps = 0.0
            window_start = time.perf_counter()
            consecutive_failures = 0

            try:
                while self._running:
                    if self._busy.is_set():
                        self.msleep(10)
                        continue

                    img_buf = self._camera.read_image_buffer()
                    if img_buf is None:
                        consecutive_failures += 1
                        if consecutive_failures >= 30:
                            self.error_occurred.emit("UVC 相機影格讀取中斷，請確認裝置連線狀態。")
                            break
                        self.msleep(10)
                        continue

                    consecutive_failures = 0
                    frame_count += 1
                    now = time.perf_counter()
                    elapsed = now - window_start
                    if elapsed >= 0.5:
                        fps = frame_count / elapsed
                        frame_count = 0
                        window_start = now

                    self._busy.set()
                    self.frame_ready.emit(img_buf, fps)
            finally:
                self._camera.close()
                self._running = False
        finally:
            if com_initialized:
                try:
                    ctypes.windll.ole32.CoUninitialize()
                except Exception:  # noqa: BLE001
                    pass
