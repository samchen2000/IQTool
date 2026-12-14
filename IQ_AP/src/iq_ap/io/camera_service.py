"""UVC Camera discovery and capture service (pure Python, no PySide6 imports)."""

from __future__ import annotations

import platform
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer

UVC_RESOLUTIONS: tuple[tuple[str, tuple[int, int]], ...] = (
    ("2592x1944", (2592, 1944)),
    ("1920x1080 (Default)", (1920, 1080)),
    ("1280x720", (1280, 720)),
)

DEFAULT_UVC_RESOLUTION: tuple[int, int] = (1920, 1080)


@dataclass(frozen=True)
class CameraDeviceInfo:
    """Metadata for an available UVC camera."""

    index: int
    name: str

    @property
    def display_name(self) -> str:
        return f"[{self.index}] {self.name}"


class VideoCaptureLike(Protocol):
    """Minimal protocol satisfied by `cv2.VideoCapture` and test mocks."""

    def isOpened(self) -> bool: ...
    def read(self) -> tuple[bool, np.ndarray | None]: ...
    def set(self, prop_id: int, value: float) -> bool: ...
    def get(self, prop_id: int) -> float: ...
    def release(self) -> None: ...


@contextmanager
def _suppress_opencv_logs() -> Iterator[None]:
    """Temporarily silence noisy OpenCV C++ backend probe logs."""
    get_lvl = getattr(cv2, "getLogLevel", None)
    set_lvl = getattr(cv2, "setLogLevel", None)
    if callable(get_lvl) and callable(set_lvl):
        prev = get_lvl()
        set_lvl(0)  # LOG_LEVEL_SILENT
        try:
            yield
        finally:
            set_lvl(prev)
    else:
        yield


def _default_capture_factory(index: int) -> cv2.VideoCapture:
    """Open a UVC camera on Windows via DirectShow -> MSMF (never CAP_ANY/obsensor)."""
    with _suppress_opencv_logs():
        if platform.system() == "Windows":
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if cap.isOpened():
                return cap
            cap.release()
            return cv2.VideoCapture(index, cv2.CAP_MSMF)
        return cv2.VideoCapture(index)


def _probe_capture_factory(index: int) -> cv2.VideoCapture:
    """Fast probe capture factory using CAP_DSHOW on Windows to avoid MSMF/obsensor delays."""
    with _suppress_opencv_logs():
        if platform.system() == "Windows":
            return cv2.VideoCapture(index, cv2.CAP_DSHOW)
        return cv2.VideoCapture(index)


def probe_cameras_opencv(
    max_index: int = 6,
    capture_factory: Callable[[int], VideoCaptureLike] | None = None,
) -> list[CameraDeviceInfo]:
    """Probe UVC camera indices using OpenCV as a cross-platform fallback."""
    factory = capture_factory or _probe_capture_factory
    devices: list[CameraDeviceInfo] = []
    with _suppress_opencv_logs():
        for idx in range(max_index):
            cap = factory(idx)
            try:
                if cap.isOpened():
                    devices.append(CameraDeviceInfo(index=idx, name=f"UVC Camera {idx}"))
            finally:
                cap.release()
    return devices


class CameraService:
    """Encapsulates OpenCV UVC camera lifecycle and converts frames into ImageBuffer."""

    def __init__(
        self,
        capture_factory: Callable[[int], VideoCaptureLike] | None = None,
    ) -> None:
        self._capture_factory = capture_factory or _default_capture_factory
        self._cap: VideoCaptureLike | None = None
        self._camera_index: int | None = None

    @property
    def is_opened(self) -> bool:
        return self._cap is not None and bool(self._cap.isOpened())

    @property
    def camera_index(self) -> int | None:
        return self._camera_index

    def open(
        self,
        index: int,
        resolution: tuple[int, int] = DEFAULT_UVC_RESOLUTION,
    ) -> tuple[int, int]:
        """Open UVC camera at `index` with requested `(width, height)` resolution."""
        if index < 0:
            raise ValueError(f"無效的相機索引：{index}")

        self.close()
        cap = self._capture_factory(index)
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(f"無法開啟相機 #{index}，請確認裝置已連接且未被其他程式佔用。")

        width, height = resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(width))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(height))

        self._cap = cap
        self._camera_index = index
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return actual_w, actual_h

    def read_image_buffer(self) -> ImageBuffer | None:
        """Read one UVC frame and return an RGB float32 sRGB ImageBuffer, or None on failure."""
        if self._cap is None or not self._cap.isOpened():
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None or frame.size == 0:
            return None

        if frame.ndim == 2:
            rgb = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        rgb_f32 = np.ascontiguousarray(rgb, dtype=np.float32) / np.float32(255.0)
        return ImageBuffer(
            data=rgb_f32,
            color_space="RGB",
            transfer="sRGB",
            bit_depth=8,
            metadata={"source": "uvc_camera", "camera_index": self._camera_index},
        )

    def close(self) -> None:
        """Release the active camera handle."""
        cap = self._cap
        self._cap = None
        self._camera_index = None
        if cap is not None:
            try:
                cap.release()
            except Exception:  # noqa: BLE001
                pass
